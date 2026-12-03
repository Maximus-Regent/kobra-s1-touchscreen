"""Verify paired page coordinates and thumbnail sample points with host LVGL."""
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import subprocess
import sys
import threading

from PIL import Image


integ = Path(__file__).resolve().parent
evidence = integ / 'evidence/panel-l8'
stage = Path((evidence / 'STAGE').read_text().strip())
sys.path.insert(0, str(stage / 'tools'))
import exercise
import panel_l8 as runner
import panel_l8_fixture as fixture


output = evidence / 'host-render'
output.mkdir(exist_ok=True)
fixture.CONFIG = output / 'fake.json'
runner.config(fixture.CONFIG, dict(status=exercise.STATUS, metrics=True))
sim = (integ.parent / 'design/host/sim.py').read_text()
sim = sim.replace("moon.GCODES = H + '/gcodes'", "moon.GCODES = os.environ['KOBRA_INTEG_FIXTURE_GCODES']")
sim = sim.replace('app = M.App()', '''from types import SimpleNamespace
M.App.create_pointer = lambda self: SimpleNamespace(indev=fake_evdev(None, None),
                                                    reports=SimpleNamespace(queue=[]))
M.App.create_display_pipeline = lambda self: None
M.ICONS = os.environ['KOBRA_HOST_ICONS']
app = M.App()''')
sim = sim.replace('        lv.timer_handler()\n', '''        lv.timer_handler()
        if hasattr(app, 'ui_wake') and app.ui_wake.wait(None, None, 0):
            app.ui_wake.drain()
            app.request_update()
''')
script = output / 'sim.py'
script.write_text(sim)
with ThreadingHTTPServer(('127.0.0.1', 0), fixture.Handler) as proxy:
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    try:
        for source in ('ready', 'l8'):
            run = output / source
            run.mkdir(exist_ok=True)
            x, y = runner.PAGE[source == 'l8', 1]
            route = run / 'files.txt'
            route.write_text(f'wait 1.5\ntap 52 205\nwait 2.5\nshot page1\ntap {x} {y}\nwait 2.5\nshot page2\n')
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', KOBRA_LVGL_STOCK='1',
                       KOBRA_MOONRAKER=f'http://127.0.0.1:{proxy.server_port}',
                       KOBRA_LOG_PATH=str(run / 'app.log'), KOBRA_INTEG_FIXTURE_GCODES=str(stage / 'gcodes'),
                       KOBRA_HOST_ICONS=str(integ.parent / 'design/assets/src-fonts/MaterialIcons-Regular.ttf'))
            with (run / 'log').open('w') as log:
                subprocess.run([sys.executable, '-B', script, route, run, stage / source], env=env,
                               stdout=log, stderr=subprocess.STDOUT, check=True, timeout=25)
            pages = []
            for page in ('page1', 'page2'):
                image = Image.open(run / f'{page}.png')
                samples = [image.getpixel((799 - offset // 4 % 800, 479 - offset // 3200))
                           for offset in runner.thumbs(source == 'l8')]
                if any(max(pixel) <= 90 for pixel in samples):
                    raise RuntimeError(f'{source} {page} lacks six thumbnail observations: {samples}')
                pages.append(samples)
            assert pages[0] != pages[1], (source, pages)
            print(f'{source}: six visible thumbnail sample points on each of two distinct pages')
    finally:
        proxy.shutdown()
