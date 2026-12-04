"""Offline rehearsal of the exact shell entry points and transaction checkpoints."""
from contextlib import contextmanager
import http.server
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import textwrap

HERE = Path(__file__).resolve().parent
DEPLOY = HERE.parent
sys.path.insert(0, str(DEPLOY))

from tree import APP, digest, extract, inventory, verify
from transaction import APP_PATH
from journal import BUILD

STEPS = ('standby', 'lock', 'memory', 'process', 'backup', 'stage',
         'stop', 'swap', 'start', 'health', 'release')
APP_SH = """#!/bin/sh
set -eu
case "$1" in
 start) exec "$KOBRA_PYTHON" -B mock_app.py start ;;
 stop) exec "$KOBRA_PYTHON" -B mock_app.py stop ;;
 *) exit 2 ;;
esac
"""
FIXTURE_APP = """import os
from pathlib import Path
import signal
import subprocess
import sys
import time

root = Path(os.environ['KOBRA_DEPLOY_FAKE_ROOT'])


def deployed_cwd(cwd):
    try:
        return os.readlink(cwd) == str(Path.cwd())
    except FileNotFoundError:
        return False


if sys.argv[1] == 'start':
    subprocess.Popen(['sh', 'kobra-ui.sh'], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
else:
    if os.environ.get('KOBRA_FIXTURE_TIMEOUT_STOP'):
        time.sleep(10)
    for name in ('kobra-ui.pid', 'kobra-ui-app.pid'):
        pid_file = root / 'tmp' / name
        if not pid_file.exists():
            continue
        pid = int(pid_file.read_text())
        cwd = Path('/proc') / str(pid) / 'cwd'
        if deployed_cwd(cwd):
            os.kill(pid, signal.SIGTERM)
            deadline = time.monotonic() + 2
            while deployed_cwd(cwd):
                if time.monotonic() >= deadline:
                    sys.exit('Fixture process refused to stop')
                time.sleep(.02)
        pid_file.unlink()
    if os.environ.get('KOBRA_FIXTURE_NONZERO_STOP'):
        sys.exit(1)
"""
MAIN = """import os
from pathlib import Path
import time

if __name__ == '__main__':
    root = Path(os.environ['KOBRA_DEPLOY_FAKE_ROOT'])
    tmp = root / 'tmp'
    new = Path('version.txt').read_text() == 'new'
    fault = os.environ.get('KOBRA_FIXTURE_HEALTH') if new else None
    log = (tmp / 'kobra-ui.log').open('a', buffering=1)
    if not Path('kms_display.py').exists():
        display = (root / 'dev/fb0').open()
        touch = (root / 'dev/input/event0').open()
    else:
        touch = (root / 'dev/input/event0').open()
        if fault not in ('no-grab', 'wrong-grab-pid'):
            log.write(f'touch grabbed pid={os.getpid()}\\n')
        if fault == 'wrong-grab-pid':
            log.write(f'touch grabbed pid={os.getpid() + 1}\\n')
        if fault == 'traceback':
            log.write('Traceback (most recent call last):\\n'
                      '  File "/fixture/main.py", line 99, in <module>\\n'
                      'RuntimeError: unhandled\\n')
        if fault == 'handled-traceback':
            log.write('WARNING thumbnail refresh failed\\n'
                      'Traceback (most recent call last):\\n'
                      '  File "/fixture/main.py", line 51, in refresh\\n'
                      'OSError: thumbnail unavailable\\n')
        if fault == 'rail-fallback':
            log.write('Using normal rail navigation: fx_snapshot.so missing\\n')
        if fault != 'no-ready':
            screen = 'files' if fault == 'wrong-screen' else 'home'
            log.write(f'first LVGL frame rendered: {screen}\\n')
        if fault != 'no-kms':
            log.write('Using KMS page flips\\n')
            display = (root / 'dev/dri/card0').open()
    (tmp / 'kobra-ui-app.pid').write_text(str(os.getpid()))
    if fault in ('low-memory', 'brief-dip'):
        next_meminfo = root / 'proc/next-meminfo'
        next_meminfo.write_text('MemAvailable: 61440 kB\\n')
        next_meminfo.replace(root / 'proc/meminfo')
        if fault == 'brief-dip':
            time.sleep(.07)
            next_meminfo.write_text('MemAvailable: 100000 kB\\n')
            next_meminfo.replace(root / 'proc/meminfo')
    elif not new:
        (root / 'proc/meminfo').write_text('MemAvailable: 100000 kB\\n')
    while True:
        time.sleep(0.1)
"""


class Moonraker(http.server.BaseHTTPRequestHandler):
    state = 'standby'
    fault = None

    def do_GET(self):
        stopped = {'dryer_status': 'stop', 'dryer_target_temp': 0, 'dryer_remaining': 0}
        hub = {'status': 'ready', 'slots': [{'status': 'ready'}] * 4,
               'dryer_status': {'status': 'stop', 'target_temp': 0, 'remaining_time': 0}}
        raw = {'ext_spool_status': 'ready', 'cutter_state': 0, 'filament_hubs': [hub]}
        mmu = {'action': 'Idle', 'operation': '', 'is_paused': False, 'print_state': 'unknown',
               'espooler_active': '', 'filament_direction': 0, 'gate_status': [1, 1, 0, 0], 'num_gates': 4}
        heaters = {'available_heaters': ['extruder', 'heater_bed']}
        mutations = {'loading': (mmu, 'action', 'Loading'), 'operation': (mmu, 'operation', 'feed'),
                     'paused': (mmu, 'is_paused', True), 'espooler': (mmu, 'espooler_active', 'assist'),
                     'filament-motion': (mmu, 'filament_direction', 1),
                     'slot-shift': (mmu, 'gate_status', [1, -1, 0, 0]),
                     'dryer-countdown': (stopped, 'dryer_remaining', 3600),
                     'cutter': (raw, 'cutter_state', 1), 'hub-busy': (hub, 'status', 'busy'),
                     'ace': (stopped, 'dryer_status', 'drying'),
                     'hub': (hub['dryer_status'], 'status', 'drying')}
        if self.fault in mutations:
            obj, field, value = mutations[self.fault]
            obj[field] = value
        if self.path == '/server/job_queue/status':
            result = {'queue_state': 'ready', 'queued_jobs': ['job'] if self.fault == 'queue' else []}
        elif self.path == '/printer/objects/list':
            result = {'objects': ['heaters', 'mmu', 'mmu_machine', 'filament_hub']}
        elif self.path == '/printer/objects/query?heaters=available_heaters':
            result = {'status': {'heaters': heaters}}
        else:
            assert self.path.startswith('/printer/objects/query?print_stats=state')
            result = {'status': {'print_stats': {'state': self.state}, 'idle_timeout': {'state': 'Idle'},
                                 'webhooks': {'state': 'ready'}, 'heater_bed': {'target': 0, 'temperature': 25},
                                 'extruder': {'target': 220 if self.fault == 'heater' else 0, 'temperature': 25},
                                 'heaters': {} if self.fault == 'heater-discovery' else heaters,
                                 'mmu': mmu, 'mmu_machine': {'num_units': 1, 'unit_0': stopped},
                                 'filament_hub': raw}}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({'result': result}).encode())

    def log_message(self, *_):
        pass


def app_tree(root, version):
    root.mkdir(parents=True)
    (root / 'app.sh').write_text(APP_SH)
    (root / 'kobra-ui.sh').write_text('''#!/bin/sh
echo $$ > "$KOBRA_DEPLOY_FAKE_ROOT/tmp/kobra-ui.pid"
"$KOBRA_PYTHON" -B main.py
echo 'app exited rc=1 (crash 1)' >> "$KOBRA_DEPLOY_FAKE_ROOT/tmp/kobra-ui.out"
''')
    (root / 'app.json').write_text('{}\n')
    (root / 'main.py').write_text(MAIN)
    (root / 'mock_app.py').write_text("if __name__ == '__main__':\n" + textwrap.indent(FIXTURE_APP, '    '))
    (root / 'moon.py').write_text('value = 1\n')
    (root / 'kms_display.py').write_text('mode = "KMS"\n')
    (root / 'version.txt').write_text(version)


def make_new(root):
    app_tree(root, 'new')
    (root / 'hero/kobra_printer').mkdir(parents=True)
    (root / 'hero/kobra_printer/manifest.json').write_text('{}\n')
    (root / 'fonts').mkdir()
    for font in ('Bold', 'ExtraBold', 'Medium', 'SemiBold'):
        (root / f'fonts/Inter-{font}.ttf').write_text('fixture font\n')
    # ELF stand-ins are never loaded by the fake app. The integration build
    # separately packages the actual ARM artifacts.
    header = bytearray(52)
    header[:7] = b'\x7fELF\x01\x01\x01'
    header[16:20] = b'\x03\x00\x28\x00'
    for binary in ('ui_transition.so', 'libinstant_fx.so', 'hero_tint_worker'):
        (root / binary).write_bytes(header)
    snapshot = DEPLOY.parent / 'app/fx_snapshot.so'
    shutil.copyfile(os.environ.get('KOBRA_FX_SNAPSHOT', snapshot), root / snapshot.name)
    for host_only in ('check-fail.py', 'tests/test_fail.py', 'fixtures/fail.py', 'pack_turntable.py',
                      'artifacts/tuned/lvgl/__init__.py'):
        path = root / host_only
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('import definitely_not_a_real_module\n')


def call(script, *args, env=None, cwd=None, ok=True):
    result = subprocess.run(['sh', str(DEPLOY / script), *map(str, args)], cwd=cwd,
                            env=env, capture_output=True, text=True, timeout=30)
    if ok:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


@contextmanager
def fixture(parent, name, *, legacy=False):
    root = parent / name
    live = root / APP_PATH / APP
    app_tree(live, 'old')
    (live / '.enabled').touch()
    for directory in ('tmp', 'proc', 'dev/dri', 'dev/input'):
        (root / directory).mkdir(parents=True, exist_ok=True)
    (root / 'dev/input/event0').touch()
    if legacy:
        (live / 'kms_display.py').unlink()
        (root / 'dev/fb0').touch()
        (root / 'dev/input/event0').touch()
    (root / '.kobra-deploy-fixture').touch()
    (root / 'proc/meminfo').write_text('MemAvailable: 100000 kB\n')
    (root / 'dev/dri/card0').touch()
    env = {**os.environ, 'KOBRA_DEPLOY_FAKE_ROOT': str(root), 'KOBRA_PYTHON': sys.executable}
    start = lambda: subprocess.run(['sh', 'app.sh', 'start'], cwd=live, env=env, check=True)
    start()
    pid_file = root / 'tmp/kobra-ui-app.pid'
    deadline = time.monotonic() + 5
    while not pid_file.exists() or not pid_file.stat().st_size:
        assert time.monotonic() < deadline, 'Fixture did not start'
        time.sleep(.01)
    original_pid = pid_file.read_text()
    try:
        yield root, live, env, original_pid
    finally:
        if live.is_dir() and (live / 'app.sh').is_file():
            subprocess.run(['sh', 'app.sh', 'stop'], cwd=live, env=env, check=True)
        else:
            for name in ('kobra-ui.pid', 'kobra-ui-app.pid'):
                try:
                    os.kill(int((root / 'tmp' / name).read_text()), signal.SIGTERM)
                except (FileNotFoundError, ProcessLookupError):
                    pass


def verify_live(live, expected):
    verify(live, expected, exclude=(BUILD,))
    assert (live / '.enabled').is_file()
    assert not (live / '.disabled').exists()


def verify_bytecode(root):
    for source in root.rglob('*.py'):
        pyc = source.parent / '__pycache__' / f'{source.stem}.cpython-311.pyc'
        with pyc.open('rb') as stream:
            header = stream.read(16)
        assert header[:8] == b'\xa7\r\r\n\0\0\0\0', pyc
        attrs = source.stat()
        assert int.from_bytes(header[8:12], 'little') == int(attrs.st_mtime), source
        assert int.from_bytes(header[12:16], 'little') == attrs.st_size, source


def rehearsal(parent):
    src = parent / 'new-src'
    make_new(src)
    out = parent / 'packages'
    call('build-package.sh', src, '--output-dir', out)
    package, = out.glob('*.tar')
    dest = parent / 'fresh-extract'
    dest.mkdir()
    expected_new = extract(package, dest)
    assert all(not (dest / name).exists() for name in ('tests', 'fixtures', 'check-fail.py',
                                                       'pack_turntable.py', 'artifacts/tuned'))
    assert (dest / 'hero_tint_worker').stat().st_mode & 0o111 == 0o111
    verify_bytecode(dest)
    print('PASS package manifest, modes, exclusions and 3.11 bytecode', flush=True)

    for name in ('fx_snapshot.so', 'libinstant_fx.so'):
        assert expected_new[name][1] == digest(src / name) == digest(dest / name)
        tampered = parent / f'tampered-{name}.tar'
        shutil.copyfile(package, tampered)
        with tarfile.open(tampered) as archive:
            last_byte = archive.getmember(name).offset_data + archive.getmember(name).size - 1
        with tampered.open('r+b') as stream:
            stream.seek(last_byte)
            stream.write(b'\xff')
        target = parent / f'extract-{name}'
        target.mkdir()
        try:
            extract(tampered, target)
        except RuntimeError as error:
            assert name in str(error) and 'Inventory mismatch' in str(error)
        else:
            raise AssertionError(f'Archive accepted corrupt {name}')
    print('PASS snapshot and legacy composer archive checksums', flush=True)

    absent = parent / 'absent-src'
    shutil.copytree(src, absent)
    (absent / 'libinstant_fx.so').unlink()
    absent_out = parent / 'absent-pkg'
    result = call('build-package.sh', absent, '--output-dir', absent_out)
    absent_tar, = absent_out.glob('*.tar')
    absent_dest = parent / 'absent-extract'
    absent_dest.mkdir()
    absent_entries = extract(absent_tar, absent_dest)
    assert 'libinstant_fx.so' not in absent_entries and 'optional libinstant_fx.so is absent' in result.stdout
    assert {'ui_transition.so', 'fx_snapshot.so'} <= absent_entries.keys()
    wrong = absent / 'fx_snapshot.so'
    wrong.unlink()
    for diagnostic in ('missing: fx_snapshot.so', 'Wrong fx_snapshot.so SHA-256'):
        result = call('build-package.sh', absent, '--output-dir', absent_out, ok=False)
        assert result.returncode and diagnostic in result.stderr, result
        assert list(absent_out.glob('*.tar')) == [absent_tar]
        wrong.write_bytes(b'wrong')
    print('PASS missing or wrong ARM snapshot is rejected; legacy composer is optional', flush=True)

    # A lazy dependency caught by the app would escape a plain top-level import.
    (src / 'moon.py').write_text('def lazy():\n    import missing_kobra_dependency\n')
    result = call('build-package.sh', src, '--output-dir', out, ok=False)
    assert result.returncode and 'missing_kobra_dependency' in result.stderr, result
    assert list(out.glob('*.tar')) == [package]
    print('PASS exact archive rejects a missing lazy import', flush=True)

    with fixture(parent, 'success') as (root, live, env, _):
        expected_old = inventory(live)
        with (root / 'tmp/kobra-ui.log').open('a') as old_log:
            old_log.write('Using normal rail navigation: stale warning from previous build\n')
        expected_new['.enabled'] = expected_old['.enabled']
        installed = call('deploy.sh', package, env=env)
        assert 'Healthy main.py' in installed.stdout
        verify_live(live, expected_new)
        verify_bytecode(live)
        backups = live.parent.parent / '.kobra-ui-backups'
        backup, = backups.glob('good-*')
        manifest = json.loads((backup / 'manifest.json').read_text())
        assert (backup / 'app/.disabled').exists() and not (backup / 'app/.enabled').exists()
        verify(backup / 'app', manifest['entries'])
        call('rollback.sh', env=env)
        verify_live(live, expected_old)
        again = call('rollback.sh', env=env)
        assert 'no rollback needed' in again.stdout
        verify_live(live, expected_old)
        call('rollback.sh', '--to', '0', env=env)
        assert not (root / 'tmp/panel.lock').exists()
        before = inventory(root / 'useremain')
        plan = call('stock-screen.sh', '--dry-run', cwd=root, env=env)
        assert 'disable_app 90-kobra-ui' in plan.stdout
        assert 'is_app_enabled 90-kobra-ui' in plan.stdout
        verify(root / 'useremain', before)
        print('PASS deploy, latest rollback, named rollback and stock-screen dry run', flush=True)

    with fixture(parent, 'legacy-recovery', legacy=True) as (root, live, env, _):
        expected_old = inventory(live)
        result = call('deploy.sh', package, env={**env, 'KOBRA_FAIL_AFTER': 'swap'}, ok=False)
        assert result.returncode == 1 and 'Automatic rollback verified' in result.stdout, result
        assert 'legacy fbdev' in result.stdout, result
        verify_live(live, expected_old)
        print('PASS explicit legacy fbdev recovery check', flush=True)

    with fixture(parent, 'corrupt-archive') as (root, live, env, _):
        expected_old = inventory(live)
        archive = root / 'corrupt.tar'
        shutil.copyfile(package, archive)
        archive.with_name('corrupt.tar.sha256').write_text(f'{digest(archive)}  {archive.name}\n')
        with archive.open('ab') as stream:
            stream.write(b'corruption')
        result = call('deploy.sh', archive, env=env, ok=False)
        assert result.returncode == 1 and 'Archive SHA256 mismatch' in result.stderr, result
        assert not (root / 'tmp/panel.lock').exists()
        verify_live(live, expected_old)
        print('PASS corrupted archive rejected before backup or stop', flush=True)

    for step in STEPS:
        with fixture(parent, 'failure-' + step) as (root, live, env, original_pid):
            expected_old = inventory(live)
            result = call('deploy.sh', package, env={**env, 'KOBRA_FAIL_AFTER': step}, ok=False)
            assert result.returncode == 1 and f'Injected failure after {step}' in result.stderr, result
            verify_live(live, expected_old)
            assert not (root / 'tmp/panel.lock').exists()
            assert not (live.parent.parent / '.kobra-ui-backups/stage').exists()
            recorded = (root / 'tmp/kobra-ui-app.pid').read_text()
            crossed_stop = STEPS.index(step) >= STEPS.index('stop')
            assert ('Automatic rollback verified' in result.stdout) == crossed_stop, result
            assert (recorded != original_pid) == crossed_stop
            print(f'PASS failure after {step}: {"rollback verified" if crossed_stop else "old process preserved"}',
                  flush=True)

    for step in STEPS:
        with fixture(parent, 'interrupt-' + step) as (root, live, env, _):
            expected_old = inventory(live)
            result = call('deploy.sh', package, env={**env, 'KOBRA_POWER_LOSS_AFTER': step}, ok=False)
            assert result.returncode == -signal.SIGKILL, result
            after_exchange = STEPS.index(step) >= STEPS.index('swap')
            verify_live(live, expected_new if after_exchange else expected_old)
            stage = live.parent.parent / '.kobra-ui-backups/stage'
            if stage.exists():
                assert not stage.is_relative_to(live.parent)
                assert (stage / '.disabled').is_file() and not (stage / '.enabled').exists()
            if after_exchange:
                # Recreate the effect of tmpfs reset and use the normal rollback
                # entry point with the same persisted app and staging directories.
                lock = root / 'tmp/panel.lock'
                if lock.exists():
                    shutil.rmtree(lock)
                call('rollback.sh', env=env)
                verify_live(live, expected_old)
            print(f'PASS SIGKILL after {step}: complete {"new" if after_exchange else "old"} live tree',
                  flush=True)

    for fault in ('traceback', 'no-ready', 'no-kms', 'low-memory', 'wrong-screen', 'no-grab', 'wrong-grab-pid',
                  'rail-fallback'):
        with fixture(parent, 'health-' + fault) as (root, live, env, _):
            expected_old = inventory(live)
            result = call('deploy.sh', package, env={**env, 'KOBRA_FIXTURE_HEALTH': fault}, ok=False)
            assert result.returncode == 1 and 'Automatic rollback verified' in result.stdout, result
            if fault == 'rail-fallback':
                assert 'snapshot navigation unavailable' in result.stderr, result
            verify_live(live, expected_old)
            assert not (root / 'tmp/panel.lock').exists()
            print(f'PASS fresh health rejection: {fault}', flush=True)

    with fixture(parent, 'journal-skew') as (root, live, env, _):
        (live / 'cache').mkdir()
        (live / 'cache/thumbnail.bin').write_bytes(b'cache data')
        book = live.parent.parent / '.kobra-ui-backups'
        for zone in ('AHEAD-14', 'BEHIND+12', 'AHEAD-14', 'BEHIND+12'):
            call('deploy.sh', package, env={**env, 'TZ': zone})
        journal = json.loads((book / 'journal.json').read_text())
        assert journal['last_good'] == 4 and journal['previous_good'] == 3
        assert set(journal['backups']) == {'2', '3'}
        assert len(list(book.glob('good-*'))) == 2
        assert not list(book.glob('good-*/app/cache'))
        assert sorted(p.name for p in live.parent.iterdir()) == [APP]
        call('rollback.sh', env=env)
        assert (live / BUILD).read_text().strip() == '3'
        call('rollback.sh', env=env)
        assert (live / BUILD).read_text().strip() == '3'
        call('rollback.sh', '--to', '2', env=env)
        assert (live / BUILD).read_text().strip() == '2'
        journal = json.loads((book / 'journal.json').read_text())
        assert journal['last_rollback']['to_build'] == 2
        assert journal['sequence'] == 6 and journal['previous_good'] is None
        print('PASS clock skew, two-backup retention, idempotent rollback and explicit older sequence', flush=True)

    with fixture(parent, 'backup-cache') as (root, live, env, _):
        cache = live / 'cache'
        cache.mkdir()
        (cache / 'thumb.bin').write_bytes(b'thumbnail')
        book = live.parent.parent / '.kobra-ui-backups'
        call('deploy.sh', package, env=env)
        assert not list(book.glob('good-*/app/cache'))
        call('rollback.sh', env=env)
        assert not (live / 'cache').exists()
        print('PASS thumbnail cache excluded from the actual retained backup', flush=True)

    with fixture(parent, 'space-and-partial') as (root, live, env, original_pid):
        book = live.parent.parent / '.kobra-ui-backups'
        low = call('deploy.sh', package, env={**env, 'KOBRA_FIXTURE_FREE_BYTES': str(3 * package.stat().st_size)}, ok=False)
        assert low.returncode == 1 and 'Insufficient free flash' in low.stderr, low
        partial = call('deploy.sh', package, env={**env, 'KOBRA_FAIL_AFTER': 'backup-copy'}, ok=False)
        assert partial.returncode == 1 and 'backup-copy' in partial.stderr, partial
        assert not list(book.glob('*.partial')) and not list(book.glob('good-*'))
        assert (root / 'tmp/kobra-ui-app.pid').read_text() == original_pid
        print('PASS flash threshold includes backup size and partial-copy failure removes it', flush=True)

    src = parent / 'late-src'
    make_new(src)
    (src / 'main.py').write_text(MAIN.replace('    while True:\n        time.sleep(0.1)\n',
                                                '    time.sleep(3)\n    raise SystemExit(1)\n'))
    call('build-package.sh', src, '--output-dir', parent / 'late-pkg')
    late, = (parent / 'late-pkg').glob('*.tar')
    with fixture(parent, 'late-crash') as (root, live, env, _):
        result = call('deploy.sh', late, '--health-seconds', '3.4', env=env, ok=False)
        assert result.returncode == 1 and 'Automatic rollback verified' in result.stdout, result
        assert (live / 'version.txt').read_text() == 'old'
        print('PASS crash three seconds after Home triggers verified rollback', flush=True)

    for state in ('complete', 'cancelled', 'error'):
        with fixture(parent, 'damaged-' + state) as (root, live, env, _):
            env = {**env, 'KOBRA_FIXTURE_NONZERO_STOP': '1'}
            call('deploy.sh', package, env=env)
            (live / 'app.sh').unlink()
            Moonraker.state = state
            try:
                call('rollback.sh', env=env)
            finally:
                Moonraker.state = 'standby'
            assert (live / 'version.txt').read_text() == 'old'
            print(f'PASS rollback in {state} with damaged launch script', flush=True)

    with fixture(parent, 'handled-traceback') as (root, live, env, _):
        result = call('deploy.sh', package, env={**env, 'KOBRA_FIXTURE_HEALTH': 'handled-traceback'})
        assert 'Deploy complete.' in result.stdout
        print('PASS handled warning traceback does not fail a healthy trial', flush=True)

    with fixture(parent, 'stop-timeout') as (root, live, env, _):
        result = call('deploy.sh', package, env={**env, 'KOBRA_FIXTURE_TIMEOUT_STOP': '1'})
        assert 'App stop timed out' in result.stdout and 'Deploy complete.' in result.stdout, result
        print('PASS timed-out stop terminates only the outgoing app and continues', flush=True)

    for state in ('complete', 'cancelled', 'error'):
        with fixture(parent, 'deploy-state-' + state) as (root, live, env, _):
            Moonraker.state = state
            try:
                call('deploy.sh', package, env=env)
            finally:
                Moonraker.state = 'standby'
            print(f'PASS idle deploy in {state}', flush=True)

    for fault in ('loading', 'operation', 'paused', 'espooler', 'filament-motion',
                  'slot-shift', 'dryer-countdown', 'cutter', 'hub-busy', 'heater-discovery'):
        with fixture(parent, 'idle-guard-' + fault) as (root, live, env, original_pid):
            Moonraker.fault = fault
            try:
                for command, args in (('deploy.sh', (package,)), ('rollback.sh', ())):
                    result = call(command, *args, env=env, ok=False)
                    assert result.returncode == 1, result
            finally:
                Moonraker.fault = None
            assert (root / 'tmp/kobra-ui-app.pid').read_text() == original_pid
            print(f'PASS stockload guard blocks {fault} for deploy and rollback', flush=True)

    for loss in ('journal', 'directory'):
        with fixture(parent, 'lost-' + loss) as (root, live, env, _):
            call('deploy.sh', package, env=env)
            call('deploy.sh', package, env=env)
            book = live.parent.parent / '.kobra-ui-backups'
            if loss == 'journal':
                (book / 'journal.json').unlink()
            else:
                shutil.rmtree(book)
            result = call('rollback.sh', env=env, ok=False)
            assert result.returncode == 1 and '--rebuild-journal' in result.stderr, result
            pid = (root / 'tmp/kobra-ui-app.pid').read_text()
            result = call('rollback.sh', '--rebuild-journal', env=env)
            assert 'Journal rebuilt. Active build 1.' in result.stdout
            assert (live / BUILD).read_text().strip() == '1'
            assert (root / 'tmp/kobra-ui-app.pid').read_text() == pid
            if loss == 'journal':
                assert len(list(book.glob('orphaned-*/good-*'))) == 2
            call('deploy.sh', package, env=env)
            listed = call('rollback.sh', '--list', env=env)
            assert 'Active build: 2' in listed.stdout and 'Build 1' in listed.stdout, listed
            call('rollback.sh', '--to', '1', env=env)
            assert (live / BUILD).read_text().strip() == '1'
            journal = json.loads((book / 'journal.json').read_text())
            assert 'last_rolled_back' not in journal and not list(book.glob('rolled-back-*'))
            print(f'PASS recover missing {loss}, list build number and roll back without a copy', flush=True)

    with fixture(parent, 'missing-live') as (root, live, env, _):
        call('deploy.sh', package, env=env)
        subprocess.run(['sh', 'app.sh', 'stop'], cwd=live, env=env, check=True)
        shutil.rmtree(live)
        call('rollback.sh', env=env)
        assert (live / 'version.txt').read_text() == 'old'
        print('PASS rollback recovers a missing live app directory', flush=True)

    with fixture(parent, 'brief-dip') as (root, live, env, _):
        call('deploy.sh', package, env={**env, 'KOBRA_FIXTURE_HEALTH': 'brief-dip'})
        assert (live / 'version.txt').read_text() == 'new'
        print('PASS a transient low-memory sample does not fail the median gate', flush=True)

    with fixture(parent, 'detached') as (root, live, env, _):
        launched = call('deploy.sh', package, env={**env, 'KOBRA_FIXTURE_DETACH': '1'})
        result = Path(launched.stdout.strip().split('Results: ')[1])
        deadline = time.monotonic() + 10
        while not (result / 'result.json').exists():
            assert time.monotonic() < deadline, (result / 'run.log').read_text()
            time.sleep(.05)
        assert json.loads((result / 'result.json').read_text()) == {'status': 'ok'}
        assert 'Deploy complete. Active build 1.' in (result / 'run.log').read_text()
        print('PASS detached launch persists transcript and result after parent exits', flush=True)

    with fixture(parent, 'preflight') as (root, live, env, _):
        expected_old = inventory(live)
        for fault in ('queue', 'heater', 'ace', 'hub'):
            Moonraker.fault = fault
            result = call('deploy.sh', package, env=env, ok=False)
            assert result.returncode == 1 and 'Aborted before' not in result.stdout, result
            Moonraker.fault = None
            print(f'PASS stockload preflight blocks active {fault}', flush=True)
        Moonraker.state = 'printing'
        result = call('deploy.sh', package, env=env, ok=False)
        Moonraker.state = 'standby'
        assert result.returncode == 1 and 'print state is printing' in result.stderr
        lock = root / 'tmp/panel.lock'
        lock.mkdir()
        (lock / 'owner').write_text('other-track\n')
        result = call('deploy.sh', package, env=env, ok=False)
        assert result.returncode == 1 and 'already held' in result.stderr
        assert (lock / 'owner').read_text() == 'other-track\n'
        verify_live(live, expected_old)
        print('PASS printing preflight and foreign lock preservation', flush=True)


def main():
    guard_source = os.environ.get('KOBRA_GUARD_SOURCE')
    source = Path(guard_source) if guard_source else DEPLOY.parent / 'app/reboot_guard.py'
    if guard_source or source.is_file():
        subprocess.run([sys.executable, '-B', str(HERE / 'sync-stockload-guard.py'),
                        '--check', str(source)], check=True)
        print('PASS vendored preflight matches the stockload source', flush=True)
    os.environ['KOBRA_FIXTURE_HEALTH_SECONDS'] = '0.25'
    with http.server.ThreadingHTTPServer(('127.0.0.1', 7125), Moonraker) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory(prefix='kobra-deploy-rehearsal-') as scratch:
                rehearsal(Path(scratch))
        finally:
            server.shutdown()
            worker.join()


if __name__ == '__main__':
    main()

