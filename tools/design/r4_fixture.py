"""Isolated Moonraker fixture and capture hooks shared by the host and panel runners."""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(os.environ['KOBRA_CAPTURE_DIR'])
CONFIG = ROOT / 'capture.json'
FILE = 'Base plinth (top face down).gcode'
LONG_FILE = 'Anycubic Paper Thread Reel Replacement Outer Ring V25.gcode'
ONE_TOOL = 'Single-color base plinth.gcode'


def tool(material, color, seconds, image=None):
    return {
        'estimated_time': seconds, 'filament_weight_total': 27, 'layer_count': 119,
        'filament_type': material, 'filament_colors': color.split(';'),
        'referenced_tools': list(range(len(color.split(';')))),
        'thumbnails': [{'width': 512, 'height': 512, 'relative_path': image + '.png'}] if image else [],
    }


FILES = {
    FILE: tool('PLA;PLA', '0b0b0b;949aa2', 3923, 'plinth'),
    'PETG fixture for ten hours.gcode': tool('PETG', 'f5f5f5', 37380, 'petg'),
    'White ABS flex test PRINT FIRST.gcode': tool('ABS', 'f5f5f5', 12900, 'abs'),
    'Four-color PLA housing.gcode': tool('PLA;PLA;PLA;PLA', '0b0b0b;949aa2;5479e6;d4cae8', 43500, 'cover'),
    LONG_FILE: tool('PLA', '949aa2', 9360),
    '打印机外壳连接支架加强版 V25.gcode': tool('PLA', '5479e6', 3900, 'cover'),
    'Blue PETG cover V24.gcode': tool('PETG', '5479e6', 5020, 'petg'),
    'Bed cable clip.gcode': tool('PLA', '949aa2', 630, 'abs'),
}
DEFAULT_FILES = list(FILES)
FILES[ONE_TOOL] = tool('PLA', '0b0b0b', 3923, 'plinth')
OWNER_FILE = "Owner's single-color base plinth.gcode"
FILES[OWNER_FILE] = FILES[ONE_TOOL]
DARK_FILE = 'Four dark filaments.gcode'
FILES[DARK_FILE] = tool('PLA;PLA;PLA;PLA', '000000;404347;182348;4b291c', 43500, 'cover')
THREE_TOOL = 'Long three-color reference bracket for the rear electronics enclosure V25.gcode'
FILES[THREE_TOOL] = tool('PLA;PLA;PLA', '0b0b0b;949aa2;5479e6', 43500, 'cover')

REQUIRED = {
    '01': ('Starting up…',),
    '02': ('Kobra S1', 'Base plinth', '1h 05m · PLA'),
    '03': ('Files', 'PETG fixture'),
    '04': ('Files', 'PETG · 10h 23m', 'Ring V25', 'Shared slot 3'),
    '05': ('Files', '2 / 2'),
    '06': ('A to Z',),
    '07': ('No PETG loaded', 'PLA · 12h 05m'),
    '08': ('ABS · 3h 35m',),
    '10': ('Start print', 'Matches', 'Slot 2', 'Slot 3', 'Time', 'Filament', 'Layers', '1h 05m', '27 g', '119'),
    '11': ('Which slot feeds', 'PETG · different', 'Close'),
    '13': ('No slot', 'pick a slot above'),
    '14': ('Start anyway', 'this file needs ABS', 'pick another slot'),
    '16': ('That file is gone',),
    '17': ('Files', 'No print files yet'),
    '18': ('Kobra S1', 'No print files yet'),
    '19': ('Filament', 'Dryer off'),
    '20': ('Slot 4 is empty',),
    '21': ('Loading slot 2…', 'Loading…', 'Heating the nozzle · 140° → 220°'),
    '22': ('Drying 45° · 3h 12m left',),
    '23': ('TARGET', 'Nozzle', 'Bed', 'Heater off'),
    '24': ('Home all', 'Motors off', '−10', '−1'),
    '25': ('Motors off',),
    '26': ('Home the printer first', 'Tap Home all, then try the move again.', 'Must home axis first', 'Log ·'),
    '27': ('Wi-Fi', 'Lab · 192.0.2.147 · strong', 'Storage', 'Dims after 3 min', 'Stock screen'),
    '28': ('Starting the print didn’t work', 'printer rejected the job'),
    '29': ('HEATING', '60°', 'Heating bed · 41° → 60°'),
    '30': ('STARTING', 'Leveling and loading filament'),
    '31': ('PRINTING', '38%'),
    '32': ('Print speed', '100%', 'Close'),
    '34': ('Loaded into the toolhead. Printing continues.',),
    '35': ('Back to print', 'Feeding'),
    '36': ('Filament', 'Feeding', 'after the print'),
    '37': ('TARGET', 'Presets unlock after the print'),
    '38': ('Moving is off during a print',),
    '39': ('Settings', 'after the print'),
    '40': ('Printer busy', 'in use'),
    '41': ('PAUSED', 'Paused on the screen'),
    '42': ('DONE', 'cooling to 35° for removal'),
    '43': ('ready to remove',),
    '44': ('STOPPED', 'printed · stopped at 52%'),
    '45': ('PRINT FAILED', "The nozzle didn't heat up as expected"),
    '46': ('PRINTER STOPPED', "The printer's controller stopped", 'Stock screen', 'Hold · restarts'),
    '47': ('Starting up…',),
    '48': ('Connecting to the printer…', 'reconnecting'),
    '49': ('Connecting to the printer…', 'Stock screen', 'Hold · restarts'),
    '50': ('SCREEN ERROR', 'This screen hit a problem', 'The printer is fine.', '…/'),
    '51': ('Kobra S1',),
    '52': ('Files', '打印机外壳'),
    '53': ('Start print', 'reading the file'),
    '54': ('Starting…', 'Heating bed · 41° → 60°'),
    '55': ('Start print', 'Slot 4'),
    '56': ('Single-color base plinth', 'Start print', 'Matches', 'Time', 'Filament', 'Layers', '119'),
    '57': ('PAUSED', 'Slot 2 · ran out'),
    '58': ("Slot 2 isn't PETG",),
    '59': ('Loading slot 2…', 'Heating the nozzle · 180° → 220°'),
    '60': ('Loading slot 2…', 'Feeding…'),
    '61': ('Starting…', 'Heating bed · 50° → 60°'),
    '62': ('TARGET', 'Heating · 2 min'),
    '63': ('Kobra S1', 'Loaded'),
    '64': ('Dry 4 h', '45° · 3 materials'),
    'controls': ('Controls', 'Temperature', 'Move'),
    'files': ('Files', 'Newest', 'Ring V25'),
}


R5_REQUIRED = {
    '04': (*REQUIRED['04'], '打印机外壳连接 支架加强版 V25'),
    '14': ('Start anyway', 'Slot 1 has PETG; this file needs ABS. Tap the row to pick another slot.'),
    '40': ('Start print', 'after the current print', 'in use'),
    '45': ('PRINT FAILED', 'The nozzle didn’t heat up as expected'),
    '46': ('PRINTER STOPPED', 'The printer’s controller stopped', 'Stock screen', 'Hold · restarts'),
    '48': ('OFFLINE', 'Connecting to the printer…', '23°', '41°', 'The printer’s software isn’t answering yet.'),
    '49': ('OFFLINE', 'Connecting to the printer…', 'Stock screen', 'Hold · restarts'),
    '54': ('STARTING', 'Heating bed', '41° → 60°'),
    '55': ('Start print', 'Slot 4', 'Time', 'Filament', 'Layers', '12h 05m', '27 g', '119'),
    '57': ('PAUSED', 'Slot 2 · ran out'),
    '58': ('Slot 2 isn’t PETG',),
    '61': ('STARTING', 'Heating bed', '50° → 60°'),
    '63': ('Kobra S1', 'Black'),
    '65': ('Back to print', 'Feeding'),
    '66': ('Yellow PLA', 'PRINTING', 'Feeding'),
    '67': ('Yellow', 'Filament', 'Feeding'),
    '68': ('Back to print', 'Feeding'),
    '69': ('Orange PLA', 'PRINTING', 'Feeding'),
    '70': ('Orange', 'Filament', 'Feeding'),
    '71': ('Back to print', 'Feeding'),
    '72': ('Black PLA', 'PRINTING', 'Feeding'),
    '73': ('Black', 'Filament', 'Feeding'),
    '74': ('PLA · 12h 05m',),
    '75': ('STARTING', 'Leveling'),
    '76': ('STARTING', 'Loading filament'),
    '77': ('Loading slot 2…', 'Feeding…'),
    '78': ('Filament', 'Load', 'Unload'),
    '79': ("Owner's single-color", 'Start print'),
    '80': ('Start print', 'Slot 4', 'Time', 'Filament', 'Layers', 'enclosure V25'),
    'start': ('Delete', 'Tap a row to'),
    'mismatch': ('Start anyway', 'Tap the row to pick another slot'),
    'picker': ('Which slot feeds', 'Close'),
    'home': ('Kobra S1', 'Back to print'),
    '81': ('Newest', '2 files', 'Long three-color', 'V25', 'PLA · 12h 05m'),
    '82': ('Loading slot 2…', 'Feeding…'),
}

R51_REQUIRED = {
    '21': ('Loading slot 2…', 'Heating…', 'Heating the nozzle · 140° → 220°'),
    '26': ('Home the printer first', 'Tap Home all, then try the move again.', 'OK'),
    '27': REQUIRED['27'],
    '39': REQUIRED['39'],
    '41': ('PAUSED', 'You paused the print.'),
    '50': ('SCREEN ERROR', 'The screen app restarted after an error', 'The printer is fine and any print continues.', '…/'),
    '57': ('PAUSED', 'Slot 2 ran out of filament. Load a new spool, then tap Resume.', 'Slot 2 · ran out'),
    '83': ('Home all', 'Not homed', 'Home first to move'),
    '84': ('Home all', 'Not homed', 'Home first to move'),
    '85': ('Home all', 'Not homed', 'Home first to move'),
    '86': ('Home all', 'Not homed', 'Home first to move'),
    '87': ('Settings', 'Firmware 2.7.1.0', '2026.12.1', 'Rinkhals'),
    '88': ('Filament', 'Feeding', 'Blue'),
    '89': ('Filament', 'In toolhead', 'Blue'),
}


def verify_frame(app, lv, name):
    import main

    def labels(obj):
        if not obj.has_flag(lv.OBJ_FLAG.HIDDEN):
            if isinstance(obj, lv.label):
                yield obj, obj.get_text()
            for i in range(obj.get_child_count()):
                yield from labels(obj.get_child(i))

    state = name.split('-')[1]
    r51 = name.startswith('r51-')
    r5 = r51 or name.startswith('r5-')
    required = R5_REQUIRED.get(state, REQUIRED.get(state, ())) if r5 else REQUIRED.get(state, ())
    if r51:
        required = R51_REQUIRED.get(state, required)
    all_labels = [*labels(app.scr), *labels(lv.layer_top())]
    shown = '\n'.join(s for _, s in all_labels)
    if not r5:
        shown = shown.replace('’', "'")
        required = [s.replace('’', "'") for s in required]
    normalized = ' '.join(shown.split())
    absent = [s for s in required if s not in normalized]
    if r5:
        for label, value in all_labels:
            if "'" in value:
                assert "Owner's" in value and value.count("'") == 1, value
    for glyph, label in all_labels:
        if label.startswith(('Shared slot', 'No ')) or ' isn’t ' in label or label.endswith(' mismatch'):
            parent = glyph.get_parent()
            if parent.get_height() == 24:
                assert glyph.get_long_mode() == lv.LABEL_LONG_MODE.CLIP.value, (label, glyph.get_long_mode())
                assert glyph.get_x() + main.measure(label, 'caption') + 8 <= parent.get_width(), label
    if state in ('29', '30', '31') and app.error_context:
        absent.append('dismissed start error')
    if state == '03' and 'PETG ·' in shown:
        absent.append('blank metadata chips')
    if state == '25' and 'Motors off' not in '\n'.join(s for _, s in labels(lv.layer_top())):
        absent.append('visible banner')
    if state == '63' and r5 and not absent:
        assert 'Loaded' not in shown
        assert 18 + main.measure('Black', 'caption') <= 92
    if r5 and state in ('54', '61', '75', '76') and not absent:
        assert shown.lower().count('starting') == 2, shown
    if r5 and state == '57' and not absent:
        assert shown.count('Slot 2 · ran out') == 2, shown
    if r51 and not absent:
        if state in ('26', '83', '84', '85', '86'):
            assert 'Must home axis first' not in shown and 'Log ·' not in shown, shown
        if state in ('83', '84', '85', '86'):
            assert app.error_context is None, 'disabled jog opened a dialog'
        if state in ('60', '77', '82'):
            assert [value for _, value in all_labels].count('Feeding…') == 2, shown
        if state == '80':
            assert 'Tap a row' not in shown, shown
        if state == '57':
            assert 'Slot 2 ran out of filament.\nLoad a new spool, then tap Resume.' in shown, shown
        if state == '46':
            assert '...' not in shown and '…' in shown, shown
        if state in ('27', '39'):
            assert 'Firmware' not in shown and 'Kobra S1 Combo' not in shown and 'Rinkhals' not in shown, shown
        if state == '89':
            assert 'Feeding' not in shown, shown
    if r5 and state.isdecimal() and 65 <= int(state) <= 73:
        color = (0xf4cc2d, 0xef9022, 0x0b0b0b)[(int(state) - 65) // 3]
        assert app.active_gate() == 1 and app.gates()[1]['c'] == color
        assert main.accent(color) == main.SILVER
    if state == '64':
        assert main.measure('45° · PLA+PETG+ABS', 'caption') > 152
        assert main.measure('45° · 3 materials', 'caption') <= 152
    return 'missing ' + repr(absent) + '\n' + shown if absent else ''


def config():
    try:
        return json.loads(CONFIG.read_text())
    except FileNotFoundError:
        return {}


def status(c):
    empty = c.get('missing_petg', False)
    colors = ['f5f5f5', '0b0b0b', '949aa2', '5479e6']
    if c.get('four_pla'):
        colors = ['0b0b0b', '949aa2', '5479e6', 'd4cae8']
    if c.get('dark_dots'):
        colors = ['000000', '404347', '182348', '4b291c']
    base = {
        'webhooks': {'state': 'ready'},
        'print_stats': {'state': 'standby', 'filename': '', 'print_duration': 0, 'message': ''},
        'virtual_sdcard': {'progress': 0}, 'display_status': {'progress': 0},
        'heater_bed': {'temperature': 41, 'target': 0}, 'extruder': {'temperature': 23, 'target': 0},
        'gcode_move': {'speed_factor': 1}, 'toolhead': {'homed_axes': ''},
        'mmu': {'num_gates': 4, 'gate': -1, 'ttg_map': [1, 2, 3, 0],
                'gate_status': [1, 1, 1, 1 if c.get('four_pla') else 0],
                'gate_material': ['PLA' if empty or c.get('four_pla') else 'PETG', 'PLA', 'PLA', 'PLA'],
                'gate_color': colors},
        'mmu_machine': {'unit_0': {'dryer_status': 'stop'}},
    }
    for obj, values in c.get('status', {}).items():
        base.setdefault(obj, {}).update(values)
    return base


def serve():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlsplit

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, data):
            payload = json.dumps(data).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            c = config()
            url = urlsplit(self.path)
            if c.get('down') and url.path == '/printer/objects/query':
                self.reply(503, {'error': {'message': 'Fixture offline'}})
                return
            if url.path == '/printer/objects/query':
                result = {'status': status(c)}
            elif url.path == '/__capture/preflight' and ROOT.as_posix().startswith('/useremain/tmp/design/'):
                from urllib.request import urlopen

                try:
                    with urlopen('http://127.0.0.1:7125/printer/objects/query?print_stats', timeout=4) as response:
                        job = json.load(response)['result']['status']['print_stats']['state']
                    result = {'idle': job not in ('printing', 'paused')}
                except (OSError, ValueError, KeyError):
                    self.reply(503, {'error': {'message': 'Cannot verify physical printer is idle'}})
                    return
            elif url.path == '/server/files/list':
                available = c.get('files', DEFAULT_FILES)
                result = [{'path': f, 'modified': 1700000000 - i, 'size': 12345} for i, f in enumerate(available)]
            elif url.path == '/server/files/metadata':
                filename = parse_qs(url.query)['filename'][0]
                result = FILES.get(filename, {})
            elif url.path == '/server/history/list':
                result = {'jobs': []}
            elif url.path == '/printer/info' and c.get('versions'):
                result = {'software_version': '2.7.1.0'}
            elif url.path == '/machine/update/status' and c.get('versions'):
                result = {'version_info': {'rinkhals': {'version': '2026.12.1'}}}
            elif url.path == '/machine/device_power/devices':
                result = {'devices': [{'device': 'chamber_light', 'status': 'on'}]}
            else:
                self.reply(404, {'error': {'message': 'Unknown fixture endpoint'}})
                return
            self.reply(200, {'result': result})

        def do_POST(self):
            c = config()
            # This proxy has no upstream. Record the method and path without replaying them.
            with (ROOT / 'posts.log').open('a') as output:
                print(self.command, self.path, file=output)
            if c.get('post_delay'):
                time.sleep(c['post_delay'])
            if c.get('post_error'):
                self.reply(400, {'error': {'message': c['post_error']}})
            else:
                self.reply(200, {'result': 'ok'})

        do_DELETE = do_POST

    ThreadingHTTPServer(('127.0.0.1', 7199), Handler).serve_forever()


def install(main, moon, panel=False):
    assert moon.BASE == 'http://127.0.0.1:7199'
    moon.GCODES = str(ROOT / 'gcodes')

    class FixtureMoon(moon.Moon):
        def _poll_net(self):
            self.net = {'ssid': 'Lab', 'ip': '192.0.2.147', 'signal': -51}

        def meta(self, path):
            if config().get('loading'):
                return None
            return super().meta(path)

    main.Moon = FixtureMoon
    main.App.keep_stock_paused = lambda self: None
    main.App.to_stock = lambda self, force=False: None
    main.App.reboot = lambda self, force=False: None
    original_tick = main.App.tick

    def tick(app):
        c = config()
        before = getattr(app, '_fixture', {})
        if c != before:
            app._fixture = c
            if c.get('files') != before.get('files'):
                app.moon.send('refresh')
            if c.get('loading') != before.get('loading'):
                app.moon.meta_ver += 1
            if c.get('offline_elapsed') and app.moon.offline_since is not None:
                app.moon.offline_since = time.monotonic() - c['offline_elapsed']
            if c.get('busy'):
                if not before.get('busy'):
                    app.heat_progress.pop(('filament', 'extruder'), None)
                app.moon.busy['filament'] = 'Loading slot 2'
                if c.get('feeding_elapsed') is not None and app.load_progress[1] is not None:
                    app.load_progress = app.load_progress[0], time.monotonic() - c['feeding_elapsed']
            else:
                app.moon.busy.pop('filament', None)
            if c.get('fallback') and app.tab != 'capture_fallback':
                app.tab = 'capture_fallback'
                app.render()
            if c.get('notice'):
                app.moon.notice = (c['notice'], False, time.monotonic())
            if c.get('dim'):
                app.dim()
        original_tick(app)

    main.App.tick = tick
    if panel:
        # Exercise the dim/wake guard without changing sysfs on the shared printer.
        main.App.backlight = lambda self, level: (ROOT / 'backlight.requested').write_text(str(level))
        original_dim = main.App.dim
        original_wake = main.App.wake

        def mark(fn, name):
            def wrapped(app):
                fn(app)
                (ROOT / name).touch()
            return wrapped

        main.App.dim = mark(original_dim, 'dimmed')
        main.App.wake = mark(original_wake, 'woke')


def panel_app():
    print('Loading the panel fixture', flush=True)
    import main
    import moon

    install(main, moon, panel=True)
    Path('/tmp/design/app.pid').write_text(str(os.getpid()))
    print('Opening the framebuffer and input', flush=True)
    app = main.App()
    # Save the first framebuffer only when that state is part of the requested pass.
    print('Refreshing the first frame', flush=True)
    main.lv._lvgl.lv_refr_now(main.lv.ffi.NULL)
    if os.environ.get('KOBRA_CAPTURE_FIRST') == '1':
        with open('/dev/fb0', 'rb') as fb:
            (ROOT / 'first.raw').write_bytes(fb.read(800 * 480 * 4))

    def frame(t):
        request = ROOT / 'frame.request'
        if request.exists():
            name = request.read_text().strip()
            main.lv._lvgl.lv_refr_now(main.lv.ffi.NULL)
            try:
                error = verify_frame(app, main.lv, name)
            except AssertionError as failure:
                error = repr(failure)
            (ROOT / 'frame.error').write_text(error)
            request.unlink()

    main.lv.timer_create(frame, 30, None)
    (ROOT / 'panel.ready').touch()
    app.run()


if __name__ == '__main__':
    {'proxy': serve, 'panel': panel_app}[sys.argv[1]]()
