"""Verify retained screen state via real panel input and a session-local proxy."""
import argparse
import json
import mmap
import signal
import time
import zlib
from collections import Counter
from importlib import import_module
from pathlib import Path

from fbprobe import Touch, require_bench_app
from scenarios import preflight

DEMO_FILE = import_module('verify-moon').DEMO_FILE
HOME, SLOTS, FILES, CONTROLS, SETTINGS = (52, 48), (52, 126), (52, 205), (52, 286), (52, 442)
STATUS = {
    'webhooks': {'state': 'ready', 'state_message': ''},
    'print_stats': {'state': 'standby', 'filename': '', 'message': ''},
    'extruder': {'temperature': 24, 'target': 0},
    'heater_bed': {'temperature': 28, 'target': 0},
    'mmu': {'num_gates': 4, 'gate': -1, 'gate_color': ['FF7700', '226699', '333333', '777777'],
            'gate_material': ['PLA'] * 4, 'gate_status': [1, 1, 1, 1], 'ttg_map': [0, 1, 2, 3],
            'reason_for_pause': ''},
    'mmu_machine': {'unit_0': {'dryer_status': 'stop'}},
    'toolhead': {'homed_axes': ''},
}
config = {'status': STATUS}


def atomic(path, value):
    temporary = Path(path + '.next')
    temporary.write_text(value)
    temporary.replace(path)


def mark(event, name):
    with open('trace-input.jsonl', 'a') as stream:
        print(json.dumps(dict(event=event, name=name, t=time.monotonic())), file=stream)


def overlay(name, **changes):
    config.update(changes)
    mark('overlay', name)
    atomic('fake.json', json.dumps(config))


def change(name, obj, **fields):
    STATUS[obj].update(fields)
    overlay(name)


def read_screen(token):
    atomic('observe', token)
    path = Path('screen.json')
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if path.exists():
            result = json.loads(path.read_text())
            if result['token'] == token:
                return result
        time.sleep(.05)
    raise RuntimeError('App did not answer screen observation: ' + token)


def expect(name, screen, *labels, timeout=5, exact=(), absent=(), **fields):
    deadline, attempt = time.monotonic() + timeout, 0
    while time.monotonic() < deadline:
        result = read_screen('%s:%d' % (name, attempt))
        if ((not screen or result['view'][1] == screen) and
                all(any(label in text for text in result['labels']) for label in labels) and
                all(label in result['labels'] for label in exact) and
                all(not any(label in text for text in result['labels']) for label in absent) and
                all(result[k] == v for k, v in fields.items())):
            with open('verified.jsonl', 'a') as out:
                print(json.dumps(dict(step=name, **result)), file=out)
            print('Verified', name, flush=True)
            return result
        attempt += 1
    raise AssertionError((name, screen, labels, fields, result))


def shot(name):
    read_screen('capture:' + name)
    size = 800 * 480 * 4
    with open('/dev/fb0', 'rb') as device, mmap.mmap(device.fileno(), size, access=mmap.ACCESS_READ) as pixels:
        Path(name + '.bgra.z').write_bytes(zlib.compress(pixels[:], 1))


def tap(touch, name, point, hold=.14):
    mark('down', name)
    touch.frame(point, True)
    time.sleep(hold)
    mark('release', name)
    touch.frame(None, False)


def run(touch):
    expect('ready Home', 'home', 'All files')
    for round_i in range(3):
        for view, point, label in (('filament', SLOTS, 'Dryer off'), ('files', FILES, 'Newest'),
                                   ('controls', CONTROLS, 'Temperature'), ('settings', SETTINGS, 'ACE Pro'),
                                   ('home', HOME, 'All files')):
            tap(touch, view, point)
            expect('%s round %d' % (view, round_i), view, label)

    tap(touch, 'files', FILES)
    expect('page 1', 'files', '1 /')
    tap(touch, 'next page', (748, 86))
    expect('page 2', 'files', '2 /', page=1)
    tap(touch, 'previous page', (680, 86))
    expect('page 1 again', 'files', '1 /', page=0)
    tap(touch, 'sort', (276, 85))
    expect('A to Z', 'files', 'A to Z')
    tap(touch, 'sort', (276, 85))
    expect('Newest', 'files', 'Newest')
    overlay('new file before metadata', fixture=True, hold_meta=True)
    tap(touch, 'refresh files', FILES)
    expect('fresh list', 'files', exact=('0000-render-fixture',))
    tap(touch, 'start', (211, 171))
    expect('loading metadata', 'start', 'Reading file…')
    shot('start-loading')
    overlay('metadata arrived', hold_meta=False)
    expect('loaded metadata', 'start', '120 layers', 'Start print')
    shot('start-ready')
    tap(touch, 'slot picker', (270, 220))
    expect('slot picker open', 'start', 'Which slot', overlay=True)
    shot('slot-picker')
    tap(touch, 'slot 2 in picker', (319, 220))
    expect('slot remapped', 'start', 'Slot 2', overlay=False)
    tap(touch, 'files', FILES)
    expect('files from Start', 'files', 'Newest')

    tap(touch, 'filament', SLOTS)
    expect('filament selector', 'filament', 'Slot 1', slot=0)
    tap(touch, 'select slot 2', (354, 170))
    expect('selected slot 2', 'filament', 'Slot 2', slot=1)
    change('change slot', 'mmu', gate=1, gate_color=['FF7700', '0088FF', '333333', '777777'])
    expect('updated gate', 'filament', 'Color #0088FF', 'already loaded')
    change('dryer on', 'mmu_machine', unit_0={'dryer_status': 'running', 'dryer_target_temp': 45})
    expect('dryer running', 'filament', 'Drying at 45°', 'Stop drying')
    change('dryer off', 'mmu_machine', unit_0={'dryer_status': 'stop'})
    expect('dryer stopped', 'filament', 'Dryer off', 'Dry 4 h')
    shot('filament')

    tap(touch, 'controls', CONTROLS)
    expect('temperature tab', 'controls', 'PLA 220')
    tap(touch, 'move tab', (410, 88))
    expect('move tab', 'controls', 'Not homed', ctl_tab='move')
    change('homed axes', 'toolhead', homed_axes='xyz')
    expect('homed axes', 'controls', 'Homed: XYZ')
    tap(touch, 'heat tab', (213, 88))
    expect('return to temperature', 'controls', 'PLA 220', ctl_tab='heat')
    change('temperature', 'extruder', temperature=59)
    expect('updated temperature', 'controls', '59°')
    overlay('force failing light', post_error='Synthetic light error')
    tap(touch, 'light', (722, 31))
    expect('persistent error card', 'controls', 'Synthetic light error')
    tap(touch, 'dismiss notice', (405, 296))
    expect('error card dismissed', 'controls', absent=('Synthetic light error',))
    overlay('reset command responses', post_error=None)
    tap(touch, 'home', HOME)
    expect('return Home', 'home', 'All files')

    Path('force-dim').touch()
    expect('dimming', 'home', dimmed=True)
    change('temperature while dimmed', 'extruder', temperature=37)
    expect('latest values while dimmed', 'home', 'Nozzle 37°', dimmed=True)
    tap(touch, 'wake tap', FILES)
    expect('wake swallowed', 'home', 'Nozzle 37°', dimmed=False)
    time.sleep(.42)
    tap(touch, 'files', FILES)
    expect('tap after wake', 'files', 'Newest')

    overlay('pause command latency', post_delay=True)
    STATUS.update(virtual_sdcard={'progress': .50}, display_status={'progress': .50},
                  gcode_move={'speed_factor': 1})
    change('printing', 'print_stats', state='printing', filename=DEMO_FILE, print_duration=480,
           info={'current_layer': 60, 'total_layer': 120})
    expect('printing', 'print', 'PRINTING', 'Layer 60 / 120', '50%', 'Pause')
    shot('printing')
    tap(touch, 'tune overlay', (524, 423))
    expect('Tune', 'print', 'Print speed', overlay=True)
    change('speed change under overlay', 'gcode_move', speed_factor=1.25)
    expect('Tune stays open', 'print', 'Speed 125%', overlay=True)
    tap(touch, 'close tune', (405, 300))
    expect('Tune closed', 'print', 'Speed 125%', overlay=False)
    tap(touch, 'pause pending', (119, 423))
    expect('pause pending', 'print', 'Pausing…')
    STATUS['mmu']['reason_for_pause'] = 'Load PLA'
    change('paused', 'print_stats', state='paused')
    expect('pausing complete', 'print', 'Paused: Load PLA', 'Resume')
    shot('paused')
    change('pause reason', 'mmu', reason_for_pause='Check slot 2')
    expect('updated pause reason', 'print', 'Paused: Check slot 2')
    tap(touch, 'resume pending', (119, 423))
    expect('resume pending', 'print', 'Resuming…')
    change('resume', 'print_stats', state='printing')
    expect('resumed print', 'print', 'PRINTING', 'Pause')
    STATUS['virtual_sdcard']['progress'] = .51
    change('progress', 'print_stats', info={'current_layer': 61, 'total_layer': 120})
    expect('live progress', 'print', 'Layer 61 / 120', '51%')

    mark('down', 'hold through completion')
    touch.frame((410, 365), True)
    time.sleep(.22)
    change('done while held', 'print_stats', state='complete')
    time.sleep(1.15)
    expect('done deferred until release', 'print', 'PRINTING')
    mark('release', 'hold through completion')
    touch.frame(None, False)
    expect('done', 'done', 'DONE', 'Print again')
    shot('done')
    tap(touch, 'dismiss done', (690, 420))
    expect('home after done', 'home', 'All files')
    change('second print', 'print_stats', state='printing')
    expect('new print', 'print', 'PRINTING')
    change('print error', 'print_stats', state='error', message='Synthetic print failure')
    expect('print error screen', 'error', 'PRINT FAILED', 'Synthetic print failure')
    change('new error message', 'print_stats', message='Different synthetic failure')
    expect('updated error text', 'error', 'Different synthetic failure')
    shot('print-error')
    tap(touch, 'dismiss error', (185, 420))
    expect('home after error', 'home', 'All files')
    change('firmware error', 'webhooks', state='shutdown', state_message='Synthetic firmware stopped')
    expect('firmware error', 'error', 'PRINTER STOPPED', 'Synthetic firmware stopped')
    change('startup offline', 'webhooks', state='startup')
    expect('printer startup', 'offline', 'Starting up…')
    shot('offline-startup')
    overlay('connection offline', down=True)
    expect('lost connection', 'offline', "Moonraker isn't answering")
    STATUS['webhooks']['state'] = 'ready'
    overlay('reconnect', down=False)
    expect('restored connection', 'home', 'All files')

    Path('break-settings').touch()
    tap(touch, 'settings', SETTINGS)
    expect('fallback', 'settings', 'This screen hit a problem')
    tap(touch, 'fallback home', (175, 421))
    expect('fallback navigation', 'home', 'All files')
    posts = Counter(Path('fake-posts.log').read_text().splitlines())
    assert len(posts) == 3 and posts['POST /printer/print/pause'] == posts['POST /printer/print/resume'] == 1, posts
    assert sum(posts.values()) == 3 and any(path.startswith('POST /machine/device_power/') for path in posts), posts


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--validate', action='store_true')
    args = parser.parse_args()
    if args.validate:
        pass
    elif args.preflight:
        preflight()
        atomic('fake.json', json.dumps(config))
    else:
        signal.alarm(300)
        deadline = time.monotonic() + 35
        while not Path('app.ready').exists():
            if time.monotonic() >= deadline:
                raise RuntimeError('Panel app never left initialization')
            time.sleep(.25)
        require_bench_app()
        with Touch() as touch:
            run(touch)
