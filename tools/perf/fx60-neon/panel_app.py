"""Bench-only instrumentation around the real baseline and candidate entry points."""
from pathlib import Path
from time import monotonic_ns, process_time_ns
import os
import signal

import main
import moon
from fbdev_180 import DisplayPipeline
from fx60 import emit
from fx_event_loop import InputEvents

RUNTIME = Path('/tmp/fx60-neon')
if os.environ.get('KOBRA_FX60_FIXTURE') == '1':
    moon.GCODES = str(Path(__file__).with_name('fixture-gcodes'))


class BenchApp(main.App):
    def __init__(self):
        self.pending_frame = None
        self.awaiting = None
        self.ready = False
        super().__init__()
        motion = getattr(self, 'motion', None)
        self.pipeline = motion.pipeline if motion is not None else DisplayPipeline(main.lv, self.disp, 800, 480)
        if self.pipeline.scanout is None:
            raise RuntimeError('KMS required for both arms')
        if motion is None:
            if not hasattr(self, 'input_events'):
                self.input_events = InputEvents(main.lv, self.touch)
            wait = self.pipeline.scanout.device.wait

            def measured_wait():
                present = wait()
                if self.awaiting:
                    tab, start, cpu = self.awaiting
                    self.awaiting = None
                    emit('baseline_frame', tab=tab, start=start, end=monotonic_ns(), vblank=present,
                         cpu=process_time_ns() - cpu)
                return present

            self.pipeline.scanout.device.wait = measured_wait
        self.disp.add_event_cb(self.frame, main.lv.EVENT_CODE.REFR_READY, None)
        emit('app', pid=os.getpid(), effect=os.environ.get('KOBRA_FX60'),
             lvgl=main.lv.__file__, retained=hasattr(self, 'screens'),
             loaded=getattr(self, 'motion', None) is not None)

    def frame(self, _event):
        if not self.ready and self.view == ('browse', 'home'):
            self.ready = True
            (RUNTIME / 'app.ready').touch()
        if self.pending_frame:
            self.awaiting, self.pending_frame = self.pending_frame, None

    def _down(self):
        when = monotonic_ns()
        super()._down()
        emit('down', at=when, returned=monotonic_ns())

    def nav(self, tab, **kwargs):
        started = monotonic_ns()
        cpu = process_time_ns()
        if getattr(self, 'motion', None) is None:
            self.pending_frame = (tab, started, cpu)
        emit('nav', tab=tab, at=started)
        super().nav(tab, **kwargs)
        emit('nav_return', tab=tab, at=monotonic_ns(), active=bool(getattr(self, 'motion', None) and self.motion.active))

    def keep_stock_paused(self):
        # The session watches process identity and verifies the existing pause.
        pass

    def run(self):
        if getattr(self, 'motion', None) is not None:
            return super().run()
        while True:
            self.input_events.wait(main.lv.timer_handler(), self.pipeline)


if __name__ == '__main__':
    def finish(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, finish)
    signal.signal(signal.SIGINT, finish)
    (RUNTIME / 'app.pid').write_text(str(os.getpid()))
    app = BenchApp()
    try:
        app.run()
    finally:
        motion = getattr(app, 'motion', None)
        if motion is not None:
            motion.close()
        else:
            app.pipeline.close()
