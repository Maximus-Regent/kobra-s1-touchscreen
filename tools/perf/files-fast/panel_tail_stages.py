"""Optional in-memory instrumentation for the panel benchmark's App."""
from collections import deque
from functools import wraps
import json
import math
from pathlib import Path
import time

import lvgl as lv
from main import widget_event
from thumb_cache import files_cache_name


def install(app):
    """Install after App() and call the returned dump(path) once timing has stopped."""
    window = app.files_thumbs
    cache = window.cache
    timeline = deque(maxlen=4096)
    decoded = 0
    files = ('browse', 'files')

    def note(stage, **fields):
        if app.view == files or (app.current is not None and app.current.key == files):
            timeline.append(dict(ns=time.monotonic_ns(), stage=stage, page=app.files_page + 1,
                                 active=app.view == files, **fields))

    def wrap(owner, name, observer):
        original = getattr(owner, name)

        @wraps(original)
        def traced(*args, **kwargs):
            return observer(original, *args, **kwargs)

        setattr(owner, name, traced)

    def decode(original, path, identity=None):
        nonlocal decoded
        if identity is None:
            decoded += 1
        return original(path, identity)

    def load(original, key, source, **kwargs):
        started, cpu = time.monotonic_ns(), time.thread_time_ns()
        before = decoded
        pixels = original(key, source, **kwargs)
        if pixels is not None:
            note('pixels-loaded', tile=files_cache_name(key), route='png' if decoded != before else 'flash',
                 visible=kwargs['visible'] is not None, wall_ns=time.monotonic_ns() - started,
                 cpu_ns=time.thread_time_ns() - cpu)
        return pixels

    def submit(original, fn, *args):
        if fn != window._run:
            return original(fn, *args)

        def run_window():
            note('worker-start')
            fn()
            note('worker-end')

        note('enqueue')
        return original(run_window)

    def pump(original):
        deadline = window.retry_deadline()
        note('pump', pending=window._pending is not None, paused=window._paused,
             touching=cache.touching(), legacy_pending=cache.pending is not None,
             retry_ms=round(1000 * (deadline - time.monotonic()), 2) if math.isfinite(deadline) else None)
        return original()

    def notify(original):
        note('ready-wake', ready=len(window.ready))
        return original()

    def wait(original, *args):
        started = time.monotonic_ns()
        ready = original(*args)
        if app.ui_wake.fd in ready:
            note('pipe-readable', wait_ns=time.monotonic_ns() - started, timeout_ms=args[-1])
        return ready

    def refresh(original, tile, key, meta, pixels, *args):
        previous = tile.preview_pixels
        changed = original(tile, key, meta, pixels, *args)
        if key is not None and pixels is not None and pixels is not previous:
            note('publish', tile=files_cache_name(key))
        return changed

    def ui_work(stage):
        def observe(original, *args, **kwargs):
            started, cpu = time.monotonic_ns(), time.thread_time_ns()
            result = original(*args, **kwargs)
            elapsed = time.monotonic_ns() - started
            if elapsed >= 1_000_000:
                note(stage, wall_ns=elapsed, cpu_ns=time.thread_time_ns() - cpu)
            return result
        return observe

    def turn(original, delta, **kwargs):
        note('page-turn', delta=delta)
        return original(delta, **kwargs)

    def collect_flip(original, *args, **kwargs):
        scanout = original.__self__
        front = scanout._front
        result = original(*args, **kwargs)
        if scanout._front is not front and scanout._front is not None:
            note('scanout', fb=scanout._front.fb_id)
        return result

    if cache.decoder is not None:
        wrap(cache.decoder, 'decode_path', decode)
    wrap(window, '_load', load)
    wrap(window, 'pump', pump)
    wrap(cache, 'submit', submit)
    wrap(cache, 'notify', notify)
    wrap(app.ui_wake, 'wait', wait)
    wrap(app, 'refresh_file_tile', refresh)
    wrap(app, 'files_turn', turn)
    wrap(app, 'refresh_hidden', ui_work('hidden-refresh'))
    wrap(app, 'capture_idle_snapshot', ui_work('capture'))
    wrap(app, 'show_view', ui_work('show-view'))
    widget_event(app.disp, lambda _: note('flush'), lv.EVENT_CODE.REFR_READY)
    display = app.display_pipeline
    if display is not None and display.scanout is not None:
        wrap(display.scanout, 'collect_flip', collect_flip)

    def dump(path):
        Path(path).write_text(''.join(json.dumps(row) + '\n' for row in list(timeline)))

    return dump
