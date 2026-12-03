"""One guarded, paired panel session. Run from /useremain/tmp/idle."""
from collections import Counter
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import time

from panel_state import check_openers, normal, process, stock_paused, stopped
from rp import Drm, fbid, touch

ROOT = Path('/useremain/tmp/idle')
RUN = Path('/tmp/idle')
LOCK = Path('/tmp/panel.lock')
DEPLOYED = Path('/useremain/home/rinkhals/apps/90-kobra-ui')
BRIGHTNESS = Path('/sys/class/backlight/backlight/brightness')
POS = (749, 437)
OFF = ((479 - 424) * 800 + (799 - 727)) * 4  # sample the fill away from the label
HZ = os.sysconf('SC_CLK_TCK')


def report(event, **fields):
    record = json.dumps(dict(event=event, **fields))
    with (ROOT / 'panel.jsonl').open('a') as out:
        out.write(record + '\n')
    try:
        print(record, flush=True)
    except BrokenPipeError:
        pass


def mem_available():
    return next(int(row.split()[1]) for row in Path('/proc/meminfo').read_text().splitlines()
                if row.startswith('MemAvailable:'))


def find_stock():
    for path in Path('/proc').glob('[0-9]*/comm'):
        try:
            if path.read_text().strip() == 'K3SysUi':
                return int(path.parent.name)
        except FileNotFoundError:
            continue
    raise RuntimeError('K3SysUi missing')


class Session:
    def __init__(self):
        self.app = self.fake = None
        self.stock = None
        self.started = self.owned = False
        self.cutoff = None

    def guard(self):
        stock_paused(self.stock)
        if mem_available() <= 60 * 1024:
            raise RuntimeError('MemAvailable crossed 60 MiB')
        if self.cutoff and time.monotonic() >= self.cutoff:
            raise TimeoutError('415 s hold work deadline')
        if self.app is not None and self.app.poll() is not None:
            raise RuntimeError('Test app exited')

    def delay(self, seconds):
        until = time.monotonic() + seconds
        while (left := until - time.monotonic()) > 0:
            self.guard()
            time.sleep(min(left, 2))

    def lock(self):
        name, acquired = (LOCK / 'owner').read_text().split()
        if name != 'idle':
            raise RuntimeError('Idle lock missing')
        self.owned = True
        self.cutoff = time.monotonic() + 415 - max(0, time.time() - int(acquired))
        self.stock = find_stock()
        stock_paused(self.stock)
        normal(self.stock)
        self.guard()
        camera = [row.split()[0] for row in sp.check_output(['ps'], text=True).splitlines()
                  if 'mjpg_streamer' in row]
        if not camera:
            raise RuntimeError('camera process missing')
        report('locked', stock=self.stock, camera=camera, mem_kib=mem_available())

    def setup(self):
        self.started = True
        sp.run(['sh', 'app.sh', 'stop'], cwd=DEPLOYED, check=True, timeout=25)
        stopped(self.stock)
        env = dict(os.environ, KOBRA_FAKE_CONFIG=str(RUN / 'fake.json'),
                   KOBRA_FAKE_POST_LOG=str(RUN / 'posts.log'))
        with (ROOT / 'fake.out').open('wb') as out:
            self.fake = sp.Popen([sys.executable, str(ROOT / 'fakemoon.py')],
                                 stdout=out, stderr=sp.STDOUT, env=env)
        self.wait_ready('fake Moonraker HTTP 200', self.proxy_ready)

    def proxy_ready(self):
        if self.fake.poll() is not None:
            raise RuntimeError('isolated fake Moonraker exited before readiness')
        proxy = HTTPConnection('127.0.0.1', 7199, timeout=.2)
        try:
            proxy.request('GET', '/moonclient-stats')
            return proxy.getresponse().status == 200
        except (OSError, HTTPException):
            return False
        finally:
            proxy.close()

    def wait_ready(self, description, predicate, timeout=20):
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            next_poll = time.monotonic() + .25
            self.guard()
            if predicate():
                return
            time.sleep(max(0, min(until, next_poll) - time.monotonic()))
        raise RuntimeError(f'timed out waiting for {description}')

    def start_app(self, arm, dim_after):
        for name in ('app.pid', 'view', 'frame', 'warm', 'clicks'):
            (RUN / name).unlink(missing_ok=True)
        env = dict(os.environ, KOBRA_MOONRAKER='http://127.0.0.1:7199',
                   KOBRA_DIM_AFTER=str(dim_after), KOBRA_TAB='home',
                   TZ='EST5EDT,M3.2.0,M11.1.0', PYTHONDONTWRITEBYTECODE='1')
        log = ROOT / f'{arm}-{dim_after}.out'
        with log.open('wb') as out:
            self.app = sp.Popen(['nice', '-n', '10', sys.executable, 'panel_app.py'],
                                cwd=ROOT / arm, env=env, stdout=out, stderr=sp.STDOUT)
        def painted_home():
            return (matches(RUN / 'app.pid', str(self.app.pid))
                    and matches(RUN / 'view', 'home')
                    and matches(RUN / 'frame', 'home'))

        self.wait_ready('test PID and painted Home', painted_home)
        check_openers(self.stock, self.app.pid)
        self.await_test_pixel()
        if dim_after > 20:
            self.wait_ready('retained Home warm-up', lambda: (RUN / 'warm').exists())
        else:
            self.wait_ready('dimmed backlight', lambda: brightness() < 255)
        report('ready', arm=arm, fb=fbid(), mem_kib=mem_available())

    def await_test_pixel(self):
        drm = Drm()
        try:
            def scanned():
                return drm.map(drm.current())[OFF:OFF + 3] == b'\x24\x1f\x1c'

            self.wait_ready('scanout of the test control', scanned)
        finally:
            os.close(drm.fd)

    def await_view(self, view, timeout=4):
        self.wait_ready(f'painted {view}',
                        lambda: matches(RUN / 'view', view) and matches(RUN / 'frame', view),
                        timeout)

    def stop_app(self):
        if self.app is not None:
            stop(self.app)
            self.app = None

    def cleanup(self):
        try:
            self.stop_app()
            if self.fake is not None:
                stop(self.fake)
        finally:
            if self.started:
                sp.run(['sh', 'app.sh', 'start'], cwd=DEPLOYED, check=True, timeout=28)
                until = time.monotonic() + 26
                while True:
                    try:
                        pid = normal(self.stock)
                        break
                    except (OSError, RuntimeError, ValueError):
                        if time.monotonic() >= until:
                            raise
                        time.sleep(1)
                report('restored', pid=pid)
            if self.owned:
                (LOCK / 'owner').unlink(missing_ok=True)
                LOCK.rmdir()
                report('released')

    def sample(self, arm, view, seconds):
        first = counters(self.app.pid)
        self.delay(seconds)
        last = counters(self.app.pid)
        elapsed = last[0] - first[0]
        wakes = last[2] - first[2]
        report('idle', arm=arm, view=view, seconds=elapsed, backlight=brightness(),
               cpu_pct=(last[1] - first[1]) / HZ / elapsed * 100,
               voluntary_switches_per_s=sum(wakes.values()) / elapsed,
               main_switches_per_s=wakes[self.app.pid] / elapsed)

    def latency(self, arm, reps, dim=False, phase=None):
        check_openers(self.stock, self.app.pid)
        drm = Drm()
        with open('/dev/input/event0', 'wb', buffering=0) as inp:
            for i in range(reps):
                self.guard()
                fb = drm.current()
                old = drm.map(fb)[OFF:OFF + 4] if not dim else None
                if dim and brightness() == 255:
                    raise RuntimeError('expected dim before wake tap')
                pressed = time.monotonic()
                touch(inp, *POS, True, 1000 + i)
                seen = None
                try:
                    while time.monotonic() - pressed < .24:
                        visible = brightness() == 255 if dim else drm.map(drm.current())[OFF:OFF + 4] != old
                        if visible:
                            seen = (time.monotonic() - pressed) * 1000
                            break
                        time.sleep(.001)
                    time.sleep(max(0, .12 - (time.monotonic() - pressed)))
                finally:
                    touch(inp, *POS, False, 0)
                report('wake' if dim else 'press', arm=arm, phase=phase, rep=i, ms=seen)
                time.sleep(.43 + (i % 6) * .021)
        if dim and (RUN / 'clicks').exists():
            raise RuntimeError('dim wake touch activated the test control')
        os.close(drm.fd)

    def run(self):
        try:
            self.lock()
            self.setup()
            tabs = [('filament', 126), ('files', 206), ('controls', 286), ('settings', 436)]
            for phase, arm in enumerate(('base', 'app', 'app', 'base')):
                self.start_app(arm, 600)
                self.sample(arm, 'home', 60)
                self.latency(arm, 12, phase=phase)
                if phase >= 2:
                    for index, (tab, y) in enumerate(tabs):
                        with open('/dev/input/event0', 'wb', buffering=0) as inp:
                            touch(inp, 50, y, True, 80 + index)
                            try:
                                time.sleep(.15)
                            finally:
                                touch(inp, 50, y, False, 0)
                        self.await_view(tab)
                        self.sample(arm, tab, 9)
                self.stop_app()
            for arm in ('app', 'base'):
                self.start_app(arm, 2)
                self.sample(arm, 'dim', 8)
                self.latency(arm, 1, dim=True)
                self.stop_app()
        finally:
            self.cleanup()


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(3)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait(2)


def counters(pid):
    stat = process(pid)
    switches = Counter()
    for task in Path(f'/proc/{pid}/task').iterdir():
        try:
            switches[int(task.name)] = next(int(row.split()[1]) for row in (task / 'status').read_text().splitlines()
                                             if row.startswith('voluntary_ctxt_switches:'))
        except FileNotFoundError:
            continue
    return time.monotonic(), int(stat[11]) + int(stat[12]), switches


def brightness():
    return int(BRIGHTNESS.read_text())


def matches(path, text):
    try:
        return path.read_text() == text
    except FileNotFoundError:
        return False


def interrupted(sig, _frame):
    raise RuntimeError(f'panel session interrupted by signal {sig}')


if __name__ == '__main__':
    for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(signum, interrupted)
    Session().run()
