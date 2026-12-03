"""Measure stock resume with zero touch input until a navigation view is visible."""
import base64
import errno
import fcntl
import gzip
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import signal
import shutil
import subprocess
import time
import urllib.parse
import urllib.request


APP = Path('/useremain/home/rinkhals/apps/90-kobra-ui')
LOCK = Path('/tmp/panel.lock')
PROC = Path('/proc')
FB = Path('/sys/class/graphics/fb0')
SIZE = 800 * 480 * 4
TOUCH_GRAB = 0x40044590
API = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ''


def identity(pid):
    fields = read(PROC / str(pid) / 'stat').rpartition(') ')[2].split()
    if len(fields) < 20:
        return None
    return {'state': fields[0], 'cpu_ticks': int(fields[11]) + int(fields[12]), 'start': int(fields[19])}


def installed_pids():
    pids = []
    for proc in PROC.glob('[0-9]*/cmdline'):
        command = read(proc).split('\0')
        if (Path(command[0]).name.startswith('python') and
                any(Path(arg).name == 'main.py' for arg in command[1:])):
            try:
                pids.append((int(proc.parent.name), proc.parent.joinpath('cwd').resolve(strict=True)))
            except OSError:
                continue
    return pids


def touch_grabbed():
    with open('/dev/input/event0', 'rb', buffering=0) as source:
        try:
            fcntl.ioctl(source, TOUCH_GRAB, 1)
        except OSError as error:
            if error.errno == errno.EBUSY:
                return True
            raise
        fcntl.ioctl(source, TOUCH_GRAB, 0)
    return False


def available():
    return int(re.search(r'^MemAvailable:\s+(\d+)', read(PROC / 'meminfo'), re.M)[1])


def get(path):
    with API.open('http://127.0.0.1:7125' + path, timeout=3) as response:
        return json.load(response)['result']


def standby():
    objects = get('/printer/objects/list')['objects']
    heaters = {'extruder', 'heater_bed'} | {name for name in objects if re.fullmatch(
        r'extruder\d+|heater_generic .+|heater_chamber', name)}
    query = '&'.join(urllib.parse.quote(name) + '=target' for name in sorted(heaters))
    state = get('/printer/objects/query?print_stats=state&' + query)['status']
    if state['print_stats']['state'] != 'standby' or any(
            type(state[name]['target']) not in (float, int) or state[name]['target'] != 0 for name in heaters):
        raise RuntimeError('Preflight requires standby and zero heater targets')
    return {name: state[name]['target'] for name in sorted(heaters)}


def output(**data):
    print(json.dumps(data), flush=True)


def frame():
    hints = {name: read(FB / name) for name in ('stride', 'bits_per_pixel', 'virtual_size', 'pan')}
    if hints != {'stride': '3200', 'bits_per_pixel': '32', 'virtual_size': '800,480', 'pan': '0,0'}:
        raise RuntimeError('Unrecognized fb0 geometry: %r' % hints)
    with open('/dev/fb0', 'rb') as source, mmap.mmap(source.fileno(), SIZE, prot=mmap.PROT_READ) as view:
        return view[:]


def screen(label, data):
    output(screen=label, sha256=hashlib.sha256(data).hexdigest(),
           frame=base64.b64encode(gzip.compress(data, compresslevel=1)).decode('ascii'))


def until(predicate, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(.25)
    return False


def app_command(action):
    subprocess.run(['sh', 'app.sh', action], cwd=APP, stdin=subprocess.DEVNULL, stdout=2,
                   check=True, timeout=25)


def interrupted(signum, _frame):
    raise SystemExit(128 + signum)


def run():
    owner = read(LOCK / 'owner')
    if not re.fullmatch(r'stockload \d+', owner):
        raise RuntimeError('Stockload panel claim is missing')
    stop_attempted = False
    restored = False
    pid = None
    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    try:
        pids = installed_pids()
        if len(pids) != 1 or pids[0][1] != APP or not touch_grabbed():
            raise RuntimeError('Expected one deployed UI and its exclusive touchscreen grab')
        stock = [int(path.parent.name) for path in PROC.glob('[0-9]*/comm') if read(path) == 'K3SysUi']
        if len(stock) != 1:
            raise RuntimeError('Expected exactly one K3SysUi')
        pid = stock[0]
        before = identity(pid)
        if not before or before['state'] != 'T':
            raise RuntimeError('Expected the stock screen to be paused')
        heaters = standby()
        if available() <= 60 * 1024:
            raise RuntimeError('MemAvailable is below the panel budget')
        output(preflight='standby', targets=heaters, mem_kib=available(), stock_pid=pid)
        screen('deployed-before', frame())
        stop_attempted = True
        app_command('stop')
        if installed_pids() or touch_grabbed():
            raise RuntimeError('The deployed screen or touch grab remained after stop')
        stopped = frame()
        stopped_hash = hashlib.sha256(stopped).hexdigest()
        screen('after-app-stop', stopped)
        del stopped
        standby()
        current = identity(pid)
        if (not current or current['start'] != before['start'] or current['state'] != 'T'
                or available() <= 60 * 1024 or read(PROC / str(pid) / 'comm') != 'K3SysUi'):
            raise RuntimeError('K3SysUi identity, stopped state or memory changed before SIGCONT')
        os.kill(pid, signal.SIGCONT)
        start = time.monotonic()
        id0 = identity(pid)
        seen, last = None, None
        for second in range(31):
            time.sleep(max(0, start + second - time.monotonic()))
            if available() <= 60 * 1024:
                raise RuntimeError('MemAvailable fell below the panel budget')
            if second in (1, 3, 6, 12, 20, 30):
                candidate = frame()
                digest = hashlib.sha256(candidate).hexdigest()
                last = digest
                if digest != stopped_hash and seen is None:
                    seen = round(time.monotonic() - start, 2)
                    screen('first-stock-change', candidate)
                if second == 30:
                    screen('resumed-after-30s', candidate)
                del candidate
        id1 = identity(pid)
        if not id0 or not id1 or id1['start'] != before['start'] or id1['state'] == 'T':
            raise RuntimeError('Stock screen did not remain running under its original identity')
        rss = re.search(r'^VmRSS:\s+(\d+)', read(PROC / str(pid) / 'status'), re.M)
        output(stock_resumed=True, observed_repaint_s=seen, final_equals_stopped=last == stopped_hash,
               cpu_percent=100 * (id1['cpu_ticks'] - id0['cpu_ticks']) /
               (os.sysconf('SC_CLK_TCK') * (time.monotonic() - start)), rss_kib=int(rss[1]),
               mem_kib=available())
    finally:
        if stop_attempted:
            app_command('start')

            def check_restore():
                current = identity(pid)
                pids = installed_pids()
                return (len(pids) == 1 and pids[0][1] == APP and touch_grabbed() and current and
                        current['start'] == before['start'] and current['state'] == 'T')

            if not until(check_restore, 45):
                raise RuntimeError('Restore failed. Lock retained for lead; no reboot issued.')
            output(restored=True, deployed_pid=installed_pids()[0][0], stock_process=identity(pid),
                   mem_kib=available())
            screen('deployed-after', frame())
            restored = True
        if (not stop_attempted or restored) and read(LOCK / 'owner') == owner:
            shutil.rmtree(LOCK)


if __name__ == '__main__':
    run()
