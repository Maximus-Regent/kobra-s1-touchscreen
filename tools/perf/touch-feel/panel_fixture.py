"""Isolated app adapter for paired panel runs with the same inert controls."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys


RUN = Path('/tmp/touch-feel')
app_dir = Path(sys.argv[1]).resolve()
assert app_dir.is_relative_to('/useremain/tmp/touch-feel')
assert os.environ['KOBRA_MOONRAKER'] == 'http://127.0.0.1:7199'
assert Path('/tmp/panel.lock/owner').read_text().split()[0] == 'touch-feel'
spec = importlib.util.spec_from_file_location('touch_feel_ui', app_dir / 'main.py')
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
lv = ui.lv
ui.App.keep_stock_paused = lambda *_: None
sys.modules['moon'].GCODES = str(RUN / 'catalog')
sys.modules['moon'].CACHE = '/useremain/tmp/touch-feel/cache'


def stop_action(*_):
    raise RuntimeError('Hardware action disabled in touch fixture')


ui.App.reboot = ui.App.to_stock = ui.App.delete_file = stop_action
if hasattr(ui, 'stop_requested'):
    signal.signal(signal.SIGTERM, ui.stop_requested)
else:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))


if not hasattr(ui, 'QueuedPointer'):
    def grab(_):
        handles = [int(p.name) for p in Path('/proc/self/fd').iterdir()
                   if p.is_symlink() and os.path.realpath(p) == '/dev/input/event0']
        assert len(handles) == 1, handles
        fcntl.ioctl(handles[0], 0x40044590, 1)

    lv.evdev_grab_device = grab


(RUN / 'app.pid').write_text(str(os.getpid()))
app = ui.App()
clicks = []
app.open_start = clicks.append
probe = ui.box(lv.layer_top(), 405, 14, 100, 48, bg=ui.S)
ui.tap(probe, lambda: None, ui.S2)


def requests(_):
    path = RUN / 'request'
    ready = RUN / 'ready'
    if not ready.is_file():
        if app.view != ('browse', 'files') or len(app.moon.files) != 12:
            return
        pipeline = getattr(app, 'display_pipeline', None)
        lv.refr_now(app.disp)
        if pipeline is not None:
            pipeline.present()
        pending = RUN / 'ready.tmp'
        pending.write_text(pipeline.mode if pipeline is not None else 'fbdev')
        pending.replace(ready)
    if not path.is_file():
        return
    command, value = path.read_text().split()
    path.unlink()
    if command == 'page':
        app.files_page = int(value)
        app.render()
        clicks.clear()
    temp = RUN / 'reply.tmp'
    temp.write_text(json.dumps([app.files_page, len(clicks), app.view]))
    temp.replace(RUN / 'reply')


lv.timer_create(requests, 50, None)
app.run()
