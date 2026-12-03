"""Drive the locked panel through the Filament states and collect framebuffers."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from time import monotonic, sleep
from urllib.request import urlopen

from scenarios import COLOURFUL, EMPTY, LOADING, OWNER, OWNER_COLOURS, PRINTING


ROOT = Path(os.environ['KOBRA_CAPTURE_DIR'])
APP = Path(__file__).resolve().parent
SYSTEM_UI = os.environ['STOCK_UI_PID']
MIN_KIB = 61440


def check():
    if Path(f'/proc/{SYSTEM_UI}/comm').read_text().strip() != 'K3SysUi':
        raise RuntimeError('K3SysUi disappeared')
    line = next(s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))
    kib = int(line.split()[1])
    with (ROOT / 'memory.log').open('a') as log:
        print(f'{monotonic():.3f} {kib}', file=log)
    if kib <= MIN_KIB:
        raise RuntimeError(f'Low MemAvailable: {kib} KiB')


def put(path, data):
    pending = path.with_suffix('.next')
    pending.write_text(json.dumps(data))
    pending.replace(path)


def wait_for(predicate, describe, seconds=20):
    end = monotonic() + seconds
    while monotonic() < end:
        check()
        if predicate():
            return
        sleep(.35)
    raise RuntimeError(f'timed out waiting for {describe}')


def view(name=None, **expected):
    response = ROOT / 'frame.response'
    response.unlink(missing_ok=True)
    put(ROOT / 'frame.request', {'name': name, 'expect': expected})
    wait_for(response.exists, name or expected)
    row = json.loads(response.read_text())
    if name:
        with (ROOT / 'captures.jsonl').open('a') as log:
            print(json.dumps({'name': name, **row}), file=log)
    print(name or 'verified', row, flush=True)
    return row


def tap(x, y):
    check()
    subprocess.run([sys.executable, str(APP / 'ktouch.py'), str(x), str(y), '.16'], check=True, timeout=6)
    sleep(.45)


def owner_state():
    """Read the current slots and whether they match the specified owner setup."""
    objects = 'mmu=gate_color,gate_material,gate_status,gate,num_gates,ttg_map&mmu_machine=unit_0'
    objects += '&extruder=temperature,target&heater_bed=temperature,target'
    with urlopen('http://127.0.0.1:7125/printer/objects/query?' + objects, timeout=5) as res:
        real = json.load(res)['result']['status']
    gate = real.get('mmu') or {}
    colors = [str(c).lstrip('#').lower() for c in gate.get('gate_color', [])]
    loaded = [c not in (0, None, -1) for c in gate.get('gate_status', [])]
    unit = (real.get('mmu_machine') or {}).get('unit_0') or {}
    real['mmu_machine'] = {'unit_0': {key: unit[key] for key in ('dryer_status', 'dryer_temp', 'dryer_target_temp',
                                                                'dryer_remaining') if key in unit}}
    valid = len(colors) == len(loaded) == 4
    matches = valid and colors[:3] == OWNER['status']['mmu']['gate_color'][:3] and loaded == [True, True, True, False]
    return {'status': real} if valid else None, matches


def halt(proc):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def app_capture(initial):
    put(ROOT / 'capture.json', initial)
    proxy = app = None
    try:
        with (ROOT / 'proxy.log').open('w') as proxy_log, (ROOT / 'app-stdout.log').open('w') as app_log:
            proxy = subprocess.Popen([sys.executable, 'r4_fixture.py', 'proxy'], stdout=proxy_log, stderr=proxy_log)
            def proxy_ready():
                if proxy.poll() is not None:
                    raise RuntimeError('fixture server exited')
                try:
                    with urlopen('http://127.0.0.1:7199/printer/objects/query?webhooks', timeout=1) as res:
                        return res.status == 200
                except OSError:
                    return False
            wait_for(proxy_ready, 'fake Moonraker', 10)
            app = subprocess.Popen(['nice', '-n', '10', sys.executable, 'panel_app.py'], stdout=app_log, stderr=app_log)
            view('00-home', view='browse/home', print_state='standby')
            tap(48, 125)
            view('01-owner', view='browse/filament', slot=1, hero=True, colours=list(OWNER_COLOURS))
            tap(332, 242)
            view('02-bay-3', view='browse/filament', slot=3, hero=True)
            tap(635, 320)
            view('07-empty-slot-selected', view='browse/filament', slot=4, hero=True, loaded=[True, True, True, False])
            tap(635, 104)
            view(view='browse/filament', slot=1)
            put(ROOT / 'capture.json', COLOURFUL)
            view('03-colourful-toolhead', view='browse/filament', slot=1, hero=True, active=1)
            put(ROOT / 'capture.json', EMPTY)
            view('04-all-empty', view='browse/filament', slot=1, hero=True, loaded=[False] * 4)
            put(ROOT / 'capture.json', LOADING)
            view('05-loading-slot-2', view='browse/filament', slot=2, hero=True, busy='Loading slot 2')
            tap(332, 242)
            view(view='browse/filament', slot=2, busy='Loading slot 2')
            put(ROOT / 'capture.json', PRINTING)
            view(view='print/print', print_state='printing')
            tap(76, 32)
            view(view='browse/home', print_state='printing')
            tap(48, 125)
            view('06-printing', view='browse/filament', slot=2, hero=True, busy=None, print_state='printing')
            tap(332, 242)
            view(view='browse/filament', slot=2, print_state='printing')
    finally:
        halt(app)
        halt(proxy)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    manifest = json.loads((APP / 'assets/ace/manifest.json').read_text())
    print('ACE pack', manifest['pack_id'], flush=True)
    real, matches = owner_state()
    for name in ('frame.request', 'frame.response'):
        (ROOT / name).unlink(missing_ok=True)
    source = 'read-only Moonraker gate snapshot' if matches else 'fixture for the specified colors and occupancy'
    print('owner source:', source, flush=True)
    failure = None
    try:
        app_capture(real if matches else OWNER)
    except Exception as exc:
        failure = exc
    check()
    command = ['nice', '-n', '10', sys.executable, 'check_widget.py', 'panel', str(APP), str(ROOT)]
    benchmark = subprocess.Popen(command)
    try:
        wait_for(lambda: benchmark.poll() is not None, 'widget benchmark', 90)
        if benchmark.returncode:
            raise subprocess.CalledProcessError(benchmark.returncode, command)
    finally:
        halt(benchmark)
    if failure is not None:
        raise failure


if __name__ == '__main__':
    main()
