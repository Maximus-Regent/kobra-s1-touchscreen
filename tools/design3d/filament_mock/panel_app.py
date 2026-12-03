"""Physical LVGL application runner with measurements and verified capture requests."""
import json
import os
from pathlib import Path
from time import perf_counter_ns
import zlib

import main
import moon
from check_widget import kib
from r4_fixture import install


ROOT = Path(os.environ['KOBRA_CAPTURE_DIR'])
REQUEST = ROOT / 'frame.request'
RESPONSE = ROOT / 'frame.response'


def run():
    install(main, moon, panel=True)
    main.App.backlight = lambda self, value: None
    original_render = main.App.render
    original_build = main.App.scr_filament
    metrics = {'builds': []}

    def build(app):
        start = perf_counter_ns()
        original_build(app)
        app._fil_build_ms = (perf_counter_ns() - start) / 1e6

    def render(app):
        start = perf_counter_ns()
        held_ace = app.filament_ace
        warm = held_ace is not None and held_ace.image is not None
        original_render(app)
        if app.view == ('browse', 'filament'):
            metrics['builds'].append({'warm': warm, 'screen_ms': app._fil_build_ms,
                                      'render_ms': (perf_counter_ns() - start) / 1e6,
                                      'rss_kib': kib()})
            (ROOT / 'app-metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')

    main.App.scr_filament = build
    main.App.render = render
    Path(os.environ['KOBRA_PID_PATH']).write_text(str(os.getpid()))
    app = main.App()

    def capture(timer):
        if not REQUEST.exists():
            return
        want = json.loads(REQUEST.read_text())
        view = '/'.join(app.view)
        # The poll thread can publish new telemetry before LVGL rebuilds this view.
        if app.view_sig != app.sig(*app.view):
            return
        busy = app.moon.busy.get('filament')
        ace = app.filament_ace
        image_visible = (ace is not None and ace.image is not None and
                         not ace.image.has_flag(main.lv.OBJ_FLAG.HIDDEN))
        gates = app.gates()
        row = {'view': view, 'slot': app.sel_slot + 1, 'busy': busy, 'active': app.active_gate(),
               'print_state': app.pstate(), 'loaded': [g['ok'] for g in gates],
               'colours': [g['c'] if g['ok'] else None for g in gates], 'hero': image_visible,
               'rss_kib': kib()}
        if any(row[key] != value for key, value in want['expect'].items()):
            return
        REQUEST.unlink()
        if want['name']:
            main.lv._lvgl.lv_refr_now(main.lv.ffi.NULL)
            with open('/dev/fb0', 'rb') as fb:
                raw = fb.read(800 * 480 * 4)
            assert len(raw) == 800 * 480 * 4
            (ROOT / (want['name'] + '.raw.z')).write_bytes(zlib.compress(raw, 1))
        pending = RESPONSE.with_suffix('.next')
        pending.write_text(json.dumps(row))
        pending.replace(RESPONSE)

    main.lv.timer_create(capture, 80, None)
    app.run()


if __name__ == '__main__':
    run()
