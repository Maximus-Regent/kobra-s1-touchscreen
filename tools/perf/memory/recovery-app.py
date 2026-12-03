"""Install host display stand-ins around the actual application entrypoint."""
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time

from nice_host_display import use_headless_display


def install(namespace):
    app_type = namespace['App']
    root = Path(os.environ['KOBRA_RECOVERY_ROOT'])
    module = SimpleNamespace(**namespace)
    use_headless_display(module)
    namespace['ICONS'] = module.ICONS
    app_type.backlight = app_type.reset_touch_axes = app_type.keep_stock_paused = lambda *_: None
    import moon

    moon.CACHE = str(root / 'cache')
    moon.GCODES = str(root / 'gcodes')
    moon.Moon._read_net = lambda _: None
    original = app_type.startup_frame

    def startup(self, event):
        first = not self.first_frame_rendered
        result = original(self, event)
        if first and self.first_frame_rendered:
            record = dict(pid=os.getpid(), view=list(self.view), frame=time.monotonic(),
                          boot_stage=os.environ.get('KOBRA_BOOT_STAGE'),
                          oom_score_adj=int(Path('/proc/self/oom_score_adj').read_text()),
                          oom_score=int(Path('/proc/self/oom_score').read_text()))
            with (root / 'visible.jsonl').open('a') as log:
                print(json.dumps(record), file=log)
        return result

    app_type.startup_frame = startup
