"""Run the staged app under bench guards and count each LVGL flush area."""
import csv
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench_app import FAKE_URL, install_guards


def run():
    if os.environ['KOBRA_MOONRAKER'] != FAKE_URL:
        raise SystemExit('expected fake Moonraker')
    runtime = Path(os.environ['KOBRA_APP_PID_PATH']).parent
    output = Path(os.environ['KOBRA_BENCH_RUN'])
    install_guards(runtime, output.parent)
    sys.path.insert(0, str(Path.cwd()))
    import main
    import moon

    gcodes = output / 'gcodes'
    gcodes.mkdir()
    moon.GCODES = str(gcodes)
    moon.CACHE = str(output / 'cache')

    def blocked(*args, **kwargs):
        raise RuntimeError('printer restart refused during the benchmark')

    cls = main.App
    cls.reboot = cls.to_stock = blocked
    cls.keep_stock_paused = cls.backlight = cls.reset_touch_axes = lambda *args: None
    original = cls.show_view

    def show_view(app, view):
        result = original(app, view)
        if view == main.VIEWS['print'] and app.current is app.screens.get(view):
            workers = {str(thread.native_id): thread.name for thread in threading.enumerate()
                       if thread is not threading.main_thread()}
            (output / 'workers.json').write_text(json.dumps(workers))
            (output / 'app.ready').touch()
        return result

    cls.show_view = show_view
    (runtime / 'app.pid').write_text(str(os.getpid()))
    app = cls()
    lv = main.lv
    rows = []

    def flush(event):
        area = lv.ffi.cast('lv_area_t *', event.get_param())
        if area != lv.ffi.NULL:
            rows.append((time.monotonic(), area.x1, area.y1, area.x2, area.y2))

    def dump(*args):
        with (output / 'flush.csv').open('w') as stream:
            csv.writer(stream).writerows(rows)
        (output / 'dump.ready').touch()

    app.disp.add_event_cb(flush, lv.EVENT_CODE.FLUSH_START, None)
    signal.signal(signal.SIGUSR1, dump)
    app.run()


if __name__ == '__main__':
    run()
