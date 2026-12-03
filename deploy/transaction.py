"""Printer-side deploy and rollback. Use the shell entry points."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import statistics
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tree import APP, digest, extract, fsync_dir, inventory, require, sync_tree, verify
from tree import verify_tar_checksum, write_json
from journal import BUILD, SNAPSHOT, Journal, build_id, source_size
from printer_idle import preflight

APP_PATH = 'useremain/home/rinkhals/apps'
EXCHANGE, NOREPLACE = 2, 1
HOME = re.compile(rb'(?:first LVGL frame rendered: home|home rendered)\r?$', re.MULTILINE)
KMS = b'Using KMS page flips'
RAIL_FALLBACK = b'Using normal rail navigation'
MEMORY_KIB = 60 * 1024
LOGS = ('kobra-ui.log', 'kobra-ui.out')

BOOT_KEYS = {'PATH', 'HOME', 'USER', 'LOGNAME', 'SHELL', 'PWD', 'RINKHALS_HOME',
             'RINKHALS_ROOT', 'LANG', 'LANGUAGE', 'TZ', 'LD_LIBRARY_PATH'}
BOOT_PATH = '/usr/sbin:/usr/bin:/sbin:/bin'
FATAL_LOGS = (b'app exited rc=', b'screen restart requested', b'crash reboot',
              b'screen keeps failing to draw; exiting', b'giving up: restarting once')
TOP_LEVEL_TRACEBACK = re.compile(
    rb'^Traceback \(most recent call last\):\r?\n'
    rb'(?:[ \t][^\n]*\n)*?  File "[^"\n]*main\.py", line \d+, in <module>\r?$', re.MULTILINE)


def renameat2(left, right, flags):
    libc = ctypes.CDLL(None, use_errno=True)
    args = (-100, os.fsencode(left), -100, os.fsencode(right), flags)
    if hasattr(libc, 'renameat2'):
        status = libc.renameat2(*args)
    else:
        # ARM EABI Linux syscall number, for RV1106's uClibc without the wrapper.
        require(os.uname().machine.startswith('armv7'), 'renameat2 is unavailable on this host')
        status = libc.syscall(382, *args)
    if status != 0:
        code = ctypes.get_errno()
        raise OSError(code, f'renameat2({left.name}, {right.name}): {os.strerror(code)}')


def marker(path):
    with path.open('xb') as handle:
        os.fsync(handle.fileno())
    fsync_dir(path.parent)


def read_optional(path):
    try:
        return path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return ''


def say(message):
    print(message, flush=True)


class Logs:
    """Only consider output written after this invocation of app.sh start."""

    def __init__(self, tmp):
        self.paths = [tmp / (name + suffix) for name in LOGS for suffix in ('.1', '')]
        self.offsets = {}
        for path in self.paths:
            try:
                info = path.stat()
            except FileNotFoundError:
                continue
            self.offsets[info.st_dev, info.st_ino] = info.st_size

    def fresh(self):
        chunks = []
        for path in self.paths:
            try:
                with path.open('rb') as stream:
                    info = os.fstat(stream.fileno())
                    offset = self.offsets.get((info.st_dev, info.st_ino), 0)
                    stream.seek(offset if offset <= info.st_size else 0)
                    chunks.append(stream.read(512 * 1024))
            except FileNotFoundError:
                continue
        return b'\n'.join(chunks)


class Deployment:
    def __init__(self, root, fake=False, health_seconds=None):
        self.root = root
        self.fake = fake
        self.apps = root / APP_PATH
        self.live = self.apps / APP
        self.backups = self.apps.parent / '.kobra-ui-backups'
        self.stage = self.backups / 'stage'
        self.health_seconds = health_seconds if health_seconds is not None else (3.4 if fake else 20)
        self.journal = None
        self.boot_env = None
        self.can_cleanup = False
        self.original_boot = {}
        self.external_disabled = None
        self.tmp = root / 'tmp'
        self.lock = self.tmp / 'panel.lock'
        self.token = f'kobra-deploy {int(time.time())} {os.getpid()}\n'
        self.held = False
        self.stop_attempted = False
        self.trial_bin = None
        self.original_inode = None

    def point(self, step):
        say(step)
        if self.fake and os.environ.get('KOBRA_POWER_LOSS_AFTER') == step:
            os.kill(os.getpid(), signal.SIGKILL)
        if self.fake and os.environ.get('KOBRA_FAIL_AFTER') == step:
            raise RuntimeError(f'Injected failure after {step}')

    def claim_panel(self):
        queue = self.tmp / 'panel.next'
        require(not read_optional(queue).strip(), 'Panel FIFO is active; retry when the queue is empty')
        require(not os.path.lexists(self.lock), 'Panel lock is already held')
        with tempfile.TemporaryDirectory(prefix='.kobra-deploy-lock-', dir=self.tmp) as scratch:
            prepared = Path(scratch) / 'lock'
            prepared.mkdir(mode=0o700)
            (prepared / 'owner').write_text(self.token, encoding='ascii')
            # Publish a fully populated lock without replacing another owner's lock.
            renameat2(prepared, self.lock, NOREPLACE)
            self.held = True
        require(not read_optional(queue).strip(), 'Panel FIFO gained a waiter during lock acquisition')

    def release_panel(self):
        if not self.held:
            return
        require(read_optional(self.lock / 'owner') == self.token,
                'Panel lock owner changed; leaving it in place')
        subprocess.run(['rm', '-rf', str(self.lock)], check=True)
        self.held = False

    def memory_sample(self):
        data = (self.root / 'proc/meminfo').read_text(encoding='ascii')
        match = re.search(r'^MemAvailable:\s+(\d+)\s+kB$', data, re.MULTILINE)
        require(match is not None, 'MemAvailable is unavailable')
        rss = 0
        if not self.fake:
            status = Path('/proc/self/status').read_text(encoding='ascii')
            rss = int(re.search(r'^VmRSS:\s+(\d+)\s+kB$', status, re.MULTILINE)[1])
        return int(match[1]) + rss

    def memory_preflight(self):
        samples = []
        for _ in range(5):
            samples.append(self.memory_sample())
            time.sleep(0.02 if self.fake else 0.2)
        require(statistics.median(samples) > MEMORY_KIB, 'Median available memory must exceed 60 MiB')

    def space_preflight(self, payload_size, backup_size):
        info = os.statvfs(self.backups)
        free = info.f_bavail * info.f_frsize
        if self.fake and 'KOBRA_FIXTURE_FREE_BYTES' in os.environ:
            free = int(os.environ['KOBRA_FIXTURE_FREE_BYTES'])
        need = 3 * payload_size + backup_size
        require(free >= need, f'Insufficient free flash: need {need} bytes, have {free}')

    def processes(self):
        mains, supervisors = [], []
        for proc in Path('/proc').iterdir():
            if not proc.name.isdigit():
                continue
            try:
                if os.readlink(proc / 'cwd') != str(self.live):
                    continue
                argv = (proc / 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
            program = argv[0].rsplit(b'/', 1)[-1]
            if re.fullmatch(rb'python[0-9.]*', program):
                options = iter(argv[1:])
                for arg in options:
                    if arg in {b'-W', b'-X'}:
                        next(options, None)
                    elif arg in {b'-c', b'-m', b'-'}:
                        break
                    elif not arg.startswith(b'-'):
                        if arg.rsplit(b'/', 1)[-1] == b'main.py':
                            mains.append(proc)
                        break
            elif program in {b'sh', b'ash', b'dash', b'bash'} and argv[1:]:
                if argv[1].rsplit(b'/', 1)[-1] == b'kobra-ui.sh':
                    supervisors.append(proc)
        return mains, supervisors

    def check_live(self, recovery):
        require(not self.live.is_symlink() and (not self.live.exists() or self.live.is_dir()),
                'Live app path is not a real directory')
        if not recovery:
            require(self.launchable(), 'Live app is missing launch files or is disabled')
        mains, supervisors = self.processes()
        require(len(mains) == 1 or (recovery and not mains),
                f'Expected one deployed main.py, found {len(mains)}')
        require(len(supervisors) <= 1, 'More than one deployed supervisor')
        for pidfile, procs in (('kobra-ui-app.pid', mains), ('kobra-ui.pid', supervisors)):
            recorded = read_optional(self.tmp / pidfile).strip()
            require(not recorded or recorded.isascii() and recorded.isdecimal(),
                    f'Invalid PID file: {pidfile}')
            require(not procs or recorded == procs[0].name,
                    f'{pidfile} does not identify the deployed process')
            if recorded and not procs:
                require(not Path('/proc', recorded).exists(),
                        f'{pidfile} identifies a different live process')
        disabled = self.apps / (APP + '.disabled')
        if disabled.is_file():
            self.external_disabled = disabled.read_bytes()
        if self.live.exists():
            self.original_inode = self.live.stat().st_ino
            for name in ('.enabled', '.disabled', '.skip-once'):
                path = self.live / name
                if path.is_file():
                    self.original_boot[name] = path.read_bytes()

    def launchable(self):
        return (all((self.live / name).is_file() for name in ('main.py', 'app.sh', 'kobra-ui.sh'))
                and ((self.live / '.enabled').is_file() or (self.apps / (APP + '.enabled')).is_file())
                and not any((self.live / name).exists() for name in ('.disabled', '.skip-once'))
                and not (self.apps / (APP + '.disabled')).exists())

    @property
    def journal_missing(self):
        return not (self.backups / 'journal.json').is_file() and (
            (self.live / BUILD).exists()
            or any(SNAPSHOT.fullmatch(path.name) for path in self.backups.glob('good-*')))

    def list_builds(self):
        require(not self.journal_missing, 'Rollback journal is missing; run rollback.sh --rebuild-journal')
        journal = Journal(self.backups, read_only=True)
        require(not journal.data.get('rebuilding'), 'Run rollback.sh --rebuild-journal to finish recovery')
        active = build_id(self.live)
        say(f'Active build: {active}')
        target = journal.target(None)
        say(f'Default rollback build: {target if target is not None else "none"}')
        for key in sorted(journal.data['backups'], key=int):
            entry = journal.data['backups'][key]
            require(SNAPSHOT.fullmatch(entry['name']), 'Invalid backup name in journal')
            manifest = json.loads((self.backups / entry['name'] / 'manifest.json').read_text())
            say(f'Build {key}  {manifest.get("label", "")}')

    def rebuild_journal(self):
        from journal import EXCLUDED

        preflight()
        self.claim_panel()
        try:
            self.check_live(False)
            self.memory_preflight()
            self.backups.mkdir(mode=0o700, exist_ok=True)
            require(not self.backups.is_symlink() and self.backups.stat().st_dev == self.apps.stat().st_dev,
                    'Backup directory must be on the same filesystem as apps')
            journal = Journal(self.backups)
            require(not journal.exists or journal.data.get('rebuilding'),
                    'The journal already exists; use rollback.sh --list')
            before = inventory(self.live, EXCLUDED)
            self.start_and_health(allow_legacy=True, adopt=True)
            verify(self.live, before, EXCLUDED)
            old = [path for path in self.backups.iterdir()
                   if path.name == 'stage' or SNAPSHOT.fullmatch(path.name.removesuffix('.partial'))]
            if old:
                saved = Path(tempfile.mkdtemp(prefix='orphaned-', dir=self.backups))
                for path in old:
                    path.rename(saved / path.name)
                fsync_dir(saved)
                fsync_dir(self.backups)
                say(f'Unindexed copies preserved in {saved}')
            journal.data.update(sequence=1, last_good=1, previous_good=None, rebuilding=True)
            journal.save()
            with tempfile.NamedTemporaryFile(mode='w', prefix='.build-adopt-', dir=self.live,
                                             delete=False) as marker_file:
                new_marker = Path(marker_file.name)
                marker_file.write('1\n')
                marker_file.flush()
                os.fchmod(marker_file.fileno(), 0o644)
                os.fsync(marker_file.fileno())
            try:
                new_marker.replace(self.live / BUILD)
                fsync_dir(self.live)
            finally:
                new_marker.unlink(missing_ok=True)
            journal.data.pop('rebuilding')
            journal.save()
            say('Journal rebuilt. Active build 1.')
        finally:
            self.release_panel()

    def prepare(self, restoring):
        self.backups.mkdir(mode=0o700, exist_ok=True)
        require(not self.backups.is_symlink() and self.backups.stat().st_dev == self.apps.stat().st_dev,
                'Backup directory must be on the same filesystem as apps')
        if self.live.exists():
            require(self.live.stat().st_dev == self.apps.stat().st_dev, 'Live app is on another filesystem')
        fsync_dir(self.apps.parent)
        require(not self.journal_missing, 'Rollback journal is missing; run rollback.sh --rebuild-journal')
        self.journal = Journal(self.backups)
        require(not self.journal.data.get('rebuilding'), 'Journal rebuild incomplete; re-run --rebuild-journal')
        require(restoring or not self.journal.data['pending'], 'Interrupted trial detected; run rollback first')
        self.can_cleanup = True
        if self.stage.exists():
            require(self.stage.is_dir() and not self.stage.is_symlink(), 'Unexpected staging path')
            shutil.rmtree(self.stage)
            fsync_dir(self.backups)
        with tempfile.TemporaryDirectory(prefix='.kobra-exchange-', dir=self.apps) as first:
            with tempfile.TemporaryDirectory(prefix='probe-', dir=self.backups) as second:
                left, right = Path(first), Path(second)
                probe_inode = left.stat().st_ino
                renameat2(left, right, EXCHANGE)
                require(right.stat().st_ino == probe_inode, 'App paths do not support atomic exchange')
        # The current supervisor uses bare "reboot" after crash loops. During trial
        # startup, intercept that command for this app and preserve rollback control.
        self.trial_bin = self.lock / ('trial-' + str(os.getpid()))
        self.trial_bin.mkdir()
        guard = self.trial_bin / 'reboot'
        guard.write_text("#!/bin/sh\nprintf '%s\\n' 'Deploy trial suppressed crash reboot' >&2\nexit 1\n",
                         encoding='ascii')
        guard.chmod(0o755)
        self.boot_env = self.start_environment()
        if not self.fake:
            python = subprocess.check_output(['/bin/sh', '-c', 'command -v python'],
                                             env=self.boot_env, text=True, timeout=3).strip()
            require(python.startswith('/'), 'Boot environment does not resolve an absolute Python path')

    def stage_tree(self, source, backup_entries, target):
        if backup_entries is not None:
            subprocess.run(['cp', '-a', str(source), str(self.stage)], check=True)
            verify(self.stage, backup_entries)
            expected = backup_entries
        else:
            self.stage.mkdir(mode=0o755)
            self.stage.chmod(0o755)
            expected = extract(source, self.stage)
            require((self.stage / 'kms_display.py').is_file(), 'Deployment package lacks KMS support')
            if not self.fake:
                pointer = self.stage / 'queued_pointer.py'
                require(pointer.is_file() and 'touch grabbed pid=' in pointer.read_text(encoding='utf-8'),
                        'Deployment package lacks the integrated PID-tagged touch marker')
            require(BUILD not in expected, 'Archive already has a build sequence')
            (self.stage / BUILD).write_text(f'{target}\n')
            (self.stage / BUILD).chmod(0o644)
            expected[BUILD] = inventory_marker(self.stage / BUILD)
            (self.stage / '.disabled').touch()
            (self.stage / '.disabled').chmod(0o644)
            expected['.disabled'] = inventory_marker(self.stage / '.disabled')
        require(all((self.stage / p).is_file() for p in ('app.sh', 'main.py', 'kobra-ui.sh')),
                'Staged app is missing launch files')
        verify(self.stage, expected)
        sync_tree(self.stage, expected)
        fsync_dir(self.backups)

    def enable_stage(self):
        (self.stage / '.disabled').unlink()
        (self.stage / '.enabled').touch()
        (self.stage / '.enabled').chmod(0o644)
        sync_tree(self.stage, {'.enabled': [0o644, 'marker']})

    def start_environment(self):
        # Preserve only boot/loader settings from the existing supervisor.
        # When recovering a stopped app, use the observed boot defaults.
        env = {'PATH': BOOT_PATH, 'HOME': '/root', 'USER': 'root', 'LOGNAME': 'root',
               'SHELL': '/bin/sh', 'PWD': str(self.live), 'RINKHALS_HOME': str(self.apps.parent),
               'RINKHALS_ROOT': os.path.realpath(self.root / 'useremain/rinkhals/.current')}
        _, supervisors = self.processes()
        if not self.fake and supervisors:
            for variable in (supervisors[0] / 'environ').read_bytes().split(b'\0'):
                key, _, value = os.fsdecode(variable).partition('=')
                if key in BOOT_KEYS or re.fullmatch(r'LC_[A-Z_]+', key):
                    env[key] = value
        if self.fake:
            env.update((key, value) for key, value in os.environ.items()
                       if key == 'KOBRA_DEPLOY_FAKE_ROOT' or key.startswith('KOBRA_FIXTURE_'))
            env['KOBRA_PYTHON'] = sys.executable
        env['PATH'] = f'{self.trial_bin}:{env["PATH"]}'
        return env

    def app(self, action, timeout=10):
        command = ['/bin/sh', 'app.sh', action]
        settings = dict(cwd=self.live, env=self.boot_env, stdin=subprocess.DEVNULL)
        if action == 'start':
            subprocess.run(command, **settings, check=True, timeout=timeout)
            return
        # A wedged stop can leave children (for example ffmpeg) using the old tree.
        with subprocess.Popen(command, **settings, start_new_session=True) as stopper:
            try:
                stopper.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(stopper.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stopper.wait()
                raise

    def stop(self, damaged=False):
        force = damaged
        if (self.live / 'app.sh').is_file() and not damaged:
            try:
                self.app('stop', timeout=0.5 if self.fake else 30)
            except subprocess.TimeoutExpired:
                say('App stop timed out; checking the deployed processes')
                force = True
        if force:
            mains, supervisors = self.processes()
            for proc in supervisors + mains:
                try:
                    os.kill(int(proc.name), signal.SIGKILL)
                except ProcessLookupError:
                    pass
        deadline = time.monotonic() + 3
        while any(self.processes()):
            require(time.monotonic() < deadline, 'app.sh stop left a deployed process running')
            time.sleep(0.1)
        if force:
            for name in ('kobra-ui.pid', 'kobra-ui-app.pid'):
                (self.tmp / name).unlink(missing_ok=True)

    def start_and_health(self, *, allow_legacy, checkpoint=False, adopt=False):
        legacy = allow_legacy and not (self.live / 'kms_display.py').exists()
        expect_snapshots = not allow_legacy or (self.live / 'fx_snapshot.so').is_file()
        readiness_deadline = time.monotonic() + (2 if self.fake else 60 if legacy else 30)
        logs = Logs(self.tmp)
        if adopt:
            mains, _ = self.processes()
            require(len(mains) == 1, 'One running live app is required to rebuild the journal')
            if not legacy:
                logs.paths = logs.paths[:2]
                logs.offsets.clear()
            adopted_pid = mains[0].name.encode()
            adoption_proof = re.compile(rb'touch grabbed pid=' + adopted_pid + rb'\r?$', re.MULTILINE)
        else:
            self.app('start', timeout=10)
        if checkpoint:
            self.point('start')
        stable_since = None
        identity = None
        samples = []
        reason = 'waiting for candidate and its supervisor'
        while True:
            now = time.monotonic()
            data = logs.fresh()
            if adopt and not legacy:
                # Discard previous startups recorded ahead of this PID's grab.
                proof = adoption_proof.search(data)
                data = data[proof.start():] if proof else b''
            require(not expect_snapshots or RAIL_FALLBACK not in data,
                    'Startup logged "Using normal rail navigation"; snapshot navigation unavailable')
            require(not (TOP_LEVEL_TRACEBACK.search(data) or any(token in data for token in FATAL_LOGS)),
                    'Startup logs reported an unhandled error or restart')
            mains, supervisors = self.processes()
            require(data.count(b'supervisor entered') <= 1 and data.count(b'launching main.py') <= 1,
                    'Supervisor relaunched during startup')
            require(len(mains) <= 1 and len(supervisors) <= 1, 'Duplicate deployed processes')
            candidate = None
            if mains and supervisors:
                pid, supervisor = mains[0], supervisors[0]
                if (read_optional(self.tmp / 'kobra-ui-app.pid').strip() == pid.name
                        and read_optional(self.tmp / 'kobra-ui.pid').strip() == supervisor.name):
                    candidate = (pid, supervisor)
            require(identity is None or candidate == identity, 'App PID or supervisor changed during startup')
            if candidate:
                identity = candidate
            ready = False
            if candidate:
                pid, _ = candidate
                fds = self.fds(pid)
                touch = str(self.root / 'dev/input/event0') in fds
                if legacy:
                    ready = touch and {str(self.root / 'dev/fb0'), str(self.tmp / LOGS[0])} <= fds
                    reason = 'legacy fbdev screen/touch/log handles missing'
                else:
                    proof = re.search(rb'touch grabbed pid=' + pid.name.encode() + rb'\r?$', data, re.MULTILINE)
                    ready = touch and bool(proof and HOME.search(data)) and KMS in data
                    ready = ready and str(self.root / 'dev/dri/card0') in fds
                    reason = 'Home frame, PID-tagged touch grab or KMS evidence missing'
            if ready and stable_since is None:
                stable_since = now
                identity = candidate
            if stable_since is not None:
                require(ready, f'Candidate lost readiness: {reason}')
                samples.append(self.memory_sample())
                if now - stable_since >= self.health_seconds and len(samples) >= 5:
                    available = statistics.median(samples)
                    require(available > MEMORY_KIB, f'Median available memory is {available:g} KiB')
                    say(f'Healthy main.py PID {pid.name} ({"legacy fbdev" if legacy else "Home, touch grabbed, KMS"}; '
                        f'{self.health_seconds:g}s stable)')
                    return
            else:
                require(now < readiness_deadline, f'Health deadline exceeded: {reason}')
            time.sleep(0.05 if self.fake else 0.2)

    @staticmethod
    def fds(proc):
        targets = set()
        try:
            for fd in (proc / 'fd').iterdir():
                try:
                    targets.add(os.readlink(fd))
                except FileNotFoundError:
                    continue
        except (FileNotFoundError, ProcessLookupError):
            pass
        return targets

    def swap(self, other):
        if self.live.exists():
            renameat2(self.live, other, EXCHANGE)
        else:
            renameat2(other, self.live, NOREPLACE)
        fsync_dir(self.apps)
        fsync_dir(other.parent)

    @staticmethod
    def disable_copy(path):
        (path / '.enabled').unlink(missing_ok=True)
        (path / '.disabled').touch()
        fsync_dir(path)

    def restore(self):
        external = self.apps / (APP + '.disabled')
        if self.external_disabled is not None and not external.exists():
            external.write_bytes(self.external_disabled)
            sync_tree(self.apps, {external.name: [0, 'marker']})
        require(self.original_inode is not None, 'No outgoing directory to restore; verified backup retained')
        if self.live.stat().st_ino != self.original_inode:
            self.stop()
            require(self.stage.stat().st_ino == self.original_inode, 'Previous live inode is missing')
            for name in ('.enabled', '.disabled', '.skip-once'):
                (self.stage / name).unlink(missing_ok=True)
                if name in self.original_boot:
                    (self.stage / name).write_bytes(self.original_boot[name])
            sync_tree(self.stage, {name: [0, 'marker'] for name in self.original_boot})
            self.swap(self.stage)
            self.disable_copy(self.stage)
        elif any(self.processes()):
            self.stop()
        require(self.launchable(), 'Outgoing app is damaged; verified backup retained')
        self.start_and_health(allow_legacy=True)
        say('Automatic rollback verified')

    def cleanup(self, preserve):
        if not self.can_cleanup:
            return
        if not preserve and self.stage.exists():
            shutil.rmtree(self.stage)
            fsync_dir(self.backups)
        for path in self.backups.glob('work-*'):
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
        if not preserve:
            self.journal.prune()

    def run(self, mode, argument, to):
        restoring = mode == 'rollback'
        preserve = committed = False
        prior = None
        try:
            preflight(restoring)
            self.point('standby')
            self.claim_panel()
            self.point('lock')
            self.memory_preflight()
            self.point('memory')
            self.check_live(restoring)
            self.point('process')
            self.prepare(restoring)
            journal = self.journal
            prior = {key: journal.data[key] for key in ('last_good', 'previous_good', 'pending')}
            try:
                current = build_id(self.live)
            except ValueError:
                require(restoring, 'Invalid live build marker')
                current = None
            damaged = (not self.launchable() or current is None
                       or (current != journal.data['last_good'] and not prior['pending']))
            backup_entries = None
            if restoring:
                target = journal.target(to)
                running = len(self.processes()[0]) == 1
                if target is None and (damaged or not running):
                    target = journal.data['last_good']
                pending_rollback = (prior['pending'] or {}).get('mode') == 'rollback'
                if target is None or (target == current and not damaged and running and not pending_rollback):
                    require(not damaged and running, 'No verified backup is available for this recovery')
                    if journal.data['pending']:
                        journal.data['pending'] = None
                        journal.save()
                    say(f'Already at build {current}; no rollback needed')
                    return
                source, backup_entries = journal.entry(target)
                payload_size = source_size(source)
            else:
                source = Path(argument).resolve(strict=True)
                verify_tar_checksum(source)
                require(current == journal.data['last_good'], 'Live build disagrees with the journal; run rollback')
                payload_size = source.stat().st_size
            self.space_preflight(payload_size, 0 if restoring else source_size(self.live))
            sequence = journal.reserve()
            if not restoring:
                target = sequence
            if not restoring:
                journal.snapshot(self.live, current, sequence, lambda: self.point('backup-copy'))
            self.point('backup')
            self.stage_tree(source, backup_entries, target)
            self.point('stage')
            preflight(restoring)
            journal.data['pending'] = dict(old=current, new=target, mode=mode)
            journal.save()
            self.stop_attempted = True
            self.stop(damaged=damaged)
            self.point('stop')
            self.enable_stage()
            self.swap(self.stage)
            if self.stage.exists():
                self.disable_copy(self.stage)
            self.point('swap')
            self.start_and_health(allow_legacy=restoring, checkpoint=True)
            self.point('health')
            self.point('release')
            if restoring:
                (self.apps / (APP + '.disabled')).unlink(missing_ok=True)
                fsync_dir(self.apps)
            journal.data.update(last_good=target, previous_good=None if restoring else current, pending=None)
            if restoring:
                journal.data.pop('last_rolled_back', None)
                journal.data['last_rollback'] = dict(from_build=current, to_build=target, sequence=sequence)
            journal.save()
            committed = True
        except (Exception, KeyboardInterrupt):
            if self.stop_attempted and self.held:
                try:
                    self.restore()
                    self.journal.data.update(prior)
                    self.journal.save()
                except (Exception, KeyboardInterrupt) as error:
                    preserve = True
                    say(f'AUTOMATIC ROLLBACK COULD NOT BE VERIFIED: {error}')
                    say(f'Verified backups: {self.backups}')
            elif self.held:
                say('Aborted before stopping the live app')
            raise
        finally:
            try:
                self.cleanup(preserve)
            except OSError as error:
                say(f'Transaction cleanup requires operator attention: {error}')
                if not committed:
                    raise
            finally:
                self.release_panel()
        say(f'{"Rollback" if restoring else "Deploy"} complete. Active build {target}.')


def inventory_marker(path):
    return [path.stat().st_mode & 0o777, digest(path)]


def interrupted(number, _frame):
    raise InterruptedError(f'Interrupted by signal {number}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('deploy', 'rollback'))
    parser.add_argument('target', nargs='?')
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument('--to', type=int, metavar='BUILD', help='restore a retained build shown by --list')
    operation.add_argument('--list', action='store_true', help='show the active and retained builds')
    operation.add_argument('--rebuild-journal', action='store_true', help='verify and re-adopt the running app')
    parser.add_argument('--health-seconds', type=float, help='stable Home observation window (default 20)')
    parser.add_argument('--result-dir', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.mode == 'deploy' and (not args.target or args.to is not None or args.list or args.rebuild_journal):
        parser.error('deploy requires a package.tar and its adjacent .sha256')
    if args.mode == 'rollback' and args.target:
        parser.error('use rollback.sh [--to BUILD | --list | --rebuild-journal]')
    fake_root = os.environ.get('KOBRA_DEPLOY_FAKE_ROOT')
    if fake_root:
        root = Path(fake_root).resolve(strict=True)
        require(root != Path('/') and (root / '.kobra-deploy-fixture').is_file(),
                'Fake root requires a .kobra-deploy-fixture marker')
        for child in (APP_PATH, 'tmp', 'proc', 'dev'):
            path = root / child
            require(path.is_dir() and path.resolve() == path, f'Unsafe fake-root path: {path}')
    else:
        root = Path('/')
        require(os.uname().machine.startswith('armv7') and os.geteuid() == 0,
                'Run on the printer as root, or use the marked local fixture')
    if args.health_seconds is not None:
        require((0.1 if fake_root else 20) <= args.health_seconds <= 120,
                'Health window must be 20–120 seconds on the printer')
    if args.list:
        Deployment(root, fake=bool(fake_root)).list_builds()
        return
    detach = not fake_root or os.environ.get('KOBRA_FIXTURE_DETACH') == '1'
    if detach and args.result_dir is None:
        base = root / 'useremain/tmp/kobra-deploy'
        base.mkdir(parents=True, exist_ok=True)
        result = Path(tempfile.mkdtemp(prefix='run-', dir=base))
        with (result / 'run.log').open('ab', buffering=0) as log:
            subprocess.Popen([sys.executable, '-I', '-B', __file__, *sys.argv[1:],
                              '--result-dir', str(result)], stdin=subprocess.DEVNULL,
                             stdout=log, stderr=log, start_new_session=True)
        say(f'Trial started in background. Results: {result}')
        return
    seconds = args.health_seconds
    if seconds is None and fake_root and 'KOBRA_FIXTURE_HEALTH_SECONDS' in os.environ:
        seconds = float(os.environ['KOBRA_FIXTURE_HEALTH_SECONDS'])
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)
    try:
        deployment = Deployment(root, fake=bool(fake_root), health_seconds=seconds)
        if args.rebuild_journal:
            deployment.rebuild_journal()
        else:
            deployment.run(args.mode, args.target, args.to)
    except (Exception, KeyboardInterrupt) as error:
        if args.result_dir:
            write_json(args.result_dir / 'result.json', dict(status='failed', error=str(error)))
        raise
    if args.result_dir:
        write_json(args.result_dir / 'result.json', dict(status='ok'))


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f'kobra deployment: {error}')

