"""Launch the isolated app and record DRM completion events for rp.py."""
import json
import os
from pathlib import Path
import signal

import main
import moon
from kms_display import Display


RUNTIME = Path('/tmp/instant-nav')
pending = {}
queue, wait = Display.queue, Display.wait
bench_app = None


def measured_queue(self, fb_id):
    queue(self, fb_id)
    pending[self.fd] = fb_id


def measured_wait(self):
    timestamp = wait(self)
    print(json.dumps((timestamp, pending.pop(self.fd))), flush=True)
    if getattr(bench_app, 'view', None) == ('browse', 'home') and not (RUNTIME / 'ready').exists():
        (RUNTIME / 'ready').touch()
    return timestamp


def stop(signum, _frame):
    raise SystemExit(128 + signum)


class PanelApp(main.App):
    def __init__(self):
        global bench_app
        bench_app = self
        super().__init__()

    def keep_stock_paused(self):
        pass


assert os.environ['KOBRA_MOONRAKER'] == 'http://127.0.0.1:7199'
moon.GCODES = str(Path(__file__).resolve().parents[1] / 'fixture-gcodes')
signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
clock = main.clock
main.clock = lambda _=None: clock(1764694800)
Display.queue = measured_queue
Display.wait = measured_wait
(RUNTIME / 'app.pid').write_text(str(os.getpid()))
app = PanelApp()
pipeline = getattr(app, 'display_pipeline', getattr(app, 'pipeline', None))
if os.environ.get('KOBRA_BASELINE') != '1' and (pipeline is None or pipeline.scanout is None):
    raise SystemExit('KMS required for the paired run')
app.run()
