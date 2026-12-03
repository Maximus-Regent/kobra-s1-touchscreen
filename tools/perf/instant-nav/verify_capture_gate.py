"""Replay real hero and ACE draws and queued evdev contacts against the idle gate."""
import os
from pathlib import Path
import sys
import time
from unittest import TestCase
from unittest.mock import patch


def verify_capture_gate(app, ui, lv):
    workspace = Path(__file__).resolve().parents[3]
    design = workspace / 'scratch/design3d/integ3d'
    sys.path[:0] = [str(design / 'home'), str(design / 'fil')]
    from ace_widget import AceWidget
    from hero3d import Hero3D
    from queued_pointer import QueuedPointer

    # Execute the actual replay touch encoder without its CLI entry point.
    source = workspace / 'scratch/review/pipeline/rp.py'
    probe = {}
    exec(compile(source.read_text().rsplit('\nmain()', 1)[0], str(source), 'exec'), probe)
    snapshots = app.snapshots
    home = app.screens[ui.BROWSE_VIEWS['home']]
    filament = app.screens[ui.BROWSE_VIEWS['filament']]
    captures, hidden = [], []
    render, refresh = snapshots.renderer.render, app.refresh_hidden
    clock = [time.monotonic() + 100]

    def record_capture(*args):
        captures.append(clock[0])
        return render(*args)

    def record_hidden(now):
        hidden.append(now)
        return refresh(now)

    def dirty():
        key = ui.BROWSE_VIEWS['settings']
        snapshots.entries[key].dirty = True
        snapshots.cursor = ui.BROWSE_TABS.index(key)

    def blocked(label):
        before = len(captures), len(hidden)
        app.tick()
        assert (len(captures), len(hidden)) == before, label

    def capture_after_gap():
        before = len(captures)
        app.tick()
        assert len(captures) == before + 1, (clock, app.idle_work_deadline(), bool(ui.MOTION.tracks),
                                             app.touching(), app.current.snapshot_busy(), app.toast_obj)

    def raw_tap(writer, x=49, y=126):
        probe['touch'](writer, x, y, True, 42)
        probe['touch'](writer, x, y, False, 0)

    original_pointer, original_touch = app.pointer, app.touch
    reader, writer = os.pipe()
    pointer = QueuedPointer(lv, app.disp, ui.W, ui.H, app.wake_on_press,
                            path=f'/proc/self/fd/{reader}', grab=False)
    try:
        app.pointer, app.touch = pointer, pointer.indev
        app.observes_reports, pointer.on_report = True, app.observe_report
        ui.widget_event(app.touch, lambda _: app._down(), lv.EVENT_CODE.PRESSED)
        ui.widget_event(app.touch, lambda _: app._up(), lv.EVENT_CODE.RELEASED)
        snapshots.renderer.render, app.refresh_hidden = record_capture, record_hidden
        with os.fdopen(writer, 'wb', buffering=0) as transport, patch.object(time, 'monotonic', side_effect=lambda: clock[0]):
            app.last_k3 = clock[0]
            app.nav('home', rail=True)
            app.finish_contact(None)
            if hasattr(home, 'wake_deadline'):
                app.last_touch, app.last_flush_at = clock[0] - 5, clock[0]
                app._state = app.st()
                try:
                    with patch.object(time, 'time', return_value=1764694800):
                        for files, view, priority, expected in ((.23, .35, .41, .23), (.39, .24, .42, .24),
                                                                (.45, .36, .25, .25), (.8, .9, 1., .6)):
                            home.wake_deadline = lambda: clock[0] + view
                            app.moon.priority_until = clock[0] + priority
                            with patch.object(app.files_thumbs, 'retry_deadline', return_value=clock[0] + files):
                                assert app.next_update(clock[0]) == clock[0] + expected
                finally:
                    app._state = home.wake_deadline = None
                    app.moon.priority_until = 0.0
                print('Files retry, active-view wake, priority and idle-gate deadlines all take their turn as the minimum')

            assets = workspace / 'project/model3d/device/kobra_printer'
            with patch.dict(os.environ, {'KOBRA_HERO_DIR': str(assets)}):
                hero = Hero3D(workspace, app.disp, app.touch, lambda: app.moon.light,
                              lambda: lv.screen_active()._pointer == home.root._pointer, app.guard,
                              cache_dir=Path(__file__).with_name('build') / 'host-hero-cache',
                              widget_event=ui.widget_event, delete_widgets=ui.delete_widgets)
            assert hero.attach(home.root, 104, 52)
            hero.image.move_foreground()
            home.snapshot_busy = lambda: hero.boot_frozen or hero.phase != 'idle' or hero.timer is not None
            hero._animate('return', 0, 1, start=9)
            dirty()
            app.last_touch, app.last_flush_at = clock[0] - 5, clock[0] - 5
            blocked('active Hero3D return did not gate hidden work')
            clock[0] += .5
            hero._step(hero.timer)
            assert hero.phase == 'return' and app.last_flush_at == clock[0]
            blocked('hero frame was followed by hidden work')
            clock[0] += .55
            hero._step(hero.timer)
            assert hero.phase == 'idle' and app.last_flush_at == clock[0]
            clock[0] += .59
            blocked('last hero flush must delay work for 600 ms')
            clock[0] += .02
            capture_after_gap()
            print('Hero return: zero captures and zero hidden jobs before the 600 ms flush gap')

            # The kernel-level injected tap takes the exact evdev/LVGL path.
            probe['touch'](transport, 49, 126, True, 42)
            clock[0] += .45
            dirty()
            blocked('readable evdev must win before its reports are decoded')
            assert app.idle_input_ready and not app.touching()
            app.idle_input_ready = False
            app.touch.read()
            assert app.last_touch == clock[0] and app.touching()
            clock[0] += .07
            probe['touch'](transport, 49, 126, False, 0)
            app.touch.read()
            app.finish_contact(None)
            assert app.last_touch == clock[0] and app.view == filament.key and not app.touching()
            blocked('injected release did not reset the two-second gate')

            colours = (0xf2f2ee, 0x9ea6b4, 0x212721, None)
            ace = AceWidget(filament.root, 104, 72, design / 'fil/assets/ace', widget_event=ui.widget_event,
                            delete_widgets=ui.delete_widgets)
            filament.snapshot_busy = lambda: ace.pending
            assert ace.set_state(colours, 1, 0xffffff)
            lv.refr_now(app.disp)
            clock[0] += .35
            ui.MOTION.step(None)
            lv.refr_now(app.disp)
            clock[0] += 1.64
            blocked('two-second input gap ended too early')
            clock[0] += .02
            assert ace.set_state(colours, 2, 0xffffff, defer=True)
            blocked('active ACE composite did not gate hidden work')
            assert ace.present_pending(flush_input=True)
            lv.refr_now(app.disp)
            assert ace._timer is None and app.last_flush_at == clock[0]
            scanout = app.display_pipeline.scanout
            clock[0] += .08
            scanout.last_scanout_at = clock[0]
            clock[0] += .59
            blocked('scanout later than LVGL flush did not extend the gate')
            clock[0] += .02
            capture_after_gap()
            print('ACE deferred composite: zero captures and zero hidden jobs inside touch, busy and scanout gates')

            # A touch arriving during preparation cancels the native render.
            prepare = app.prepare_snapshot

            def prepare_with_input(screen):
                prepare(screen)
                clock[0] += .08
                raw_tap(transport, y=46)

            def consume_contact():
                assert app.idle_input_ready
                app.idle_input_ready = False
                with TestCase().assertLogs('ui', 'WARNING') as warnings:
                    app.touch.read()
                app.touch.read()
                app.finish_contact(None)
                assert any('instant-nav slow capture=' in line and 'capture_ms=80.0' in line
                           for line in warnings.output), warnings.output

            dirty()
            clock[0] += 2.1
            with patch.object(app, 'prepare_snapshot', side_effect=prepare_with_input):
                blocked('input arriving during preparation reached the native renderer')
            consume_contact()
            assert app.view == home.key and app.last_touch == clock[0]
            print('Input during an 80 ms preparation skipped the draw and emitted a collision warning')
            hero.suspend()

            # Model arrival during the synchronous LVGL draw. Only this draw
            # can finish before evdev is serviced. No second idle job runs.
            lv.refr_now(app.disp)
            clock[0] += 2.1
            ui.MOTION.step(None)
            dirty()

            def render_with_input(*args):
                record_capture(*args)
                clock[0] += .08
                raw_tap(transport)

            before = len(hidden)
            with patch.object(snapshots.renderer, 'render', side_effect=render_with_input):
                capture_after_gap()
            assert len(hidden) == before
            consume_contact()
            assert app.view == filament.key and app.last_touch == clock[0]
            print('Input during the native draw was next to dispatch; no other idle job ran')
    finally:
        pointer.close()
        os.close(reader)
        app.pointer, app.touch = original_pointer, original_touch
        snapshots.renderer.render, app.refresh_hidden = render, refresh
