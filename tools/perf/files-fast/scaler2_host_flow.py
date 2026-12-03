"""Track real retained-widget and final PARTIAL flush timings for forward paging."""
import json
import gc
import os
import threading
import time

import files_thumb_pixels
from thumb_cache import FILES_PAGE_SIZE
from queued_pointer import INPUT_EVENT


def run(app, lv, decoded, set_observer, state, input_fd, use_input):
    files_thumb_pixels.VENDOR_LIB = os.environ['FILES_HOST_FFMPEG']
    assert files_thumb_pixels.native_scaler().scale is not None
    repeats = int(os.environ.get('FILES_FLOW_REPEATS', '16'))
    dwell = float(os.environ.get('FILES_FLOW_DWELL', '.30'))
    window = app.files_thumbs
    original_load = window._load
    original_refresh = app.refresh_file_tile
    handler = lv.timer_handler
    events, stages, samples, tiles = [], [], [], {}
    frame_pending = None
    case = 0
    trial = 'cold'
    page = 0
    next_action = None
    start = None
    complete = None
    released_ns = None
    timer = None

    class Done(Exception):
        pass

    def note(stage, **detail):
        if start is not None:
            stages.append(dict(case=case, trial=trial, page=page + 1, stage=stage,
                               ns=time.monotonic_ns(), **detail))

    submit = window.cache.submit
    notify = window.cache.notify
    wake_wait = app.ui_wake.wait
    update = app.request_update
    pump = window.pump

    def traced_submit(fn, *args):
        if fn != window._run:
            return submit(fn, *args)

        def run_window(*args):
            note('worker-start')
            fn(*args)
            note('worker-finish')

        note('enqueue', paused=window._paused, retry_at=window._retry_at if window._retry_at != float('inf') else None)
        return submit(run_window, *args)

    def traced_notify():
        note('ready-wake', ready=len(window.ready))
        notify()

    def traced_wait(*args):
        entered = time.monotonic_ns()
        fds = wake_wait(*args)
        if app.ui_wake.fd in fds:
            note('pipe-readable', wait_ms=(time.monotonic_ns() - entered) / 1e6, timeout_ms=args[-1])
        return fds

    def traced_update():
        note('update-timer-ready')
        update()

    def traced_pump():
        note('pump', touching=window.cache.touching(), paused=window._paused,
             pending=window._pending is not None, legacy_pending=window.cache.pending is not None)
        pump()

    def timed(owner, method):
        original = getattr(owner, method)

        def traced(*args, **kwargs):
            wall, cpu = time.monotonic_ns(), time.thread_time_ns()
            try:
                return original(*args, **kwargs)
            finally:
                elapsed = (time.monotonic_ns() - wall) / 1e6
                if elapsed >= 1:
                    note(method, wall_ms=elapsed, cpu_ms=(time.thread_time_ns() - cpu) / 1e6)
        setattr(owner, method, traced)

    gc_start = 0

    def gc_event(phase, info):
        nonlocal gc_start
        now = time.monotonic_ns()
        if phase == 'start':
            gc_start = now
        elif now - gc_start >= 1_000_000:
            note('gc', generation=info['generation'], wall_ms=(now - gc_start) / 1e6)

    def load(key, source, **kwargs):
        start_wall, start_cpu = time.monotonic_ns(), time.thread_time_ns()
        before = len(decoded)
        result = original_load(key, source, **kwargs)
        if result is not None or len(decoded) != before:
            route = 'png-lanczos' if len(decoded) != before else 'flash-xrgb'
            events.append(dict(key=key[0], route=route, visible=kwargs['visible'] is not None,
                               finished=time.monotonic_ns(),
                               cpu_ms=(time.thread_time_ns() - start_cpu) / 1e6,
                               wall_ms=(time.monotonic_ns() - start_wall) / 1e6))
            note('pixels-loaded', key=key[0], route=route)
        return result

    def refresh(tile, key, meta, pixels, *args):
        old_pixels = tile.preview_pixels
        changed = original_refresh(tile, key, meta, pixels, *args)
        tiles[tile] = (tile.file_path, tile.preview_pixels is not None)
        if app.view == ('browse', 'files') and pixels is not None and old_pixels is not pixels:
            note('publish', key=key[0])
        return changed

    def observe():
        nonlocal complete
        if frame_pending is not None and app.view == ('browse', 'files') and complete is None:
            seen = {path for path, ready in tiles.values() if ready}
            if seen == frame_pending:
                complete = time.monotonic_ns()
                note('flush')
                app.ui_wake.notify()

    def schedule(seconds):
        nonlocal next_action, timer
        next_action = time.monotonic() + seconds
        timer = threading.Timer(seconds, app.ui_wake.notify)
        timer.start()

    def open_page():
        nonlocal frame_pending, start, complete, next_action, released_ns, timer
        wanted = app.sorted_files()[page * FILES_PAGE_SIZE:(page + 1) * FILES_PAGE_SIZE]
        frame_pending = {record['path'] for record in wanted}
        next_action = complete = None
        start = time.monotonic_ns()
        note('action')
        released_ns = start
        if use_input:
            x, y = (52, 205) if page == 0 else (748, 93)
            packet = lambda kind, code, value: INPUT_EVENT.pack(0, 0, kind, code, value)
            report = packet(0, 0, 0)
            os.write(input_fd, packet(3, 0x39, 1) + packet(3, 0x35, x + 1)
                     + packet(3, 0x36, y + 1) + report)

            def release():
                nonlocal released_ns
                released_ns = time.monotonic_ns()
                note('tap-release')
                os.write(input_fd, packet(3, 0x39, -1) + report)

            timer = threading.Timer(.055, release)
            timer.start()
        elif page == 0:
            app.nav('files')
        else:
            app.files_turn(1)

    def begin_visit():
        nonlocal page
        assert window._pending is None or window._pending.done(), 'Previous visit did not drain'
        window.ready = {}
        window._attempts.clear()
        window.directory = str(state / f'xrgb-{case}')
        window._disk = None
        app.files_page = page = 0
        open_page()

    def record():
        nonlocal page, start, frame_pending, complete, trial, case
        # Identify the actual route that produced each destination tile since this visit began.
        last_load = {event['key']: event for event in events}
        routes = {}
        for key in sorted(frame_pending):
            event = last_load.get(key)
            assert event is not None
            route = 'resident-' + event['route'] if event['finished'] < released_ns else event['route']
            routes[route] = routes.get(route, 0) + 1
        samples.append(dict(case=case, trial=trial, page=page + 1, ready_ms=(complete - released_ns) / 1e6,
                            routes=routes, start_ns=start, released_ns=released_ns))
        start = frame_pending = complete = None
        if page < 3:
            page += 1
            schedule(dwell)
            return
        app.nav('home')
        hidden_events = len(events)
        if trial == 'cold':
            trial = 'warm'
        else:
            trial = 'cold'
            case += 1
        return hidden_events

    hidden_events = None

    def loop():
        nonlocal hidden_events
        if not samples and start is None and next_action is None:
            if app.view == ('browse', 'home') and len(app.moon.files) == 24:
                assert not events
                schedule(.20)
        elif complete is not None:
            hidden = record()
            if hidden is not None:
                hidden_events = hidden
                schedule(.25)
        elif next_action is not None and time.monotonic() >= next_action:
            if hidden_events is not None:
                assert hidden_events == len(events)
                hidden_events = None
            if case == repeats:
                raise Done
            if app.view[1] == 'home':
                begin_visit()
            else:
                open_page()
        elif start is not None:
            assert time.monotonic_ns() - start < 5_000_000_000, (case, trial, page, frame_pending)
        before = time.monotonic_ns()
        delay = handler()
        elapsed = (time.monotonic_ns() - before) / 1e6
        if elapsed >= 1:
            note('lv-handler', wall_ms=elapsed)
        return delay

    window._load, app.refresh_file_tile = load, refresh
    window.cache.submit, window.cache.notify = traced_submit, traced_notify
    app.ui_wake.wait, app.request_update, window.pump = traced_wait, traced_update, traced_pump
    for name in ('show_view', 'refresh_parts', 'refresh_hidden', 'collect_idle_garbage', 'update_screen'):
        timed(app, name)
    if hasattr(app, 'run_idle_work'):
        timed(app, 'run_idle_work')
    timed(window.cache, '_render')
    gc.callbacks.append(gc_event)
    output = os.environ.get('FILES_PANEL_TRACE_OUT')
    if output:
        from panel_tail_stages import install
        dump = install(app)
    set_observer(observe)
    lv.timer_handler = loop
    try:
        app.run()
    except Done:
        pass
    finally:
        gc.callbacks.remove(gc_event)
        if output:
            dump(output)
        if timer is not None:
            timer.cancel()
    print(json.dumps(dict(dwell_s=dwell, tap=use_input, samples=samples, tiles=events, stages=stages),
                     separators=(',', ':')))
