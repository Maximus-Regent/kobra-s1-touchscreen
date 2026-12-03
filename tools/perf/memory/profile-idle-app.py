"""Profile L17.1 through the isolated integration fixture and real UI loop."""
from collections import Counter
import cProfile
from functools import wraps
import json
import os
from pathlib import Path
import runpy
import signal
import sys
from threading import Thread
import time


dry_app, tools, arm = sys.argv[1:]
sys.argv[:] = [dry_app, tools, 'design', 'install']
runpy.run_path(dry_app)
import main
import lvgl as lv
import kms_display
import memory_budget
import panel_design_app as design
import thumb_cache
from instant_nav import RailSnapshots
from ui_events import WakePipe


warm_started = time.monotonic() + int(os.environ.get('PROFILE_IDLE_WARMUP', '20'))
window_seconds = int(os.environ.get('PROFILE_IDLE_SECONDS', '10'))
count, cpu, buckets = Counter(), Counter(), Counter()
profiler = cProfile.Profile(timer=time.thread_time_ns, timeunit=1e-9)


def measure(owner, name, label):
    original = getattr(owner, name)

    @wraps(original)
    def wrapped(*args, **kwargs):
        if time.monotonic() < warm_started:
            return original(*args, **kwargs)
        start = time.thread_time_ns()
        try:
            return original(*args, **kwargs)
        finally:
            count[label] += 1
            cpu[label] += time.thread_time_ns() - start

    setattr(owner, name, wrapped)


for owner, names in (
    (design.DesignApp, ('tick',)),
    (main.App, ('next_update', 'update_screen', 'refresh_parts', 'refresh_labels', 'update_priority',
                'request_files_window', 'warm_rich_previews', 'capture_idle_snapshot', 'refresh_hidden')),
    (RailSnapshots, ('capture_one',)), (memory_budget.MemoryBudget, ('sample', 'can_grow')),
    (thumb_cache.FilesThumbnailWindow, ('pump', '_prepare_window')),
    (thumb_cache.ThumbnailCache, ('prewarm',)),
):
    for name in names:
        measure(owner, name, owner.__name__ + '.' + name)
measure(lv, 'timer_handler', 'lv.timer_handler')
for owner, names in ((memory_budget, ('available_kib', 'rss_kib', 'psi_avg10')), (thumb_cache, ('thumbnail_source',))):
    for name in names:
        measure(owner, name, owner.__name__ + '.' + name)

notify, wait = WakePipe.notify, WakePipe.wait


def note_notify(self, *args):
    if time.monotonic() >= warm_started:
        buckets['notify ' + sys._getframe(1).f_code.co_name] += 1
    return notify(self, *args)


def note_wait(self, pointer, drm, milliseconds):
    ready = wait(self, pointer, drm, milliseconds)
    if time.monotonic() >= warm_started:
        key = 'pipe' if self.fd in ready else 'drm' if drm in ready else 'other' if ready else f'timeout {milliseconds}ms'
        buckets[key] += 1
    return ready


WakePipe.notify, WakePipe.wait = note_notify, note_wait
if arm == 'on-no-preview':
    main.App.warm_rich_previews = lambda self: None
elif arm == 'on-separate-watchdog':
    next_update = main.App.next_update
    sample_budget = memory_budget.MemoryBudget.sample

    def next_screen_update(self, now):
        budget = self.memory_budget
        sample_at = budget.sample_at
        budget.sample_at = float('inf')
        try:
            return next_update(self, now)
        finally:
            budget.sample_at = sample_at

    main.App.next_update = next_screen_update
    memory_budget.MemoryBudget.sample = lambda self, now: None

signal.signal(signal.SIGTERM, main.stop_requested)
app = design.build()
boundaries = []


def sample():
    now = time.monotonic()
    boundaries.append((now, getattr(app.snapshots, 'captures', 0), time.thread_time_ns(), time.process_time_ns()))
    if os.environ.get('PROFILE_IDLE_PSTATS'):
        if len(boundaries) == 1:
            profiler.enable()
        else:
            profiler.disable()


signal.signal(signal.SIGUSR1, lambda *_: sample())


def mark_window():
    time.sleep(max(0, warm_started - time.monotonic()))
    os.kill(os.getpid(), signal.SIGUSR1)
    time.sleep(max(0, warm_started + window_seconds - time.monotonic()))
    os.kill(os.getpid(), signal.SIGUSR1)
    os.kill(os.getpid(), signal.SIGTERM)


if arm == 'on-separate-watchdog':
    def watch_pressure(timer):
        budget = app.memory_budget
        previous_level = budget.level
        sample_budget(budget, time.monotonic())
        timer.set_period(max(1, main.math.ceil(1000 * (budget.sample_at - time.monotonic()))))
        timer.reset()
        if budget.level != previous_level:
            app.request_update()

    watchdog = lv.timer_create(watch_pressure, 500, None)


Thread(target=mark_window, daemon=True).start()
app.run()
if stats_path := os.environ.get('PROFILE_IDLE_PSTATS'):
    profiler.dump_stats(stats_path)
(start, captures, thread_at, process_at), (end, last_captures, thread_end, process_end) = boundaries
print(json.dumps(dict(arm=arm, view=app.view, lean=app.printmode.lean, files=len(app.moon.files),
                      previews=main._thumb_cache.bytes, snapshots=getattr(app.snapshots, 'captures', 0),
                      warm_captures=last_captures - captures, seconds=round(end - start, 3),
                      main_cpu_ms=(thread_end - thread_at) / 1e6,
                      process_cpu_ms=(process_end - process_at) / 1e6,
                      rail_entries=len(app.snapshots.entries) if app.snapshots is not None else 0,
                      growth_pending=getattr(app, 'growth_pending', None),
                      calls=count, cpu_ms={key: round(value / 1e6, 3) for key, value in cpu.items()}, wakeups=buckets)))
