"""One guarded printer-side paired CPU measurement. All app I/O uses the fake."""

import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import panel_state


HERE = Path.cwd()
RUNTIME = Path('/tmp/moonclient')
LOCK = Path('/tmp/panel.lock')
BASE = 'http://127.0.0.1:7199'
REAL = 'http://127.0.0.1:7125'
TICKS = os.sysconf('SC_CLK_TCK')
FLOOR = 60 * 1024
READY_TIMEOUT = 20
READY_PERIOD = .25
SAMPLE_PERIOD = 1
SETTLE_SECONDS = 4
CACHE_SETTLE_SECONDS = 2
PRINT_FILE = 'Benchmark.gcode'
PRINT = {'print_stats': {'state': 'printing', 'filename': PRINT_FILE, 'print_duration': 813,
                         'info': {'current_layer': 45, 'total_layer': 151}, 'message': ''},
         'virtual_sdcard': {'progress': .32}, 'display_status': {'progress': .32},
         'extruder': {'temperature': 219.3, 'target': 220}, 'heater_bed': {'temperature': 59.7, 'target': 60},
         'gcode_move': {'speed_factor': 1.0}}
PRINT_META = {PRINT_FILE: {'estimated_time': 2540, 'layer_count': 151, 'filament_type': 'PLA',
                           'filament_weight_total': 27, 'filament_colors': ['5479e6']}}


def emit(**data):
    print(json.dumps(data, separators=(',', ':')), flush=True)


def stop(child):
    if child is not None and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=3)


def obtain(url, timeout=3):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.load(response)


def memory():
    with open('/proc/meminfo') as stream:
        return next(int(line.split()[1]) for line in stream if line.startswith('MemAvailable:'))


def services():
    process = {}
    for pid, args, _, _ in panel_state.processes():
        names = [Path(os.fsdecode(arg)).name for arg in args[:2]]
        for tag, name in [('moon', 'moonraker.py'), ('gklib', 'gklib'), ('gkapi', 'gkapi'),
                          ('camera', 'mjpg_streamer'), ('camera_monitor', 'mjpg_monitor.sh')]:
            if name in names:
                if tag in process:
                    raise RuntimeError('Multiple service matches for ' + tag)
                process[tag] = pid
    for tag in ('moon', 'gklib', 'gkapi', 'camera'):
        if tag not in process:
            raise RuntimeError('Missing service ' + tag)
    return process


def config(**settings):
    tmp = HERE / 'fake.next.json'
    tmp.write_text(json.dumps(settings))
    tmp.replace(HERE / 'fake.json')


def stat_sample(pids):
    values = {}
    for name, pid in pids.items():
        fields = panel_state.process(pid)
        ticks = int(fields[11]) + int(fields[12])
        if name == 'camera_monitor':
            ticks += int(fields[13]) + int(fields[14])
        values[name] = ticks
    return values


def pause_with_health(seconds, stock, deadline):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        health(stock, deadline)
        time.sleep(min(.5, max(0, end - time.monotonic())))


def health(stock, deadline):
    panel_state.stock_paused(stock)
    available = memory()
    if available < FLOOR or time.monotonic() >= deadline:
        raise RuntimeError(f'Health or time floor reached, available={available} KiB')
    return available


def wait_for(check, description):
    until = time.monotonic() + READY_TIMEOUT
    while time.monotonic() < until:
        next_check = time.monotonic() + READY_PERIOD
        value = check()
        if value:
            return value
        time.sleep(max(0, min(next_check, until) - time.monotonic()))
    raise RuntimeError('Timed out waiting for ' + description)


def fake_ready(fake, stock, deadline):
    def listening():
        health(stock, deadline)
        if fake.poll() is not None:
            raise RuntimeError(f'Fake proxy exited ({fake.returncode}). See fake.out.')
        try:
            return obtain(BASE + '/moonclient-ready', timeout=.20).get('pid') == fake.pid
        except OSError:
            return False

    wait_for(listening, 'fake Moonraker HTTP 200 from the staged PID')


def expected_view(app, view, stock, deadline):
    path = RUNTIME / 'app.log'

    def rendered():
        health(stock, deadline)
        if app.poll() is not None:
            raise RuntimeError(f'Staged app exited ({app.returncode}). See app.log and app output.')
        try:
            content = path.read_text(errors='replace')
        except FileNotFoundError:
            return False
        if 'Traceback' in content:
            raise RuntimeError('Staged app failed, see app.log')
        if 'moonclient-view ' + view not in content:
            return False
        try:
            panel_state.check_openers(stock, app.pid)
        except (OSError, RuntimeError):
            return False
        return True

    wait_for(rendered, f'{view} view and exclusive touch grab')
    if int(panel_state.process(app.pid)[16]) != 10:
        raise RuntimeError('App is not running at nice +10')


def arm(name, pids, stock, deadline):
    # Read server.info before the window. The test proxy's counters are local.
    info = obtain(REAL + '/server/info')['result']
    emit(arm=name, sockets=info.get('websocket_count'), klippy=info.get('klippy_state'), pids=pids, tick_hz=TICKS)
    before = obtain(BASE + '/moonclient-stats')
    start = time.monotonic()
    for i in range(31):
        due = start + i * SAMPLE_PERIOD
        time.sleep(max(0, due - time.monotonic()))
        emit(arm=name, t=time.monotonic(), ticks=stat_sample(pids), mem=health(stock, deadline))
    after = obtain(BASE + '/moonclient-stats')
    emit(arm=name, counts={k: v - before.get(k, 0) for k, v in after.items()})


def launch(label):
    for path in ('app.log', 'app.log.1', 'app.pid'):
        (RUNTIME / path).unlink(missing_ok=True)
    out = (HERE / (label + '.out')).open('a')
    env = dict(os.environ, KOBRA_MOONRAKER=BASE, KOBRA_LVGL_STOCK='1', KOBRA_DIM_AFTER='900', PYTHONDONTWRITEBYTECODE='1',
               TZ='EST5EDT,M3.2.0,M11.1.0')
    with out:
        return subprocess.Popen(['nice', '-n', '10', sys.executable, 'main.py'], cwd=HERE / label,
                                env=env, stdout=out, stderr=subprocess.STDOUT)


def restore(stock):
    panel_state.stock_paused(stock)
    try:
        return panel_state.normal(stock)
    except RuntimeError:
        panel_state.stopped(stock)
    with (HERE / 'restore.log').open('w') as output:
        subprocess.run(['sh', 'app.sh', 'start'], cwd=panel_state.DEPLOYED, stdout=output,
                       stderr=subprocess.STDOUT, timeout=35, check=True)
    def restored():
        panel_state.stock_paused(stock)
        try:
            return panel_state.normal(stock)
        except RuntimeError:
            return None

    return wait_for(restored, 'one restored deployed app and exclusive touch grab')


def main():
    stock = int(sys.argv[1])
    owner = sys.argv[2].strip()
    if not owner.startswith('moonclient ') or (LOCK / 'owner').read_text().strip() != owner:
        raise RuntimeError('No matching panel lock')
    started, fake, app = False, None, None
    deadline = time.monotonic() + max(0, 390 - (time.time() - int(owner.split()[1])))
    try:
        health(stock, deadline)
        panel_state.normal(stock)
        pids = services()
        if obtain(REAL + '/printer/objects/query?print_stats=state')['result']['status']['print_stats']['state'] != 'standby':
            raise RuntimeError('The real printer is not in standby')
        started = True
        subprocess.run(['sh', 'app.sh', 'stop'], cwd=panel_state.DEPLOYED, timeout=25)
        panel_state.stopped(stock)
        health(stock, deadline)
        config()
        with (HERE / 'fake.out').open('w') as out:
            fake = subprocess.Popen([sys.executable, '-B', 'fakemoon.py'], env=dict(
                os.environ, KOBRA_FAKE_CONFIG=str(HERE / 'fake.json'),
                KOBRA_FAKE_POST_LOG=str(HERE / 'post.log'), KOBRA_FAKE_CACHE_READS='1'),
                stdout=out, stderr=subprocess.STDOUT)
        fake_ready(fake, stock, deadline)
        pids['fake'] = fake.pid
        health(stock, deadline)
        for label, view in (('old', 'home'), ('new', 'home'), ('new', 'print'), ('old', 'print')):
            config(**({'status': PRINT, 'metadata': PRINT_META} if view == 'print' else {}))
            if app is None or label != active_label:
                stop(app)
                app = launch(label)
                active_label = label
            pids['ui'] = app.pid
            expected_view(app, view, stock, deadline)
            pause_with_health(SETTLE_SECONDS, stock, deadline)
            arm(label + '-' + view, pids, stock, deadline)
            if label == 'old' and view == 'home':
                for mode, name in (('/printer/objects/query', 'cached-status'), (True, 'cached-all'), (False, 'old-home-repeat')):
                    config(cached_reads=mode)
                    pause_with_health(CACHE_SETTLE_SECONDS, stock, deadline)
                    arm(name, pids, stock, deadline)
            if (RUNTIME / 'app.log').exists():
                (HERE / (label + '-' + view + '.log')).write_bytes((RUNTIME / 'app.log').read_bytes())
    finally:
        stop(app)
        stop(fake)
        if started:
            emit(restored=restore(stock))
        if (LOCK / 'owner').read_text().strip() == owner:
            (LOCK / 'owner').unlink()
            LOCK.rmdir()


def interrupted(signum, _):
    raise SystemExit(128 + signum)


if __name__ == '__main__':
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)
    main()
