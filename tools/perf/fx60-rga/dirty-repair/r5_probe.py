"""Host-only timing and release profile hooks for the frozen-layer comparison."""
import cProfile
import json
import os
import pstats
import time
from functools import wraps


def instrument(main, kms):
    if os.environ.get('FX_R5_PROFILE') != '1':
        return

    def wrap(owner, name, *, profile=False):
        original = getattr(owner, name)

        @wraps(original)
        def measured(self, *args, **kwargs):
            app = self if isinstance(self, main.App) else active[0]
            if app is None or getattr(app, 'rail_target', None) is None:
                return original(self, *args, **kwargs)
            tab = app.rail_target[1]
            start, cpu = time.monotonic_ns(), time.thread_time_ns()
            profiler = cProfile.Profile() if profile else None
            try:
                if profile:
                    active[0] = app
                    measurements.clear()
                    return profiler.runcall(original, self, *args, **kwargs)
                return original(self, *args, **kwargs)
            finally:
                doc = dict(event='r5-profile', phase=name, tab=tab, start_ns=start,
                           wall_ms=(time.monotonic_ns()-start)/1e6, cpu_ms=(time.thread_time_ns()-cpu)/1e6)
                if profile:
                    stats = pstats.Stats(profiler).stats
                    ordered = sorted(stats.items(), key=lambda item: item[1][3], reverse=True)
                    doc['top_wall'] = [(os.path.basename(path), line, fn, raw[1], round(raw[2]*1000, 3),
                                        round(raw[3]*1000, 3))
                                       for i, ((path, line, fn), raw) in enumerate(ordered)
                                       if i < 40 or fn in ('home_status', 'retain_hero', 'update_hero',
                                                           'set_display_status', '_present_display', 'set_color',
                                                           'thread_counters', 'read_text')]
                    active[0] = None
                    for measurement in measurements:
                        print(json.dumps(measurement))
                    print(json.dumps(doc), flush=True)
                else:
                    measurements.append(doc)

        setattr(owner, name, measured)

    active = [None]
    measurements = []
    wrap(main.App, 'finish_contact', profile=True)
    for name in ('commit_view', 'rail_destination', 'prepare_rail_snapshot'):
        wrap(main.App, name)
    wrap(kms.Scanout, 'start_transition')
    if hasattr(kms, 'SlideTrace'):
        wrap(kms.SlideTrace, '__init__')
