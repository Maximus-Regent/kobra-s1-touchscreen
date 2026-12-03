"""Hold the panel for a paired L8 + KMS transition comparison."""
import json
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time
from urllib.request import ProxyHandler, build_opener
from urllib.error import URLError
from urllib.parse import urlsplit

import panel_l8_fixture as fixture
import panel_state as panel
from rp import touch


ROOT = Path.cwd()
TOOLS = ROOT / 'tools'
RUNTIME = Path('/tmp/fx60-rga')
DEPLOYED = panel.DEPLOYED
LOCK = Path('/tmp/panel.lock/owner')
FAKE = 'http://127.0.0.1:7199'
POINTS = {'home': (52, 48), 'files': (52, 205)}
OPENER = build_opener(ProxyHandler({}))
DEVICE = '/dev/input/event0'
READY_S = 20
FADE_ONLY = (ROOT / 'fade-only').exists()


def log(kind, **fields):
    print(json.dumps(dict(event=kind, ns=time.monotonic_ns(), **fields)), flush=True)


def traced_fixture(handler):
    class RecordingFixture(handler):
        def send_response_only(self, code, message=None):
            if urlsplit(self.path).path == '/websocket':
                log('moon-websocket-response', label=getattr(self.server, 'fx_arm', None), status=code)
            return super().send_response_only(code, message)

    return RecordingFixture


def idle():
    url = 'http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state'
    with OPENER.open(url, timeout=4) as response:
        status = json.load(response)['result']['status']
    if status['print_stats']['state'] not in ('standby', 'complete') or status['webhooks']['state'] != 'ready':
        raise RuntimeError(f'Printer is not idle and ready: {status}')


def identity(name):
    for pid, argv, _, _ in panel.processes():
        if argv and Path(os.fsdecode(argv[0])).name == name:
            return pid
    raise RuntimeError(f'{name} is missing')


def available():
    with open('/proc/meminfo') as stream:
        return int(next(line.split()[1] for line in stream if line.startswith('MemAvailable:')))


def kernel():
    return subprocess.check_output(['dmesg'], text=True, timeout=4)


def check_kernel(before):
    after = kernel()
    (ROOT / 'kernel-after.log').write_text(after)
    errors = re.compile(r'Oops|Internal error|Call trace|BUG:|out of memory|watchdog|(?:drm|vop|rga).*?(?:err|fail|timeout)',
                        re.I)
    known = set(before.splitlines())
    if any(errors.search(line) for line in after.splitlines() if line not in known):
        raise RuntimeError('New kernel error during panel session')


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=4)


def wait_ready(label, predicate, deadline):
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.10)
    raise TimeoutError(f'{label} readiness timed out')


def proxy_ready():
    try:
        with OPENER.open(FAKE + '/bench-ready', timeout=.12) as response:
            return response.status == 200 and json.load(response).get('fake') is True
    except (URLError, OSError, ValueError):
        return False


def process_ready(proc, trace_path):
    if proc.poll() is not None:
        raise RuntimeError(f'App exited before readiness: {proc.returncode}')
    try:
        pid = int(RUNTIME.joinpath('app.pid').read_text())
    except (OSError, ValueError):
        return False
    if pid != proc.pid:
        raise RuntimeError('App PID file did not match the launched process')
    return trace_path.is_file()


class Guard:
    def __init__(self):
        self.stock = identity('K3SysUi')
        self.camera = identity('mjpg_streamer')
        self.minimum = available()
        self.check()

    def check(self):
        panel.stock_paused(self.stock)
        if Path(f'/proc/{self.camera}/comm').read_text().strip() != 'mjpg_streamer':
            raise RuntimeError('Camera process stopped')
        memory = available()
        self.minimum = min(memory, self.minimum)
        if memory <= 60 * 1024:
            raise RuntimeError(f'MemAvailable crossed the 60 MiB floor: {memory} KiB')


class Trace:
    def __init__(self, path, proc, guard):
        self.stream = path.open()
        self.proc, self.guard = proc, guard
        self.rows = []
        self.checked_at = 0

    def wait(self, pred, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            pos = self.stream.tell()
            line = self.stream.readline()
            while line.endswith('\n'):
                row = json.loads(line)
                if row['event'] == 'failure':
                    raise RuntimeError(row['detail'])
                self.rows.append(row)
                pos = self.stream.tell()
                line = self.stream.readline()
            self.stream.seek(pos)
            for row in reversed(self.rows):
                if pred(row):
                    return row
            if self.proc.poll() is not None:
                raise RuntimeError(f'App exited with status {self.proc.returncode}')
            now = time.monotonic()
            if now - self.checked_at >= .5:
                self.guard.check()
                self.checked_at = now
            time.sleep(.005)
        raise TimeoutError(f'Timed out waiting for a trace event in {self.stream.name}')

    def event(self, kind, since=0, timeout=5, **identity):
        try:
            return self.wait(lambda row: row['event'] == kind and row['ns'] >= since and
                             all(row[key] == value for key, value in identity.items()), timeout)
        except TimeoutError as error:
            raise TimeoutError(f'{self.stream.name}: did not observe {kind} {identity}') from error


class Touch:
    def __init__(self, fd):
        self.fd, self.contact = fd, 900

    def tap(self, tab):
        self.contact += 1
        x, y = POINTS[tab]
        down = time.monotonic_ns()
        touch(self.fd, x, y, True, self.contact)
        try:
            time.sleep(.045)
        finally:
            up = time.monotonic_ns()
            touch(self.fd, x, y, False, 0)
        return down, up


def sample_timeout(deadline, per_event):
    if deadline is None:
        return per_event
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError('Fade arm time budget exhausted')
    return min(remaining, per_event)


def run_sample(trace, touch_input, tab, trial, interrupted=False, *,
               allow_cache_miss=False, deadline=None, attempt=None):
    sample_timeout(deadline, 5)
    down, up = touch_input.tap(tab)
    nav = trace.event('nav', down, tab=tab, timeout=sample_timeout(deadline, 5))
    initial = trace.wait(lambda row: row['ns'] >= nav['ns'] and row.get('tab') == tab and
                         row['event'] in ('first', 'cache-miss'), timeout=sample_timeout(deadline, 5))
    if initial['event'] == 'cache-miss':
        log('rail-cache-miss', attempt=attempt, trial=trial, tab=tab, keeper=initial)
        if not allow_cache_miss or interrupted:
            raise RuntimeError(f'{tab} cache became ineligible after the tap: {initial}')
        committed = trace.event('view', nav['ns'], tab=tab, timeout=sample_timeout(deadline, 5))
        cut = trace.event('cut-presented', nav['ns'], tab=tab, timeout=sample_timeout(deadline, 5))
        log('rail-cut-confirmed', attempt=attempt, tab=tab, view_ns=committed['ns'], frame=cut)
        return None
    run = initial['run']
    prep = trace.event('start', nav['ns'], run=run, timeout=sample_timeout(deadline, 5))
    reverse_down = reverse_up = None
    if interrupted:
        reverse_down, reverse_up = touch_input.tap('home')
    done = trace.event('complete', nav['ns'], run=run, timeout=sample_timeout(deadline, 5))
    watchdog = done.get('watchdog', False)
    if len(done['frames']) != done['planned'] and not (interrupted or watchdog or done.get('paced', False)):
        raise RuntimeError(f'Expected all {done["planned"]} output frames, found {len(done["frames"])}')

    if interrupted:
        reverse_nav = trace.event('nav', reverse_up, tab='home', timeout=sample_timeout(deadline, 5))
        reverse_view = trace.event('view', reverse_nav['ns'], tab='home', timeout=sample_timeout(deadline, 5))
        delivered = [row for row in trace.rows if row['event'] == 'contact' and down <= row['ns'] < reverse_nav['ns']]
        last = done['frames'][-1]['timestamp_ns']
        if (not initial['frame']['timestamp_ns'] < reverse_down < last or len(delivered) != 2 or
                abs(delivered[0]['y'] - POINTS['files'][1]) > 3 or
                abs(delivered[1]['y'] - POINTS['home'][1]) > 3 or
                not delivered[0]['ns'] < nav['ns'] < delivered[1]['ns'] < reverse_nav['ns']):
            raise RuntimeError(f'Mid-transition tap arrived out of order or outside transition: {delivered}')
        log('input-order', trial=trial, run=run, contacts=delivered, nav_ns=nav['ns'],
            reverse_nav_ns=reverse_nav['ns'], reverse_view_ns=reverse_view['ns'], reverse_down_ns=reverse_down,
            forward_final_ns=last)
        return

    frames = done['frames']
    gaps = [((b['sequence'] - a['sequence']) & 0xffffffff) - 1 for a, b in zip(frames, frames[1:])]
    if any(gap < 0 or gap > 75 for gap in gaps):
        raise RuntimeError(f'Invalid vblank sequence gap: {gaps}')
    verdict = classify_fade(frames, watchdog) if done['planned'] == 17 else None
    skipped = allow_cache_miss and verdict == 'pre-submit-cut'
    log('fade-pre-submit-cut' if skipped else 'trial', attempt=attempt, trial=trial, tab=tab,
        run=run, down_ns=down, up_ns=up, nav_ns=nav['ns'],
        begin_ns=prep['begin_ns'], prep_ns=prep['prep_ns'], cpu_ns=done['cpu_ns'],
        missed=sum(gaps), frames=frames, phases=done.get('phases', {}), watchdog=watchdog,
        skipped_slots=done['planned'] - len(frames), verdict=verdict)
    return None if skipped else run


def classify_fade(frames, watchdog):
    if not frames or frames[-1]['slot'] != 17:
        return 'incomplete'
    if watchdog:
        return 'pre-submit-cut' if len(frames) == 1 else 'mid-fade-cut'
    return 'completed' if frames[0]['slot'] == 1 and len(frames) > 1 else 'unexpected-cut'


def sample_fades(trace, touch_input, count=20, *, allow_cache_miss=False, max_attempts=None, timeout=120):
    """Run timed Home↔Files gestures in an already-guarded capture hold."""
    if max_attempts is None:
        max_attempts = count * (3 if allow_cache_miss else 1)
    if count < 1 or max_attempts < count or timeout <= 0:
        raise ValueError('Fade sampling needs positive limits and at least one attempt per trial')
    deadline = time.monotonic() + timeout
    executed = 0
    source = 'home'
    for attempt in range(1, max_attempts + 1):
        tab = 'files' if source == 'home' else 'home'
        try:
            trace.event('fade-ready', since=time.monotonic_ns(), timeout=sample_timeout(deadline, READY_S),
                        source=source, tab=tab)
            run = run_sample(trace, touch_input, tab, executed + 1, allow_cache_miss=allow_cache_miss,
                             deadline=deadline, attempt=attempt)
        except TimeoutError as error:
            raise TimeoutError(f'Fade arm stopped at {executed}/{count} trials on attempt {attempt}: {error}') from error
        source = tab
        if run is not None:
            executed += 1
            if executed == count:
                log('fade-samples', executed=executed, attempts=attempt, skipped=attempt - executed)
                return
    raise RuntimeError(f'Fade arm exhausted {max_attempts} attempts at {executed}/{count} executed trials')


def run_arm(label, source, engine, effect, stock, guard):
    dest = ROOT / source
    trace_path = ROOT / f'{label}.trace.log'
    env = dict(os.environ, KOBRA_MOONRAKER=FAKE, NO_PROXY='127.0.0.1', no_proxy='127.0.0.1',
               KOBRA_FBCON_STATE=str(RUNTIME / 'fbcon'), KOBRA_APP_LOG_PATH=str(ROOT / f'{label}.ui.log'),
               KOBRA_PERF='0', KOBRA_LVGL_STOCK='1', KOBRA_INSTANT_NAV='1', KOBRA_INSTANT_NAV_EFFECT=effect,
               KOBRA_TRANSITION=effect, KOBRA_DIM_AFTER='1800', TZ='EST5EDT,M3.2.0,M11.1.0',
               FX60_FIXTURE_GCODES=str(ROOT / 'gcodes'))
    for key in ('KOBRA_TAB', 'KOBRA_DEMO', 'KOBRA_RESTORE_NICE', 'KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF',
                'KOBRA_TRANSITION_ENGINE'):
        env.pop(key, None)
    RUNTIME.joinpath('app.pid').unlink(missing_ok=True)
    log('arm', label=label, source=source, engine=engine, effect=effect, nice=0, camera=guard.camera)
    with (ROOT / f'{label}.stdout.log').open('w') as output:
        app = subprocess.Popen(['nice', '-n', '0', sys.executable, '-B', str(TOOLS / 'joint-app.py'),
                                str(trace_path), effect, engine], cwd=dest, env=env, stdout=output, stderr=output)
        try:
            deadline = time.monotonic() + READY_S
            wait_ready(f'{label} PID', lambda: process_ready(app, trace_path), deadline)
            trace = Trace(trace_path, app, guard)
            try:
                ready = trace.event('ready', timeout=max(0, deadline - time.monotonic()))
                if ready['nice'] != 0 or not process_ready(app, trace_path):
                    raise RuntimeError('App lost its verified PID or priority')
                log('ready', label=label, pid=app.pid, first_home_flip_ns=ready['frame_ns'],
                    fb=ready['fb'], pages=ready['pages'])
                trace.event('warm', since=ready['ns'], timeout=READY_S)
                panel.check_openers(stock, app.pid)
                with open(DEVICE, 'wb', buffering=0) as evdev:
                    touch_input = Touch(evdev)
                    for trial in range(10):
                        run = run_sample(trace, touch_input, 'files' if trial % 2 == 0 else 'home', trial + 1)
                        trace.event('settled', run=run, timeout=READY_S)
                    if not FADE_ONLY:
                        run_sample(trace, touch_input, 'files', 11, interrupted=True)
            finally:
                trace.stream.close()
        finally:
            stop(app)
            subprocess.run([sys.executable, '-B', '-c', 'from kms_restore import restore_console; restore_console()'],
                           cwd=dest, env=env, check=True, timeout=6)
            RUNTIME.joinpath('app.pid').unlink(missing_ok=True)
    panel.stopped(stock)


def abort(*_):
    raise TimeoutError('Panel time limit or termination signal')


def main(owner):
    if LOCK.read_text().strip() != owner or not owner.startswith('fx60-rga '):
        raise RuntimeError('Panel lease missing')
    memory = available()
    if memory < 64 * 1024:
        raise RuntimeError(f'Preflight MemAvailable below 64 MiB: {memory} KiB')
    guard = Guard()
    stock = guard.stock
    panel.normal(stock)
    idle()
    before = kernel()
    (ROOT / 'kernel-before.log').write_text(before)
    if 'oops' in before.lower() or 'Internal error' in before:
        raise RuntimeError('Kernel had an oops before the session')
    RUNTIME.mkdir(exist_ok=True)
    fixture.CONFIG = ROOT / 'fake.json'
    fixture.CONFIG.write_text(json.dumps(dict(status=fixture.exercise.STATUS, metrics=True)))
    (ROOT / 'gcodes').mkdir(exist_ok=True)
    for sig in (signal.SIGALRM, signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, abort)
    remaining = (305 if FADE_ONLY else 405) - (int(time.time()) - int(owner.split()[-1]))
    if remaining <= 0:
        raise TimeoutError('No time left after staging')
    with ThreadingHTTPServer(('127.0.0.1', 7199), traced_fixture(fixture.Handler)) as proxy:
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        signal.alarm(remaining)
        try:
            wait_ready('Fake Moonraker HTTP 200', proxy_ready, time.monotonic() + READY_S)
            log('proxy-ready', endpoint=FAKE)
            (ROOT / 'restore-required').touch()
            subprocess.run(['sh', 'app.sh', 'stop'], cwd=DEPLOYED, timeout=16)
            panel.stopped(stock)
            plan = (('fade', 'BAAB'),) if FADE_ONLY else (('slide', 'ABBA'), ('fade', 'BAAB'))
            for effect, order in plan:
                for block, arm in enumerate(order, 1):
                    idle()
                    guard.check()
                    check_kernel(before)
                    source = 'base' if arm == 'A' else 'candidate'
                    if (ROOT / 'compare-pipelines').exists():
                        engine = 'pipelined' if arm == 'A' else 'primed'
                    else:
                        engine = 'serial' if arm == 'A' else 'neon'
                    label = f'{effect}-{arm}{block}'
                    proxy.fx_arm = label
                    run_arm(label, source, engine, effect, stock, guard)
            log('complete-session', minimum_available_kib=guard.minimum)
        finally:
            signal.alarm(0)
            for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, signal.SIG_IGN)
            try:
                pid = panel.normal(stock)
            except (OSError, RuntimeError):
                panel.stopped(stock)
                subprocess.run(['sh', 'app.sh', 'start'], cwd=DEPLOYED, check=True, timeout=17)
                for _ in range(30):
                    try:
                        pid = panel.normal(stock)
                    except (OSError, RuntimeError):
                        time.sleep(1)
                    else:
                        break
                else:
                    raise RuntimeError('Could not verify restoration of exactly one deployed app')
            print(f'deployed PID {pid}', flush=True)
            (ROOT / 'restored').touch()
            check_kernel(before)


if __name__ == '__main__':
    main(sys.argv[1])
