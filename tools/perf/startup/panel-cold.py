#!/usr/bin/env python3
"""Interleave cold UI process starts under the startup FIFO hold (printer side)."""
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import threading
import time
from urllib.request import urlopen

from fbprobe import Framebuffer, Touch
from panel_state import DEPLOYED, check_grab, check_openers, normal, stock_paused, stopped


ROOT = Path('/useremain/tmp/startup/cold')
RUNTIME = Path('/tmp/startup')
LOCK = Path('/tmp/panel.lock')
DRM_STATE = Path('/sys/kernel/debug/dri/0/state')
DEADLINE = 400
GK_LOG = Path('/tmp/rinkhals/gklib.log')
TIMING_WARNINGS = re.compile(r'timer too close|missed scheduling|timer.*(?:late|overrun)', re.I)
PROXY_PORT = 7199
DEPLOYED_READY_PID = Path('/tmp/kobra-ui-app.pid')


def available_kib():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return int(line.split()[1])
    raise RuntimeError('MemAvailable is unavailable')


def find_stock():
    for entry in Path('/proc').iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            if (entry / 'comm').read_text().strip() == 'K3SysUi':
                stock_paused(int(entry.name))
                return int(entry.name)
        except FileNotFoundError:
            continue
    raise RuntimeError('K3SysUi missing')


class KlipperProbe:
    """Read actual gklib process counters and run a same-priority wakeup proxy."""

    def __init__(self):
        self.process = next(p for p in Path('/proc').iterdir()
                            if p.name.isdecimal() and self.name(p) == 'gklib')
        if os.getpriority(os.PRIO_PROCESS, int(self.process.name)) != -5:
            raise RuntimeError('unexpected gklib priority')
        self.samples = []
        self.error = None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    @staticmethod
    def name(process):
        try:
            return (process / 'comm').read_text().strip()
        except FileNotFoundError:
            return None

    def loop(self):
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), -5)
        except OSError as exc:
            self.error = str(exc)
            return
        interval = .02
        deadline = time.monotonic() + interval
        while not self.stop.wait(max(0, deadline - time.monotonic())):
            now = time.monotonic()
            self.samples.append((now, (now - deadline) * 1000))
            deadline += max(1, int((now - deadline) / interval) + 1) * interval

    def counters(self):
        values = [0, 0]
        for task in (self.process / 'task').iterdir():
            try:
                for line in (task / 'status').read_text().splitlines():
                    if line.startswith('voluntary_ctxt_switches:'):
                        values[0] += int(line.split()[1])
                    elif line.startswith('nonvoluntary_ctxt_switches:'):
                        values[1] += int(line.split()[1])
            except FileNotFoundError:
                continue
        return values

    def launch_result(self, begin, end, counters, log_offset):
        lags = sorted(max(0, lag) for stamp, lag in self.samples if begin <= stamp <= end)
        after = self.counters()
        with GK_LOG.open() as gklib:
            gklib.seek(log_offset)
            warning_count = sum(bool(TIMING_WARNINGS.search(line)) for line in gklib)
        out = dict(gklib_voluntary_switches=after[0] - counters[0],
                   gklib_involuntary_switches=after[1] - counters[1], gklib_timer_warnings=warning_count)
        if lags:
            out.update(timer_probe_p95_ms=round(lags[math.ceil(.95 * len(lags)) - 1], 3),
                       timer_probe_max_ms=round(lags[-1], 3))
        elif self.error:
            out['timer_probe_error'] = self.error
        return out


def terminate(child):
    if child and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=2)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=2)


def wait_proxy(child):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise RuntimeError('fake Moonraker exited before becoming ready')
        due = time.monotonic() + .25
        try:
            with urlopen(f'http://127.0.0.1:{PROXY_PORT}/_startup_ready', timeout=.2) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(max(0, due - time.monotonic()))
    raise RuntimeError('fake Moonraker did not return HTTP 200 within 20 seconds')

def assert_scanout():
    if 'allocated by = [fbcon]' not in DRM_STATE.read_text():
        raise RuntimeError('fbdev backing buffer is no longer scanned out')


def pixel(fb, x, y):
    offset = (479 - y) * fb.stride + (799 - x) * 4
    return int.from_bytes(fb.memory[offset:offset + 3], 'little')


def home_visible(fb):
    # Home rail selection, status dot, and the button on the opposite half.
    return (pixel(fb, 18, 40), pixel(fb, 129, 30), pixel(fb, 751, 360)) == (0x363B43, 0x4FD88A, 0x1C1F24)


def test_first_tap(fb, stock, child):
    check_openers(stock, child.pid)

    def verify():
        stock_paused(stock)
        check_grab(True)
        if child.poll() is not None:
            raise RuntimeError('UI exited before the first tap')

    with Touch(verify) as touch:
        touch.frame((52, 122), down=True)
        time.sleep(.11)
        touch.frame((52, 122), down=False)
    end = time.monotonic() + 3
    while time.monotonic() < end:
        if pixel(fb, 18, 120) == 0x363B43 and pixel(fb, 18, 40) == 0x0A0B0D:
            return True
        time.sleep(.012)
    return False


def measure(fb, stock, arm, trial, probe, profile=False):
    assert_scanout()
    # Prime both arms with identical content before starting the stopwatch.
    subprocess.run(['dd', 'if=' + str(ROOT / 'candidate/startup.raw'), 'of=/dev/fb0',
                    'bs=1536000', 'count=1'], stderr=subprocess.DEVNULL, check=True)
    if home_visible(fb):
        raise RuntimeError('could not clear previous sample')
    pidfile = RUNTIME / 'app.pid'
    pidfile.unlink(missing_ok=True)
    outfile = ROOT / ('%s-%02d%s.out' % (arm, trial, '-profile' if profile else ''))
    boosted = probe is not None and arm == 'candidate'
    argv = ['nice', '-n', '3' if boosted else '10', 'python']
    env = dict(os.environ, KOBRA_MOONRAKER='http://127.0.0.1:7199', KOBRA_LVGL_STOCK='1',
               TZ='EST5EDT,M3.2.0,M11.1.0', KOBRA_SPLASH_SHOWN='1' if arm == 'candidate' else '0',
               KOBRA_PROFILE_STARTUP='1' if profile else '0', KOBRA_BOOT_PRIORITY='1' if boosted else '0')
    if profile:
        argv += ['-X', 'importtime']

    with outfile.open('w') as output:
        if probe is not None:
            gklib = probe.counters()
            log_offset = GK_LOG.stat().st_size
        launch = time.monotonic()
        child = subprocess.Popen(argv + ['main.py'], cwd=ROOT / arm, env=env,
                                 stdout=output, stderr=output)
        try:
            low = available_kib()
            check_at = launch
            while time.monotonic() - launch < 14:
                now = time.monotonic()
                if now >= check_at:
                    low = min(available_kib(), low)
                    if low < 61440:
                        raise RuntimeError('MemAvailable fell below 60 MiB')
                    check_at = now + .1
                if home_visible(fb):
                    stamp = time.monotonic()
                    assert_scanout()
                    if int(pidfile.read_text()) != child.pid:
                        raise RuntimeError('Home scanout does not match the staged app PID')
                    stat = Path('/proc', str(child.pid), 'stat').read_text().rsplit(') ', 1)[1].split()
                    seconds = int(stat[19]) / os.sysconf('SC_CLK_TCK')
                    row = dict(arm=arm, trial=trial, profile=profile, home_ms=round((stamp-seconds)*1000, 1),
                               lowest_kib=low)
                    if probe is not None:
                        row.update(probe.launch_result(launch, stamp, gklib, log_offset))
                        row['ui_nice_at_home'] = os.getpriority(os.PRIO_PROCESS, child.pid)
                    if profile:
                        row['first_tap_navigated'] = test_first_tap(fb, stock, child)
                    print(json.dumps(row), flush=True)
                    return row
                if child.poll() is not None:
                    raise RuntimeError('%s exited before Home: %s' % (arm, child.returncode))
                time.sleep(.012)
            print(json.dumps(dict(arm=arm, trial=trial, profile=profile, timeout=True)), flush=True)
            return None
        finally:
            terminate(child)
            log = RUNTIME / 'app.log'
            if log.exists():
                (ROOT / (outfile.stem + '.log')).write_bytes(log.read_bytes())
                log.unlink()


def run():
    owner = (LOCK / 'owner').read_text()
    track, stamp = owner.split()
    if track != 'startup' or Path.cwd() != ROOT:
        raise RuntimeError('expected the startup FIFO hold and staging directory')
    begin = time.monotonic() - max(0, time.time() - int(stamp))
    must_restore = False
    proxy = None
    probe = None
    try:
        if available_kib() < 71680:
            raise RuntimeError('less than 70 MiB available at preflight')
        stock = find_stock()
        normal(stock)
        sockets = (line.split() for line in Path('/proc/net/tcp').read_text().splitlines()[1:])
        if any(row[1].endswith(f':{PROXY_PORT:04X}') and row[3] == '0A' for row in sockets):
            raise RuntimeError('port 7199 already active')
        with (ROOT / 'proxy.log').open('w') as log:
            proxy = subprocess.Popen(['nice', '-n', '15', 'python', 'fakemoon.py'], stdout=log, stderr=log)
        wait_proxy(proxy)
        must_restore = True
        subprocess.run(['sh', 'app.sh', 'stop'], cwd=DEPLOYED, timeout=10, check=True)
        stopped(stock)
        if (ROOT / 'measure-priority').is_file():
            probe = KlipperProbe()
        with Framebuffer() as fb:
            print('# one profiled startup per arm; 24 regular samples per arm', flush=True)
            for trial in range(25):
                for arm in (('base', 'candidate') if trial % 2 == 0 else ('candidate', 'base')):
                    stock_paused(stock)
                    if time.monotonic() - begin >= DEADLINE - 14:
                        raise RuntimeError('cold-start sampling reached the deadline')
                    measure(fb, stock, arm, trial, probe, profile=trial == 0)
    finally:
        if probe is not None:
            probe.stop.set()
            probe.thread.join(timeout=1)
        terminate(proxy)
        if must_restore:
            stock_paused(stock)
            stopped(stock)
            subprocess.run(['sh', 'app.sh', 'start'], cwd=DEPLOYED, timeout=10, check=True)
            deadline = min(begin + 475, time.monotonic() + 20)
            while True:
                try:
                    if DEPLOYED_READY_PID.is_file():
                        print('Restored deployed app PID %d' % normal(stock), flush=True)
                        break
                except (OSError, RuntimeError):
                    pass
                if time.monotonic() > deadline:
                    raise RuntimeError('deployed app restoration failed. FIFO lock retained for lead')
                time.sleep(.25)
        if (LOCK / 'owner').read_text() == owner:
            (LOCK / 'owner').unlink()
            LOCK.rmdir()


if __name__ == '__main__':
    def interrupted(_signum, _frame):
        raise KeyboardInterrupt

    for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, interrupted)
    run()
