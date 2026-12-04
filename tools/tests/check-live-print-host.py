#!/usr/bin/env python3
"""Verify Print telemetry pacing, fallback refresh and late metadata on host LVGL."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch


class Clock:
    ms = 100_000

    def monotonic(self):
        return self.ms / 1000

    def monotonic_ns(self):
        return self.ms * 1_000_000


def run(base, work, clock):
    helpers = runpy.run_path(str(Path(__file__).with_name('check-growth-deadline.py')))
    helpers['stage_app'](work, base)
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_HERO_INTRO='0',
                      KOBRA_INSTANT_NAV='0', KOBRA_PRINTMODE='1', KOBRA_ADAPTIVE_RAM='1', KOBRA_TAB='home',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1')
    main, moon, lv = helpers['host_lvgl'](work)
    import memory_budget as policy
    from ui_motion import LinearFill
    from printmode import LIVE_PERIOD
    from ui_priority import Foreground
    Foreground.set_nice = lambda *_: None
    main.clock = lambda *_: '12:00 PM'
    main.App.create_display_pipeline = lambda _: None
    fbdev = lv.linux_fbdev_create

    def display():
        lv.tick_set_cb(lambda: clock.ms)
        return fbdev()

    lv.linux_fbdev_create = display
    headroom = 96 * 1024
    policy.available_kib = lambda: headroom
    policy.rss_kib = lambda: 32 * 1024
    policy.psi_avg10 = lambda: 0
    policy.MemoryBudget.start = lambda *_: None  # Sample synchronously at each pressure change.

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.state = self.last_online = {
                **helpers['READY'], 'idle_timeout': {'state': 'Printing'},
                'print_stats': {'state': 'printing', 'filename': 'fixture.gcode', 'print_duration': 10,
                                'info': {'current_layer': 0, 'total_layer': 80}},
                'virtual_sdcard': {'progress': 0}, 'extruder': {'temperature': 140, 'target': 260},
            }

        def quiet(self, *_):
            pass

        _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

    def pointer(app):
        device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
        device.set_display(app.disp)
        return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

    wells = []
    thumb_box = main.thumb_box

    def record_print_well(parent, x, y, width, height, metadata, **style):
        well = thumb_box(parent, x, y, width, height, metadata, **style)
        if (width, height) == (256, 136):
            wells.append(well)
        return well

    main.thumb_box = record_print_well
    main.Moon = FixtureMoon
    main.App.create_pointer = pointer
    app = main.App()

    def pump(ms):
        deadline = clock.ms + ms
        while True:
            app.handle_wake()
            lv.timer_handler()
            if clock.ms == deadline:
                return
            clock.ms = min(clock.ms + 4, deadline)

    pump(800)
    assert app.view == main.VIEWS['print'] and app.printmode.lean
    assert app.memory_budget.level == 0 and not app.glyph_warmup.shed_for_pressure
    budget = app.memory_budget
    headroom = policy.HARD_KIB - 1
    budget.sample(time.monotonic())
    app.handle_wake(main.MEMORY_CHANGED)
    assert app.view == main.VIEWS['print'] and app.printmode.lean
    assert budget.level == policy.HARD_SHED and app.memory_pressure
    assert app.glyph_warmup.shed_for_pressure and app.glyph_warmup.jobs is None
    headroom = 96 * 1024
    budget.sample(budget.sample_at)
    app.handle_wake(main.MEMORY_CHANGED)
    assert budget.level == 0 and not app.memory_pressure
    assert not app.glyph_warmup.shed_for_pressure and app.glyph_warmup.jobs is not None
    assert app.glyph_warmup_at(time.monotonic()) == float('inf')
    assert app.glyph_idle.deadline.at is None
    print('PASS Print glyphs: hard pressure sheds the cache, recovery defers warm-up during Print')
    assert app.cache['layers'] == 'Nozzle heat-up' and app.cache['pct'] == 53
    app.scr.update_layout()
    marker = next(obj for i in range(app.scr.get_child_count())
                  if (obj := app.scr.get_child(i)).get_width() == 4 and obj.get_y() == 340)
    assert marker.get_height() == 16 and not marker.has_flag(lv.OBJ_FLAG.CLICKABLE)
    assert not marker.has_flag(lv.OBJ_FLAG.HIDDEN)
    painted = []

    def readout_painted(_):
        # Count actual flushes by refresh start, independent of rendering time.
        painted.append((app.printmode.live_at - LIVE_PERIOD, app.cache['tb_n']))

    main.widget_event(app.disp, readout_painted, lv.EVENT_CODE.FLUSH_FINISH)
    for i in range(1, 13):
        state = app.moon.state
        app.moon._publish_state(dict(state, extruder={'temperature': 140 + i * .9, 'target': 260}))
        pump(250)
    pump(500)
    assert 5 <= len(painted) <= 7, painted
    assert all(c[0] - a[0] >= 2 * LIVE_PERIOD - 1e-9 for a, c in zip(painted, painted[2:])), painted
    assert painted[-1][1] == 151, painted  # Latest sample must reach the screen even after the ramp stops.
    print(f'PASS Print ramp: {len(painted)} painted readings for 12 samples, capped at 2/s')

    widths = []
    set_width = LinearFill.set_width

    def record_width(fill, width):
        widths.append(width)
        return set_width(fill, width)

    LinearFill.set_width = record_width
    state = app.moon.state
    app.moon._publish_state(dict(state, extruder={'temperature': 259, 'target': 260}))
    pump(800)
    assert app.print_phase() == (True, None), 'The fixture must still be leveling after heating ends'
    assert widths == [0], widths  # Snap from the heater ratio to zero print progress.
    assert marker.has_flag(lv.OBJ_FLAG.HIDDEN)
    assert app.cache['layers'] == (0, 80) and app.cache['pct'] == 0
    print('PASS Print warm-up bar: one write when heating ends during leveling')

    app.request_update()
    pump(0)
    assert app.update_deadline == time.monotonic() + 5, app.update_deadline
    assert app.cur['duration'] == 10
    state = app.moon.state
    app.moon._publish_state(dict(state, print_stats=dict(state['print_stats'], print_duration=11)))
    assert app.ui_wake.drain() == b'', 'The duration is still in the same telemetry bucket'
    assert app.cur['duration'] == 10
    pump(4999)
    assert app.cur['duration'] == 10, 'A suppressed reading must wait for the fallback deadline'
    pump(1)
    assert app.cur['duration'] == 11, 'The fallback should consume the latest raw duration'
    print('PASS Print fallback: a suppressed reading reaches the UI within the five-second interval')

    pending = wells[-1]
    if hasattr(main, 'draw_preview'):
        labels = [child for index in range(pending.get_child_count())
                  if isinstance(child := pending.get_child(index), lv.label)
                  and not child.has_flag(lv.OBJ_FLAG.HIDDEN)]
        assert [label.get_text() for label in labels] == ['Loading preview\u2026']
    else:
        assert pending.get_child_count() == 0, 'Loading should show an empty well'
    name = app.cur_file()
    app.moon._meta[name] = {'_revision': (name, 0, 0), 'time': 1750}
    app.moon.meta_ver += 1
    app.moon.notify()
    pump(700)
    well = wells[-1]
    placeholder = well.get_child(0)
    assert placeholder is not None and not placeholder.has_flag(lv.OBJ_FLAG.HIDDEN)
    label = placeholder.get_child(1)
    assert lv.ffi.string(lv._lvgl.lv_label_get_text(label._pointer)) == b'No preview'
    assert all(well.get_child(index).has_flag(lv.OBJ_FLAG.HIDDEN)
               for index in range(1, well.get_child_count())), 'The real preview must be hidden'
    print('PASS Print thumbnail: late metadata without a preview reveals the placeholder')

    def publish(progress, layer, status='printing'):
        state = app.moon.state
        stats = dict(state['print_stats'], state=status, info={'current_layer': layer, 'total_layer': 80})
        app.moon._publish_state(dict(state, print_stats=stats, virtual_sdcard={'progress': progress}))
        pump(650)

    publish(.9999, 79)
    assert app.cache['pct'] == 99 and not marker.has_flag(lv.OBJ_FLAG.HIDDEN)
    assert app.cache['run_sub'].startswith('Time left')
    publish(1.0, 80)
    assert app.view == main.VIEWS['print'] and app.cache['pct'] == 100
    assert app.cache['run_sub'] == 'Waiting for completion'
    assert widths[-1] == 768 and marker.has_flag(lv.OBJ_FLAG.HIDDEN)
    publish(1.0, 80, 'complete')
    assert app.view == main.VIEWS['done']
    print('PASS Print completion: 99% stays active, 100% fills the bar and waits for the terminal state')
    assert 'Traceback' not in (work / 'app.log').read_text()


if __name__ == '__main__':
    if not os.environ.get('KOBRA_HOST_LVGL'):
        sys.exit('Set KOBRA_HOST_LVGL to the host LVGL binding directory')
    base = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / 'app'
    clock = Clock()
    # Keep the minute boundary out of the fallback check and advance both
    # Python and LVGL on the same clock, independent of host rendering time.
    with (tempfile.TemporaryDirectory() as scratch,
          patch.multiple(time, monotonic=clock.monotonic, monotonic_ns=clock.monotonic_ns, time=lambda: 12_000)):
        run(base, Path(scratch), clock)
