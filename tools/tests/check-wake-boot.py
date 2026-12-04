#!/usr/bin/env python3
"""Exercise warm start and dim/wake using the host LVGL and simulated KMS."""

import argparse
import os
from pathlib import Path
import runpy
from select import select
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace


FIXTURE = runpy.run_path(str(Path(__file__).with_name('check-growth-deadline.py')))
READY = FIXTURE['READY']
CASES = ('warm', 'touch', 'done', 'error', 'runout', 'fallback')


def until(condition, step, timeout=2):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, 'timed out'
        step()
        time.sleep(.002)


def run(base, case, work, status_delay):
    FIXTURE['stage_app'](work, base)
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_INSTANT_NAV='0', KOBRA_ADAPTIVE_RAM='0',
                      KOBRA_HERO_TINT_WORKER='0', KOBRA_PROFILE_STARTUP='1', KOBRA_PROFILE_WAKE='1',
                      KOBRA_MOONRAKER='http://127.0.0.1:1', KOBRA_CACHE=str(work / 'cache'),
                      KOBRA_ICON_FMT='A8', KOBRA_DIM_AFTER='180')
    fixture_entered = time.monotonic()
    main, moon, lv = FIXTURE['host_lvgl'](work)
    import ui_motion
    from queued_pointer import INPUT_EVENT, QueuedPointer
    from ui_priority import Foreground

    Foreground.set_nice = lambda *_: None
    FIXTURE['fake_kms'](work, bytes(main.W * main.H * 4))
    fbdev = lv.linux_fbdev_create
    tick_ms = time.monotonic_ns() // 1_000_000
    if case != 'warm':
        # Drive LVGL and its PWM easing from the same clock. Time spent on
        # font and asset reads between input steps must not consume the ramp.
        ui_motion.time = SimpleNamespace(monotonic=lambda: tick_ms / 1000)

    def display():
        if case == 'warm':
            lv.tick_set_cb(lambda: (time.monotonic_ns() // 1_000_000) & 0xffffffff)
        else:
            lv.tick_set_cb(lambda: tick_ms & 0xffffffff)
        return fbdev()

    lv.linux_fbdev_create = display
    rx, tx = os.pipe()

    def pointer(app):
        device = QueuedPointer(lv, app.disp, main.W, main.H, app.wake_on_press,
                               path=f'/proc/self/fd/{rx}', grab=False)
        device.monotonic_reports = True
        return device

    class FixtureMoon(moon.Moon):
        def _subscribe(self):
            time.sleep(status_delay)
            self._publish_state(READY.copy())

        def quiet(self, *_args):
            pass

        _refresh_loop = _job_loop = _meta_loop = quiet

    brightness = []
    main.Moon = FixtureMoon
    main.App.create_pointer = pointer
    main.App.backlight = lambda _app, level: brightness.append((level, time.monotonic()))
    main.backlight_can_ramp = lambda: case != 'fallback'
    app = main.App()
    assert app.view == main.BROWSE_VIEWS['home'] and app.first_frame_rendered
    assert app.display_pipeline.drm_fd is not None
    assert app.moon._background.is_set()
    assert brightness[-1][0] == 255
    app.tick()

    def input_queued():
        return app.pointer.reports.queue or select([rx], [], [], 0)[0]

    def input_step():
        nonlocal tick_ms
        tick_ms += ui_motion.BACKLIGHT_STEP_MS
        lv.timer_handler()
        app.display_pipeline.present(wait_all=True)
        if not app.press_frame_pending() and input_queued():
            app.read_touch()

    def input_report(down, tracking, timestamp=None):
        us = time.monotonic_ns() // 1000 if timestamp is None else timestamp
        sec, micros = divmod(us, 1_000_000)
        events = [(3, 0x2f, 0), (3, 0x39, tracking if down else -1)]
        if down:
            events += [(3, 0x35, 46), (3, 0x36, 126)]
        events += [(1, 0x14a, int(down)), (0, 0, 0)]
        packet = b''.join(INPUT_EVENT.pack(sec, micros, *event) for event in events)
        assert os.write(tx, packet) == len(packet)
        until(lambda: not input_queued() and not app.press_frame_pending(), input_step)

    if case == 'warm':
        until(lambda: app.moon.state.get('online'), input_step)
        if hasattr(app, 'service_display_wake'):
            app.update_priority()
            assert app.ui_priority.mode == 'idle' and app.ui_priority.level == 0
            assert app.printmode.lean, 'scheduler change enabled speculative work'
        first_press_at = time.monotonic()
        input_report(True, 1)
        input_report(False, 1)
        assert app.view == main.BROWSE_VIEWS['filament'], 'first warm tap missed'
        print(f'host fixture entered {fixture_entered:.6f}; first press {first_press_at:.6f}; '
              f'first tap dispatched {time.monotonic():.6f}')
        if hasattr(app, 'service_display_wake'):
            for snapshot, activity in ((dict(READY, stale=True), 'unknown'),
                                       (dict(READY, print_stats={'state': 'printing'}), 'print')):
                app.moon._publish_state(snapshot)
                app.update_priority()
                assert app.ui_priority.mode == activity and app.ui_priority.level == app.ui_priority.base
                assert app.printmode.lean_requested()
    else:
        if case in ('done', 'runout'):
            state = 'printing' if case == 'done' else 'paused'
            app.moon._publish_state({**READY, 'print_stats': {'state': state, 'filename': 'fixture.gcode'}})
            app.tick()
            assert app.view[0] == 'print'

        brightness.clear()
        app.last_touch -= main.DIM_AFTER
        app.tick()
        assert app.dimmed
        until(lambda: brightness and brightness[-1][0] == main.DIM_LEVEL, input_step)
        down_levels = [level for level, _ in brightness]
        assert down_levels == sorted(set(down_levels), reverse=True)
        if case == 'fallback':
            assert down_levels == [main.DIM_LEVEL]
            app.display_pipeline.close()
        else:
            assert len(down_levels) >= 5, down_levels

        brightness.clear()
        original, presented = app.present_current_frame, []

        def present(**kwargs):
            outcome = original(**kwargs)
            presented.append((app.view[0], app.display_pipeline.drm_fd))
            return outcome

        app.present_current_frame = present
        if case in ('touch', 'fallback'):
            input_report(True, 1)  # Hold over a real Filament button through the wake frame.
            queued_before_frame = time.monotonic_ns() // 1000
        else:
            state = {
                'done': {'state': 'complete', 'filename': 'fixture.gcode'},
                'error': {'state': 'error', 'message': 'fixture error'},
                'runout': {'state': 'paused', 'message': 'Slot 1 ran out', 'filename': 'fixture.gcode'},
            }[case]
            app.moon._publish_state({**READY, 'print_stats': state})
            app.tick()
        assert app._wake_pending and not brightness
        if case == 'touch':
            cancelled = []
            app.snapshots = SimpleNamespace(transition=object(), cancel=lambda: cancelled.append(True))
            app.service_display_wake()
            assert cancelled and app._wake_pending and not presented and not brightness
            app.snapshots = None
        def wake_step():
            app.display_pipeline.present(wait_all=True)
            app.service_display_wake()

        until(lambda: not app._wake_pending, wake_step)
        assert not app._wake_pending and presented
        if case != 'fallback':
            assert len(brightness) == 1 and main.DIM_LEVEL < brightness[0][0] < 255, brightness
        expected = {'done': 'done', 'error': 'error', 'runout': 'print'}.get(case, 'browse')
        assert presented[0][0] == expected, presented

        if case in ('touch', 'fallback'):
            input_report(False, 1)
            input_report(True, 2, queued_before_frame)
            input_report(False, 2)
            assert app.view == main.BROWSE_VIEWS['home'], 'wake or pre-frame contact activated a button'
            input_report(True, 3)
            assert app.touch_pressed(), 'fresh press was blocked during the light ramp'
            until(lambda: brightness and brightness[-1][0] == 255, input_step)
            input_report(False, 3)
            assert app.view == main.BROWSE_VIEWS['filament'], 'first fresh contact missed'

        until(lambda: brightness and brightness[-1][0] == 255, input_step)
        up_levels = [level for level, _ in brightness]
        assert up_levels == sorted(set(up_levels))
        assert (len(up_levels) >= 4 if case != 'fallback' else up_levels == [255]), up_levels
        assert all(main.DIM_LEVEL <= level <= 255 for level in down_levels + up_levels)
        print(f'{case}: dim {down_levels}; wake {up_levels}', flush=True)
        if case == 'touch':
            app.dim()
            until(lambda: brightness[-1][0] == main.DIM_LEVEL, input_step)
            before = len(presented)
            app.wake()
            app.snapshots = SimpleNamespace(transition=object(), cancel=lambda: None)
            app.wake_deadline = time.monotonic() - 1
            app.service_display_wake()
            assert not app._wake_pending and len(presented) == before
            assert brightness[-1][0] == main.DIM_LEVEL, 'expired guard advanced the first write'
            app.snapshots = None
            until(lambda: brightness[-1][0] == 255, input_step)

    app.display_pipeline.close()
    app.pointer.close()
    os.close(rx)
    os.close(tx)
    log = (work / 'app.log').read_text()
    assert 'Traceback' not in log, log
    for line in log.splitlines():
        if '[startup ' in line or '[wake]' in line:
            print(line)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=(*CASES, 'all'))
    parser.add_argument('--app', type=Path, default=Path(__file__).resolve().parents[2] / 'app')
    parser.add_argument('--status-delay', type=float, default=0)
    args = parser.parse_args()
    if args.case == 'all':
        for name in CASES:
            subprocess.run([sys.executable, '-B', __file__, name, '--app', str(args.app),
                            '--status-delay', str(args.status_delay)], check=True)
    else:
        with tempfile.TemporaryDirectory(prefix='kobra-wake-test-') as work:
            run(args.app.resolve(), args.case, Path(work), args.status_delay)
