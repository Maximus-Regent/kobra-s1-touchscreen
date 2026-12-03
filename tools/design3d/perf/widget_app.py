"""Run the assigned app copy with local-only logs and framebuffer refresh markers."""
from contextlib import nullcontext
import os
import importlib
import sys
import time
from pathlib import Path
from threading import Lock


if os.environ.get('KOBRA_MOONRAKER') != 'http://127.0.0.1:7199':
    raise SystemExit('Requires the fake Moonraker endpoint')
stem = os.environ.get('KOBRA_TEST_STEM', 'widget')
results = Path(os.environ['KOBRA_RESULTS'])
module = 'baseline_main' if stem == 'widget-baseline' else 'main'
if stem == 'widget-baseline':
    sys.modules['moon'] = importlib.import_module('baseline_moon')
main = importlib.import_module(module)
import moon
moon.CACHE = str(results.parent / 'thumb-cache')


if stem in ('widget-cache', 'widget-cold', 'widget-tap', 'widget-evidence'):
    paired_cold = stem == 'widget-cold' and 'KOBRA_TEST_COLD_ARM' in os.environ
    use_adapter = paired_cold and os.environ['KOBRA_TEST_COLD_ARM'] == 'integ'
    hero_runtime = importlib.import_module('hero3d_integ' if use_adapter else 'hero3d')
    if use_adapter:
        from widget_lifecycle import widget_event, delete_widgets
    if paired_cold:
        from cold_profile import ColdProfile

    class MeasuredHero(hero_runtime.Hero3D):
        def __init__(self, *args, **kwargs):
            if os.environ.get('KOBRA_TEST_HERO_CACHE'):
                kwargs['cache_dir'] = os.environ['KOBRA_TEST_HERO_CACHE']
            self.cold_profile = ColdProfile(hero_runtime) if paired_cold else None
            if paired_cold:
                args = (*args[:3], lambda: True, *args[4:])
            if use_adapter:
                kwargs.update(widget_event=widget_event, delete_widgets=delete_widgets)
            before = time.perf_counter_ns()
            with self.cold_profile.measure('init') if paired_cold else nullcontext():
                super().__init__(*args, **kwargs)
            self.init_ms = (time.perf_counter_ns() - before) / 1e6
            if paired_cold:
                self.intro_pending = None
            self.first_attach_ms = None
            self.samples_ms = []
            self.parts_ms = []
            self.cached_samples = 0
            self.parts = [0.0, 0.0, 0.0, 0.0]
            self.intro_start = None
            self.intro_end = None
            self.intro_presented = []
            if not paired_cold and self.ok and self.inflater is not None:
                decode = self.inflater.decode

                def timed_decode(size, output, expected=None):
                    start = time.perf_counter_ns()
                    decode(size, output, expected)
                    if expected is None:
                        self.parts[0] += (time.perf_counter_ns() - start) / 1e6

                self.inflater.decode = timed_decode
                for patch, mask in self.layers:
                    if mask is not None:
                        mask.expand_alpha = self._time_part(mask.expand_alpha, 1)
                        mask.load_alpha = self._time_part(mask.load_alpha, 2)
                    if patch is not None:
                        patch.load_patch = self._time_part(patch.load_patch, 3)

        def _time_part(self, fn, index):
            def measure(*args):
                start = time.perf_counter_ns()
                result = fn(*args)
                self.parts[index] += (time.perf_counter_ns() - start) / 1e6
                return result

            return measure

        def attach(self, *args):
            before = time.perf_counter_ns()
            profile_first = paired_cold and self.first_attach_ms is None
            with self.cold_profile.measure('attach') if profile_first else nullcontext():
                attached = super().attach(*args)
            if attached and self.first_attach_ms is None:
                self.first_attach_ms = (time.perf_counter_ns() - before) / 1e6
            return attached

        def set_color(self, color):
            return super().set_color(None if paired_cold else color)

        def _present(self, force=False):
            before = time.perf_counter_ns()
            old = (self.frame, self.variant)
            self.parts[:] = (0.0, 0.0, 0.0, 0.0)
            presented = super()._present(force)
            if presented and old != (self.frame, self.variant) and self.phase in ('intro', 'drag'):
                self.samples_ms.append((time.perf_counter_ns() - before) / 1e6)
                self.parts_ms.append(tuple(self.parts))
                self.cached_samples += self.from_cache
            return presented

        def _animate(self, phase, end, duration, start=None):
            super()._animate(phase, end, duration, start)
            if phase == 'intro':
                self.intro_start = (self.motion[3], time.process_time())

        def _step(self, timer):
            running_intro = self.phase == 'intro'
            super()._step(timer)
            if running_intro and self.motion is None:
                self.intro_end = (time.monotonic(), time.process_time())

    main.Hero3D = MeasuredHero


class PanelApp(main.App):
    def __init__(self):
        Path(os.environ['KOBRA_PID_PATH']).write_text(str(os.getpid()))
        self.frame_lock = Lock()
        self.last_report = None
        self.intro_ticks = []
        self.intro_rebuilds = []
        self.intro_cycles = []
        self.draws_ms = []
        self.draw_started_ns = 0
        self.trace = (results / (stem + '-frames.log')).open('w', buffering=1)
        super().__init__()

    def render(self):
        if self.last_report is None and self.view is None:
            events = main.lv.EVENT_CODE
            self.disp.add_event_cb(self.begin_draw, events.RENDER_START, None)
            self.disp.add_event_cb(self.finish_draw, events.RENDER_READY, None)
            self.disp.add_event_cb(self.report, events.REFR_READY, None)
        intro = getattr(self.turntable, 'phase', 'idle') == 'intro'
        start = time.monotonic()
        super().render()
        if intro:
            self.intro_rebuilds.append((time.monotonic() - start) * 1000)

    def tick(self):
        intro = getattr(self.turntable, 'phase', 'idle') == 'intro'
        start = time.monotonic()
        super().tick()
        if intro:
            self.intro_ticks.append((time.monotonic() - start) * 1000)

    def begin_draw(self, event):
        self.draw_started_ns = time.perf_counter_ns()

    def finish_draw(self, event):
        before = self.last_report
        hero = self.turntable
        if (before and self.view and before[0] == self.view[1] == 'home' and hero is not None
                and getattr(hero, 'phase', None) in ('intro', 'drag') and hero.frame != before[1]):
            self.draws_ms.append((time.perf_counter_ns() - self.draw_started_ns) / 1e6)

    def report(self, event):
        hero = self.turntable
        key = (self.view[1], getattr(hero, 'frame', 0), getattr(hero, 'phase', 'idle'), self.dimmed,
               self.sel_slot, getattr(hero, 'ok', False))
        if key != self.last_report:
            self.last_report = key
            print(time.monotonic_ns(), *key, file=self.trace)
        if (key[0] == 'home' and getattr(hero, 'intro_start', None) is not None and hero.intro_end is None
                and (not hero.intro_presented or hero.intro_presented[-1] != hero.frame)):
            hero.intro_presented.append(hero.frame)

    @property
    def turntable(self):
        hero = getattr(self, 'hero3d', None)
        return hero if hero is not None else getattr(self, 'hero', None)

    def keep_stock_paused(self):
        # The deployed app owns K3SysUi. Leave it as the panel session found it.
        pass

    def backlight(self, value):
        pass

    def run_until(self, done):
        """Pump the production event loop cadence until the test thread completes."""
        last = time.monotonic()
        while not done.is_set():
            now = time.monotonic()
            main.lv.tick_inc(int((now - last) * 1000))
            last = now
            with self.frame_lock:
                hero = self.turntable
                intro = getattr(hero, 'phase', 'idle') == 'intro'
                nxt = main.lv.timer_handler()
                busy = time.monotonic() - now
                if getattr(hero, 'waiting_intro', False):
                    hero.after_refresh(busy, not (self.finger or self.guard()))
                if intro:
                    self.intro_cycles.append(busy * 1000)
            floor = 0.001 if getattr(self.turntable, 'phase', 'idle') != 'idle' else 0.01
            try:
                wait = min(0.05, max(floor, int(nxt) / 1000.0))
            except (TypeError, ValueError, OverflowError):
                wait = 0.03
            done.wait(wait)
