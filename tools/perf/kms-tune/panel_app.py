"""Run the staged app with in-memory timing for the KMS flush callback."""
import json
import os
from pathlib import Path
import signal
import sys
import time

if __name__ == '__main__':
    print(f'panel runner entered pid={os.getpid()} cwd={os.getcwd()} nice={os.getpriority(os.PRIO_PROCESS, 0)}',
          flush=True)

import main
from kms_display import Display, Scanout


ROOT = Path('/tmp/kms-tune')
write = Scanout.write
flush_cpu = []
confirmed_flips = 0


def timed_write(self, *args, **kwargs):
    started = time.thread_time_ns()
    try:
        return write(self, *args, **kwargs)
    finally:
        flush_cpu.append((time.monotonic_ns(), time.thread_time_ns() - started))


def observe_flip(method):
    def measured(self):
        global confirmed_flips
        result = method(self)
        if result is not None:
            confirmed_flips += 1
            if confirmed_flips == 1:
                print('first KMS completion observed', flush=True)
        return result
    return measured


class PanelApp(main.App):
    _tick_reported = False

    def keep_stock_paused(self):
        pass

    def backlight(self, value):
        pass

    def tick(self):
        # Preserve both Idle contracts, as the integration panel runner does.
        deadline = super().tick()
        if not self._tick_reported:
            self._tick_reported = True
            print('first UI update completed', flush=True)
        return deadline

    def startup_frame(self, event):
        previous = confirmed_flips
        super().startup_frame(event)
        home = self.view == ('browse', 'home') and self.failed_view is None
        if home and confirmed_flips > previous and not (ROOT / 'ready').exists():
            (ROOT / 'ready').write_text(str(os.getpid()))
            print('Home KMS completion confirmed', flush=True)


def run(log):
    assert os.environ['KOBRA_MOONRAKER'] == 'http://127.0.0.1:7199'
    print('panel app imports complete', flush=True)
    Scanout.write = timed_write
    Display.wait = observe_flip(Display.wait)
    if hasattr(Display, 'drain_events'):
        Display.drain_events = observe_flip(Display.drain_events)
    signal.signal(signal.SIGTERM, main.stop_requested)
    (ROOT / 'app.pid').write_text(str(os.getpid()))
    try:
        PanelApp().run()
    finally:
        Path(log).write_text(json.dumps(flush_cpu))


if __name__ == '__main__':
    run(sys.argv[1])
