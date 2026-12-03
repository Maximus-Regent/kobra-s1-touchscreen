"""Run the staged L8 correctness and paired scanout timing under an integ lock."""
import argparse
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from urllib.request import ProxyHandler, build_opener
from zlib import crc32

import exercise
import panel_l8_fixture as fixture
import panel_state as panel
import rp


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
RUNTIME = Path('/tmp/integ')
LOCK = Path('/tmp/panel.lock/owner')
BASE = 'http://127.0.0.1:7199'
OPENER = build_opener(ProxyHandler({}))
POINTS = {k: p for k, p in zip(('home', 'filament', 'files', 'controls', 'settings'),
                              ((52, 48), (52, 126), (52, 205), (52, 286), (52, 442)))}
PAGE = {(False, 0): (680, 86), (False, 1): (748, 86),
        (True, 0): (680, 93), (True, 1): (748, 93)}
APP_PID = RUNTIME / 'app.pid'
TICKS = os.sysconf('SC_CLK_TCK')


def metric(kind, **fields):
    with (ROOT / 'metrics.jsonl').open('a') as out:
        print(json.dumps(dict(kind=kind, t=time.monotonic(), **fields)), file=out)


def available():
    with open('/proc/meminfo') as stats:
        return int(next(line.split()[1] for line in stats if line.startswith('MemAvailable:')))


def health(stock, app=None, floor=60 * 1024):
    panel.stock_paused(stock)
    free = available()
    if free <= floor:
        raise RuntimeError(f'MemAvailable {free} KiB reached the {floor} KiB floor')
    rss = None
    if app is not None:
        with open(f'/proc/{app}/status') as status:
            rss = int(next(line.split()[1] for line in status if line.startswith('VmRSS:')))
    return dict(rss_kib=rss, mem_available_kib=free)


def ticks(pid):
    fields = panel.process(pid)
    return int(fields[11]) + int(fields[12])


def abort(*_):
    raise TimeoutError('Panel time limit or signal reached')


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def config(path, data):
    exercise.atomic(str(path), json.dumps(data))


def assert_clean(run):
    for path in (run / 'app.out', run / 'app.log'):
        if path.is_file() and any(token in path.read_bytes() for token in (
                b'Traceback', b'Exception ignored from cffi callback', b'EVIOCGRAB')):
            raise RuntimeError(f'App error in {path}')


@contextmanager
def launch(source, name, priority, stock, owner, correctness=False):
    run = ROOT / 'bench-results' / name
    run.mkdir(parents=True)
    os.chdir(run)
    fixture.CONFIG = run / 'fake.json'
    config(fixture.CONFIG, dict(status=exercise.STATUS, metrics=not correctness))
    APP_PID.unlink(missing_ok=True)
    env = dict(os.environ, KOBRA_MOONRAKER=BASE, NO_PROXY='127.0.0.1', no_proxy='127.0.0.1',
               KOBRA_APP_PID_PATH=str(APP_PID), KOBRA_LOG_PATH=str(run / 'app.log'),
               KOBRA_BENCH_RUN=str(run), KOBRA_BENCH_OWNER=owner,
               KOBRA_FBCON_STATE=str(RUNTIME / 'fbcon'), KOBRA_PERF='0', KOBRA_LVGL_STOCK='1',
               KOBRA_INSTANT_NAV_EFFECT='cut', KOBRA_DIM_AFTER='1800', TZ='EST5EDT,M3.2.0,M11.1.0',
               KOBRA_INTEG_FIXTURE_GCODES=str(ROOT / 'gcodes'))
    for key in ('KOBRA_TAB', 'KOBRA_DEMO', 'KOBRA_RESTORE_NICE', 'KOBRA_HOTPATH_TUNING',
                'KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_INSTANT_NAV', 'KOBRA_PROFILE_STARTUP'):
        env.pop(key, None)
    command = str(TOOLS / 'probe.py') if correctness else 'main.py'
    with (run / 'app.out').open('w') as output:
        proc = subprocess.Popen(['nice', '-n', str(priority), sys.executable, '-B', command],
                                cwd=ROOT / source, env=env, stdout=output, stderr=output)
        try:
            end = time.monotonic() + 19
            while True:
                if proc.poll() is not None or time.monotonic() >= end:
                    raise RuntimeError(f'{name} did not become ready, status {proc.poll()}')
                health(stock)
                if (run / 'app.ready').exists():
                    break
                time.sleep(.10)
            if APP_PID.read_text().strip() != str(proc.pid) or int(panel.process(proc.pid)[16]) != priority:
                raise RuntimeError(f'{name} PID or nice verification failed')
            panel.check_openers(stock, proc.pid)
            fb, allocator, _ = rp.fbid()
            if not fb or not allocator or '[fbcon]' in allocator:
                raise RuntimeError(f'{name} is not scanning a candidate KMS page: {fb} {allocator}')
            metric('started', run=name, source=source, nice=priority, fb=fb, allocator=allocator,
                   **health(stock, proc.pid))
            yield proc.pid, run
        finally:
            stop(proc)
            with (run / 'kms-restore.log').open('w') as out:
                subprocess.run([sys.executable, '-B', str(ROOT / source / 'kms_restore.py')],
                               env=env, stdout=out, stderr=out, timeout=6, check=True)
            APP_PID.unlink(missing_ok=True)
            assert_clean(run)
            panel.stopped(stock)


def arm_plan(base, candidate, third, third_source):
    arms = [('A', 'ready', base), ('B', 'l8', candidate)]
    if third is not None:
        arms.append(('C', third_source, third))
    return [(f'{arm}{block}', source, nice, block == 1)
            for block, order in ((1, arms), (2, reversed(arms))) for arm, source, nice in order]


def spans(x, y, w, h, stride):
    return [slice(((479 - row) * 800 + (800 - x - w)) * 4,
                  ((479 - row) * 800 + (800 - x)) * 4) for row in range(y, y + h, stride)]


def signature(raw, strips):
    signature = 0
    for strip in strips:
        signature = crc32(raw[strip], signature)
    return signature


CONTENT = spans(120, 130, 665, 320, 11)


class Scanout:
    def __init__(self):
        self.drm = rp.Drm()
        self.event = open('/dev/input/event0', 'wb', buffering=0)
        self.track = 0

    def close(self):
        self.event.close()
        for mapping in self.drm.maps.values():
            mapping.close()
        os.close(self.drm.fd)

    def sample(self, press=()):
        fb = self.drm.current()
        raw = self.drm._map(fb)  # Fail on an inaccessible KMS page rather than read fb0.
        return time.monotonic(), fb, signature(raw, CONTENT), signature(raw, press), raw

    def tap(self, point, expected=None, initial=None, timeout=1.6, press=False):
        self.track += 1
        zone = spans(20, max(1, point[1] - 25), 64, 50, 3) if press else ()
        _, _, start_content, start_press, _ = self.sample(zone)
        if initial is not None and start_content != initial:
            raise RuntimeError(f'Wrong screen before tap at {point}')
        down = time.monotonic()
        rp.touch(self.event, *point, True, self.track)
        first, released, result, previous, gap = None, None, None, down, 0.0
        try:
            while time.monotonic() < down + timeout:
                if released is None and time.monotonic() >= down + .055:
                    released = time.monotonic()
                    rp.touch(self.event, *point, False, 0)
                now, fb, content, feedback, _ = self.sample(zone)
                gap = max(gap, now - previous)
                previous = now
                if press and first is None and released is None and feedback != start_press:
                    first = now
                if released is not None and (content == expected if expected is not None else content != start_content):
                    result = dict(first_ms=(first - down) * 1000 if first is not None else None,
                                  destination_ms=(now - released) * 1000, down_ms=(now - down) * 1000,
                                  fb=fb, max_sample_gap_ms=gap * 1000)
                    break
                time.sleep(.002)
        finally:
            if released is None:
                rp.touch(self.event, *point, False, 0)
        return result

    def settle(self, thumbs=None):
        end = time.monotonic() + 6
        stable = None
        while time.monotonic() < end:
            now, _, content, _, raw = self.sample()
            valid = thumbs is None or all(max(raw[position:position + 3]) > 90 for position in thumbs)
            if valid and stable is not None and stable[0] == content:
                if now - stable[1] >= .18:
                    return content
            else:
                stable = (content, now) if valid else None
            time.sleep(.025)
        raise RuntimeError('Scanout failed to settle, or six warmed thumbnails were not visible')


def thumbs(candidate):
    xs = (220, 447, 671) if candidate else (220, 447, 671)
    ys = (174, 344) if candidate else (161, 331)
    return [((479 - y) * 800 + 799 - x) * 4 for y in ys for x in xs]


def measure(stock, pid, name, source, idle):
    panel.check_grab(True)
    reader = Scanout()
    try:
        candidate = source != 'ready'
        views = {'home': reader.settle()}
        warm_thumbs = thumbs(candidate)
        pages = {}
        for view in ('filament', 'files', 'controls', 'settings'):
            reader.tap(POINTS[view])
            views[view] = reader.settle(warm_thumbs if view == 'files' else None)
            if view == 'files':
                pages[0] = views[view]
                reader.tap(PAGE[candidate, 1])
                pages[1] = reader.settle(warm_thumbs)
                reader.tap(PAGE[candidate, 0], pages[0])
        if len(set(views.values())) != len(views) or len(set(pages.values())) != 2:
            raise RuntimeError('Reference screens are not distinct')
        reader.tap(POINTS['home'], views['home'])
        reader.settle()
        if idle:
            start = time.monotonic()
            cpu = ticks(pid)
            for second in range(1, 61):
                time.sleep(max(0, start + second - time.monotonic()))
                metric('idle_health', run=name, **health(stock, pid))
            duration = time.monotonic() - start
            metric('idle', run=name, seconds=duration, cpu_pct=100 * (ticks(pid) - cpu) / TICKS / duration)
        order = ('filament', 'controls', 'settings', 'home') * 3
        before = 'home'
        for index, target in enumerate(order):
            result = reader.tap(POINTS[target], views[target], views[before], press=True)
            metric('tab', run=name, index=index, target=target, result=result, **health(stock, pid))
            if result is None:
                raise RuntimeError(f'{name}: destination {target} was not scanned out')
            before = target
            time.sleep(.10)
        if reader.tap(POINTS['files'], pages[0]) is None:
            raise RuntimeError(f'{name}: warm Files did not open')
        for index in range(12):
            page = 1 - index % 2
            result = reader.tap(PAGE[candidate, page], pages[page], pages[1 - page])
            metric('files', run=name, index=index, page=page, result=result, **health(stock, pid))
            if result is None:
                raise RuntimeError(f'{name}: page {page} with six thumbnails was not scanned out')
            time.sleep(.12)
    finally:
        reader.close()


def restore(stock):
    with (ROOT / 'restore.log').open('a') as log:
        subprocess.run(['sh', 'app.sh', 'start'], cwd=panel.DEPLOYED, stdin=subprocess.DEVNULL,
                       stdout=log, stderr=log, timeout=20, check=False)
    end = time.monotonic() + 32
    while time.monotonic() < end:
        panel.stock_paused(stock)
        try:
            pid = panel.normal(stock)
        except (OSError, RuntimeError):
            time.sleep(1)
        else:
            print(f'Deployed app restored (PID {pid})', flush=True)
            return
    raise RuntimeError('Deployed app did not return; retaining lock for recovery')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('owner')
    parser.add_argument('stock', type=int)
    parser.add_argument('--base-nice', type=int, choices=range(20), default=10)
    parser.add_argument('--ui-nice', type=int, choices=range(20), default=10)
    parser.add_argument('--third-nice', type=int, choices=range(20))
    parser.add_argument('--third-source', choices=('l8', 'l8-kms'), default='l8')
    args = parser.parse_args()
    owner, stock = args.owner, args.stock
    if ROOT.parent != Path('/useremain/tmp/integ') or LOCK.read_text().strip() != owner:
        raise RuntimeError('The exact integ lock and flash staging path are required')
    RUNTIME.mkdir(exist_ok=True)
    health(stock, floor=70 * 1024)
    panel.normal(stock)
    with OPENER.open('http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state', timeout=2) as response:
        status = json.load(response)['result']['status']
    if status['print_stats']['state'] not in {'standby', 'complete', 'cancelled'} or status['webhooks']['state'] != 'ready':
        raise RuntimeError('Real printer must be idle before swapping the UI')
    kernel = subprocess.check_output(['dmesg'], text=True)
    if any(bad in kernel for bad in ('Oops', 'Internal error')):
        raise RuntimeError('Kernel oops before test, leave the panel untouched')
    with ThreadingHTTPServer(('127.0.0.1', 7199), fixture.Handler) as proxy:
        thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        thread.start()
        for sig in (signal.SIGALRM, signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, abort)
        signal.alarm(max(1, 405 - (int(time.time()) - int(owner.split()[-1]))))
        try:
            subprocess.run(['sh', 'app.sh', 'stop'], cwd=panel.DEPLOYED, timeout=16, check=True)
            panel.stopped(stock)
            with launch(args.third_source, 'correctness', args.ui_nice, stock, owner, correctness=True) as (pid, run):
                trial = subprocess.Popen([sys.executable, '-B', str(TOOLS / 'exercise.py')], cwd=run)
                try:
                    deadline = time.monotonic() + 106
                    while trial.poll() is None and time.monotonic() < deadline:
                        metric('correctness_health', **health(stock, pid))
                        time.sleep(.5)
                    if trial.poll() != 0:
                        raise RuntimeError('65-assertion correctness suite failed or exceeded its time budget')
                finally:
                    stop(trial)
                count = len((run / 'verified.jsonl').read_text().splitlines())
                if count != 65:
                    raise RuntimeError(f'Expected 65 correctness assertions, got {count}')
                print('Verified 65 correctness assertions', flush=True)
            for name, source, priority, idle in arm_plan(args.base_nice, args.ui_nice, args.third_nice, args.third_source):
                with launch(source, name, priority, stock, owner) as (pid, _):
                    measure(stock, pid, name, source, idle)
            final_kernel = subprocess.check_output(['dmesg'], text=True)
            if any(bad in final_kernel for bad in ('Oops', 'Internal error')):
                raise RuntimeError('Kernel oops detected during hold')
        finally:
            signal.alarm(0)
            for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, signal.SIG_IGN)
            proxy.shutdown()
            restore(stock)
            (ROOT / 'restored').touch()


if __name__ == '__main__':
    main()
