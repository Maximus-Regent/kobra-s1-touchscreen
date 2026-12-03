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


def tool(material, color, seconds, image=None):
    return {
        'estimated_time': seconds, 'filament_weight_total': 27, 'layer_count': 119,
        'filament_type': material, 'filament_colors': color.split(';'),
        'referenced_tools': list(range(len(color.split(';')))),
        'thumbnails': [{'width': 512, 'height': 512, 'relative_path': image + '.png'}] if image else [],
    }


FILES = {
    FILE: tool('PLA', '0b0b0b', 3923, 'plinth'),
    'PETG fixture for ten hours.gcode': tool('PETG', 'f5f5f5', 37380, 'petg'),
    'White ABS flex test PRINT FIRST.gcode': tool('ABS', 'f5f5f5', 12900, 'abs'),
    'Four-colour PLA housing.gcode': tool('PLA;PLA;PLA;PLA', '0b0b0b;949aa2;5479e6;d4cae8', 43500, 'cover'),
    LONG_FILE: tool('PLA', '949aa2', 9360),
    '打印机外壳连接支架加强版 V25.gcode': tool('PLA', '5479e6', 3900, 'cover'),
    'Blue PETG cover V24.gcode': tool('PETG', '5479e6', 5020, 'petg'),
    'Bed cable clip.gcode': tool('PLA', '949aa2', 630, 'abs'),
}

REQUIRED = {
    '01': ('Starting up…',),
    '02': ('Kobra S1', 'Base plinth'),
    '03': ('Files', 'PETG fixture'),
    '04': ('Files', 'PETG · 10h 23m', 'Ring V25'),
    '05': ('Files', '2 / 2'),
    '06': ('A to Z',),
    '07': ('No PETG loaded', 'PLA · 12h 05m'),
    '08': ('ABS · 3h 35m',),
    '10': ('Start print', 'Matches'),
    '11': ('Which slot feeds', 'PETG · different', 'Close'),
    '13': ('No slot', 'pick a slot above'),
    '14': ('Start anyway',),
    '16': ('That file is gone',),
    '17': ('Files', 'No print files yet'),
    '18': ('Kobra S1', 'No print files yet'),
    '19': ('Filament', 'Dryer off'),
    '20': ('Slot 4 is empty',),
    '21': ('Loading slot 2…',),
    '22': ('Drying 45° · 3h 12m left',),
    '23': ('TARGET', 'Nozzle', 'Bed'),
    '24': ('Home all', 'Motors off'),
    '25': ('Motors off',),
    '26': ('Home the printer first', 'Must home axis first', 'Log ·'),
    '27': ('Wi-Fi', 'Lab · 192.0.2.147 · strong'),
    '28': ('Starting the print didn’t work', 'printer rejected the job'),
    '29': ('HEATING', 'The bed: 41° → 60°'),
    '30': ('STARTING', 'Leveling and loading filament'),
    '31': ('PRINTING', '38%'),
    '32': ('Print speed', '100%', 'Close'),
    '34': ('The material was loaded into the toolhead.', 'continues with the new spool.'),
    '35': ('Back to print', 'Feeding'),
    '36': ('Filament', 'Feeding', 'after the print'),
    '37': ('TARGET', 'Presets unlock after the print'),
    '38': ('Moving is off during a print',),
    '39': ('Settings', 'after the print'),
    '40': ('Printer busy',),
    '41': ('PAUSED', 'Filament ran out on slot 2'),
    '42': ('DONE', 'cooling to 35° for removal'),
    '43': ('ready to remove',),
    '44': ('STOPPED', 'Printed · stopped at 52%'),
    '45': ('PRINT FAILED', "The nozzle didn't heat up as expected"),
    '46': ('PRINTER STOPPED', "The printer's controller stopped"),
    '47': ('Starting up…',),
    '48': ('Connecting to the printer…', 'reconnecting'),
    '49': ('Connecting to the printer…', 'Restart screen'),
    '50': ('This screen hit a problem',),
    '51': ('Kobra S1',),
    '52': ('Files', '打印机外壳'),
    '53': ('Reading file…',),
    '54': ('Starting…', 'Heating bed 41° → 60°'),
    '55': ('Start print', 'Slot 4'),
}


def verify_frame(app, lv, name):
    def labels(obj):
        if not obj.has_flag(lv.OBJ_FLAG.HIDDEN):
            if isinstance(obj, lv.label):
                yield obj.get_text()
            for i in range(obj.get_child_count()):
                yield from labels(obj.get_child(i))

    state = name.split('-')[1]
    shown = '\n'.join([*labels(app.scr), *labels(lv.layer_top())]).replace('’', "'")
    absent = [s for s in REQUIRED.get(state, ()) if s.replace('’', "'") not in shown]
    if state in ('29', '30', '31') and app.error_context:
        absent.append('dismissed start error')
    if state == '03' and 'PETG ·' in shown:
        absent.append('blank metadata chips')
    if state == '25' and 'Motors off' not in '\n'.join(labels(lv.layer_top())):
        absent.append('visible banner')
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
            elif url.path == '/server/files/list':
                available = c.get('files', list(FILES))
                result = [{'path': f, 'modified': 1700000000 - i, 'size': 12345} for i, f in enumerate(available)]
            elif url.path == '/server/files/metadata':
                filename = parse_qs(url.query)['filename'][0]
                result = FILES.get(filename, {})
            elif url.path == '/server/history/list':
                result = {'jobs': []}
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
            if c.get('busy'):
                app.moon.busy['filament'] = 'Loading slot 2'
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
    import main
    import moon

    install(main, moon, panel=True)
    Path('/tmp/design/app.pid').write_text(str(os.getpid()))
    app = main.App()
    # Save the actual first committed framebuffer before advancing app timers.
    main.lv._lvgl.lv_refr_now(main.lv.ffi.NULL)
    with open('/dev/fb0', 'rb') as fb:
        (ROOT / 'first.raw').write_bytes(fb.read(800 * 480 * 4))

    def frame(t):
        request = ROOT / 'frame.request'
        if request.exists():
            name = request.read_text().strip()
            main.lv._lvgl.lv_refr_now(main.lv.ffi.NULL)
            (ROOT / 'frame.error').write_text(verify_frame(app, main.lv, name))
            request.unlink()

    main.lv.timer_create(frame, 30, None)
    app.run()


if __name__ == '__main__':
    {'proxy': serve, 'panel': panel_app}[sys.argv[1]]()
