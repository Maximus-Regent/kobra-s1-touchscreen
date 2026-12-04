#!/usr/bin/env python3
"""Exercise the growth timer while a 3MF validation occupies the thumbnail worker."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch


APP = Path(__file__).resolve().parents[2] / 'app'
sys.path[:0] = [os.environ['KOBRA_HOST_LVGL'], str(APP)]

import main
from thumb_cache import ThumbnailCache
from ui_events import GROWTH_READY, WAKE, WakePipe


def run():
    cache = ThumbnailCache(Mock())
    cache.decoder = object()
    started, finish = Event(), Event()
    pipe = WakePipe()
    active_at_wake = []

    def notify_growth():
        active_at_wake.append(cache.decode_active())
        pipe.notify(GROWTH_READY)

    def validate(decoder):
        assert decoder is cache.decoder and cache.decode_active()
        started.set()
        assert finish.wait(5)
        return 1, 1

    timer = Mock()
    app = SimpleNamespace(
        growth_pending=True, dimmed=False, modal_open=lambda: False, _wake_pending=False,
        memory_budget=SimpleNamespace(level=0, growth_blocked_at=None),
        printmode=SimpleNamespace(lean_requested=lambda: False), display_pipeline=None,
        touching=lambda: False, idle_input_pending=lambda: False, first_frame_rendered=True,
        snapshots=None, last_touch=0, idle_work_again=0, prebuild_views=(), prebuild_at=0,
        view=main.BROWSE_VIEWS['files'], growth_timer=timer, ui_wake=pipe, tint_child_running=lambda: False,
        files_thumbs=SimpleNamespace(pump=Mock(), retry_deadline=lambda: float('inf')),
        update_deadline=float('inf'), request_update=Mock(), st=lambda: {},
        rail_cache_ready=lambda: True, growth_rail_remaining=0, growth_files_ready=True,
        warm_rich_previews=Mock(),
    )
    app.schedule_growth = lambda: main.App.schedule_growth(app)
    cache.notify_growth = notify_growth
    try:
        with (ThreadPoolExecutor(max_workers=1) as metadata,
              patch.object(main, '_thumb_cache', cache),
              patch.object(main, 'MOTION', SimpleNamespace(tracks=()))):
            validation = metadata.submit(cache.validate_plate, validate)
            try:
                assert started.wait(5)
                main.App.service_growth(app, timer)
                timer.pause.assert_called_once()
                timer.resume.assert_not_called()
                app.warm_rich_previews.assert_not_called()
                assert app.growth_pending
            finally:
                finish.set()
            assert validation.result(timeout=5) == (1, 1)
            pipe.notify(WAKE)  # The normal wake for an explicit metadata request.
            main.App.handle_wake(app)
            assert timer.resume.called, 'plate validation left the growth timer paused'
            assert active_at_wake == [False], 'growth woke before plate accounting cleared'
            main.App.service_growth(app, timer)
            app.warm_rich_previews.assert_called_once()
    finally:
        if cache.worker is not None:
            cache.worker.shutdown()
        os.close(pipe.fd)
        os.close(pipe.write_fd)
    print('plate completion wakes parked growth and resumes preview warm-up without input')


if __name__ == '__main__':
    run()
