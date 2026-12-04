#!/usr/bin/env python3
"""Replay timestamped evdev swipes against the real App and host LVGL.

Use KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-scroll.py.
Pass --baseline APP_DIR to measure the old behavior with the same fixture.
"""
import argparse
import os
from pathlib import Path
import runpy
from statistics import median
import sys
import tempfile
import time
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
FIXTURE = runpy.run_path(str(HERE / 'check-growth-deadline.py'))
TRACES = runpy.run_path(str(HERE.parent / 'perf/touch-feel/traces.py'))['traces']


def check_model():
    from touch_gesture import Contact
    from ui_motion import EDGE_TRAVEL_PX, PAGE_JITTER_PX, rubber_band

    for interval in (4, 8, 13):
        contact = Contact(300, 100, 0, 'files')
        for ms in range(interval, 52, interval):
            contact.move(300 - ms, 100 + ms // 12, ms * 1000)
        vx, vy = contact.velocity(contact.us + 2000)
        assert abs(vx + 1000) < 1 and 50 < vy < 110, (vx, vy)
        assert contact.release(contact.us + 2000)[:2] == ('fling', 1)
        assert abs(contact.visual_offset(True, 672) - (contact.x - contact.x0)) <= PAGE_JITTER_PX
        assert -EDGE_TRAVEL_PX < contact.visual_offset(False, 672) < 0
        assert contact.release(contact.us + 90_000)[:2] == ('drag', 0)
    assert 0 < rubber_band(40) < rubber_band(100) < EDGE_TRAVEL_PX
    assert rubber_band(-100) == -rubber_band(100)
    print('Synthetic velocity, projection, stale release and rubber-band checks passed')


def run(base, work, baseline, shots):
    os.environ.update(KOBRA_PRINTMODE='0', KOBRA_ADAPTIVE_RAM='0', KOBRA_LVGL_STOCK='1',
                      KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0', KOBRA_TAB='files',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1')
    FIXTURE['stage_app'](work, base)
    if not baseline:
        snapshots = runpy.run_path(str(HERE / 'check-surface-motion.py'))
        snapshots['stage_snapshot'](work, HERE.parents[1])
    sys.path.insert(0, os.environ['KOBRA_HOST_LVGL'])
    import lvgl as lv

    original_rotation = lv.display.set_rotation
    ui, moon, lv = FIXTURE['host_lvgl'](work)
    lv.display.set_rotation = original_rotation
    from queued_pointer import INPUT_EVENT, QueuedPointer
    import ui_motion
    from ui_priority import Foreground

    class Clock:
        ms = 100_000

        def monotonic(self):
            return self.ms / 1000

        def monotonic_ns(self):
            return self.ms * 1_000_000

        def __getattr__(self, name):
            return getattr(time, name)

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.state = self.last_online = dict(FIXTURE['READY'])
            self.files = [{'path': f'{i}.gcode', 'modified': i} for i in range(12)]
            self.files_ready = True
            self.commands = []

        def quiet(self, *_args):
            pass

        _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

        def prefetch_settled(self, _revisions):
            # This fixture has no preview sources. Keep the wells settled
            # while the test compares drag and landing frames byte for byte.
            return True

        def send(self, kind, **fields):
            if kind != 'versions':
                self.commands.append((kind, fields))

    clock = ui.time = ui_motion.time = Clock()
    ui.Moon = FixtureMoon
    Foreground.set_nice = lambda *_: None
    read_fd, write_fd = os.pipe()
    ui.App.create_pointer = lambda app: QueuedPointer(
        lv, app.disp, 800, 480, app.wake_on_press, path=f'/proc/self/fd/{read_fd}', grab=False)
    FIXTURE['fake_kms'](work, bytes(800 * 480 * 4))
    app = ui.App()
    if not baseline:
        check_model()
    errors = []
    sys.unraisablehook = lambda error: errors.append(error.exc_value)
    pressed = False
    tracking = 0

    def complete_flips():
        # No display event loop runs here. Complete queued flips as vblank does,
        # so the press-frame fence releases buffered reports.
        pipeline = app.display_pipeline
        scanout = pipeline.scanout if pipeline is not None else None
        if scanout is not None and scanout._pending is not None:
            scanout.wait_idle()

    def advance(ms):
        for _ in range(ms):
            clock.ms += 1
            lv.tick_inc(1)
            lv.timer_handler()
            complete_flips()

    def report(x, y, down=True, *, dispatch=True):
        nonlocal pressed, tracking
        events = [(3, 0x2f, 0), (3, 0x35, 800 - x), (3, 0x36, 480 - y)]
        if down != pressed:
            tracking += int(down)
            events += [(3, 0x39, tracking if down else -1), (1, 0x14a, int(down))]
        events.append((0, 0, 0))
        seconds, ms = divmod(clock.ms, 1000)
        raw = b''.join(INPUT_EVENT.pack(seconds, ms * 1000, *event) for event in events)
        assert os.write(write_fd, raw) == len(raw)
        pressed = down
        if dispatch:
            app.touch.read()
            lv.timer_handler()

    def framebuffer():
        pipeline = app.display_pipeline
        pipeline.present(wait_all=True)
        pipeline.scanout._mirror_front()
        return pipeline.mapping[:]

    def shot(name):
        if shots is None:
            return
        from PIL import Image

        image = Image.frombytes('RGB', (800, 480), framebuffer(), 'raw', 'BGRX')
        image = image.transpose(Image.Transpose.ROTATE_180)
        name = ('base-' if baseline else 'scroll-') + name
        image.save(shots / (name + '.png'))
        image.resize((3200, 1920), Image.Resampling.NEAREST).save(shots / (name + '-4x.png'))

    def crop(x, y, width, height):
        pixels = framebuffer()
        start = (480 - y - height) * 3200 + (800 - x - width) * 4
        return b''.join(pixels[i:i + width * 4] for i in range(start, start + height * 3200, 3200))

    advance(50)
    app.nav('files')
    advance(50)
    assert app.view == ('browse', 'files'), app.view
    shot('files')
    clicks = []
    app.open_start = clicks.append
    page = app.current
    if not baseline:
        app.clear_files_preview(page)
        app.files_turn(1)
        app.tick()
        assert app.files_page == 1 and page.files_preview is None
        assert [tile.file_path for tile in page.files_tiles] == [f'{i}.gcode' for i in range(6, 12)]
        advance(50)
        incoming = page.files_preview
        assert incoming is not None and not page.files_preview_dirty
        pixels = incoming.file_pixels
        assert app.files_title_layouts.bytes > 0
        app.files_turn(-1)
        assert app.files_page == 0 and page.files_grid is incoming and incoming.file_pixels is pixels
        advance(50)
        tile = page.files_tiles[0]
        original_title = tile.name.get_text()
        files = app.moon.files
        app.moon.files = [*files, {'path': 'duplicate/0.gcode', 'modified': 0}]
        app.moon.files_ver += 1
        app.render()
        assert page.files_tiles[0] is tile and tile.name.get_text() != original_title
        app.moon.files = files
        app.moon.files_ver += 1
        app.render()
        assert tile.name.get_text() == original_title
        advance(50)
    frames = []
    damage = []

    def painted(_):
        offset = page.files_drag_x
        if not frames or offset != frames[-1][1]:
            frames.append((clock.ms, offset))

    ui.widget_event(app.disp, painted, lv.EVENT_CODE.REFR_READY)
    def flushed(event):
        rect = lv.ffi.cast('lv_area_t *', event.get_param())[0]
        damage.append((rect.x1, rect.y1, rect.x2, rect.y2))

    ui.widget_event(app.disp, flushed, lv.EVENT_CODE.FLUSH_START)
    errors_px, rates, settle_ms, settle_samples = [], [], [], []
    for phase in range(6):
        app.files_page = 0
        app.render()
        advance(20 + phase)
        frames.clear()
        report(550, 196)
        start = clock.ms
        events = []
        for displacement in range(5, 151, 5):
            advance(10)
            events.append((clock.ms, -displacement))
            if displacement == 35:
                damage.clear()
            report(550 - displacement, 196)
        end = clock.ms
        advance(15)
        if not baseline:
            assert damage and all(x1 >= 120 and y1 >= 128 and x2 < 784 and y2 < 464
                                  for x1, y1, x2, y2 in damage), damage
        if phase == 0:
            shot('files-drag')
        visible = [(t, offset) for t, offset in frames if start < t <= end and offset]
        errors_px.extend(abs(offset - [target for sent, target in events if sent <= t][-1]) for t, offset in visible)
        rates.append(len(visible) / ((end - start) / 1000))
        # Same rejected vertical endpoint in both arms, with a visible offset to settle.
        report(400, 320, False)
        released = clock.ms
        advance(550)
        assert page.files_drag_x == 0 and not clicks
        settle_ms.append(max((t - released for t, _ in frames if t >= released), default=0))
        settle_samples.append([min((f for f in frames if f[0] >= released + ms), default=(0, 0))[1]
                               for ms in (0, 40, 80, 160, 220)])

    def spread(samples):
        return f'{median(samples):.1f} [{min(samples):.1f}, {max(samples):.1f}]'

    print(f'Drag tracking error, px median [range]: {spread(errors_px)}')
    print(f'Changed host frames/s: {spread(rates)}')
    print(f'Release through last changed host frame, ms: {spread(settle_ms)}')
    print(f'Settle offset near 0/40/80/160/220 ms: {settle_samples[0]} px')

    accidental = flings = fling_count = 0
    for seed in range(6):
        for trace in TRACES(seed):
            app.files_page = trace.page
            app.render()
            advance(35)
            clicks.clear()
            previous = 0
            for ms, x, y in trace.samples:
                advance(ms - previous)
                report(x, y)
                previous = ms
            advance(trace.release_ms - previous)
            report(x, y, False)
            advance(550)
            if trace.kind != 'tap':
                accidental += len(clicks)
            if 'short' in trace.name and trace.kind == 'fling':
                fling_count += 1
                flings += int(app.files_page == trace.target)
            if not baseline:
                assert (app.files_page, len(clicks), page.files_drag_x) == (
                    trace.target, int(trace.kind == 'tap'), 0), trace
    print(f'Files: {flings}/{fling_count} short flings, {accidental}/60 accidental opens')
    if not baseline:
        from ui_motion import PAGE_JITTER_PX

        # The same 10 ms report interval as the panel replay, with a 1 px step.
        # After axis lock, successive frames must follow even sub-band steps.
        app.files_page = 0
        app.clear_files_preview(page)
        app.files_cache_lean = True
        app.files_thumbs._memory_gate = 'admitted'
        # Hold the simulated lean profile until this phase ends. The real
        # idle tick otherwise restores growth based on the host's memory.
        with patch.object(app, 'set_files_cache_lean'):
            app.render()
            advance(40)
            assert page.files_preview is None
        # Idle admission can reopen after the last Files data refresh.
        app.files_cache_lean = False
        app.tick()
        preview = page.files_preview
        assert preview is not None and page.files_preview_delta == 1
        if app.surfaces.take:
            assert page.files_grid.file_pixels is not None and preview.file_pixels is not None
        settled = crop(120, 128, 664, 336)
        report(550, 196)
        for distance in range(1, 41):
            advance(10)
            report(550 - distance, 196)
            if distance >= 16:
                assert frames[-1] == (clock.ms, PAGE_JITTER_PX - distance), frames[-5:]
        if app.surfaces.take:
            from files_motion import set_grid_image

            assert not page.files_grid.file_image.has_flag(lv.OBJ_FLAG.HIDDEN)
            cached = crop(120, 128, 664, 336)
            for grid in (page.files_grid, page.files_preview):
                set_grid_image(app, grid, False)
            advance(14)
            assert crop(120, 128, 664, 336) == cached
        report(510, 196, False)
        advance(320)
        assert page.files_drag_x == 0 and page.files_preview is preview and not clicks
        assert crop(120, 128, 664, 336) == settled
        app.clear_files_preview(page)
        assert page.files_grid.file_pixels is None and preview.file_pixels is None
        assert page.files_preview is None

        original_files = app.moon.files
        for during_settle in (False, True):
            app.tick()
            advance(40)
            assert [tile.file_path for tile in page.files_preview_tiles] == [
                f'{i}.gcode' for i in range(6, 12)]
            report(550, 196)
            advance(10)
            report(520, 196)
            if during_settle:
                report(520, 196, False)
                advance(40)
                assert page.files_drag_x and page.files_drag_surface._pointer in ui.MOTION.tracks
            app.moon.files = [{'path': 'new.gcode', 'modified': 12}, *original_files]
            app.moon.files_ver += 1
            app.tick()
            if not during_settle:
                report(520, 196, False)
                advance(40)
                app.tick()
            advance(320)
            assert app.files_page == 0 and page.files_drag_x == 0 and not clicks
            assert [tile.file_path for tile in page.files_preview_tiles] == [
                f'{i}.gcode' for i in range(5, 11)], during_settle
            app.moon.files = original_files
            app.moon.files_ver += 1

        for direction in (1, -1):
            original = int(direction < 0)
            app.files_page = original
            app.render()
            advance(40)
            origin = 730 if direction > 0 else 130
            report(origin, 196)
            for distance in range(10, 601, 10):
                advance(10)
                report(origin - direction * distance, 196)
                if distance in (300, 600):
                    advance(14)
                    assert page.files_drag_x == -direction * (distance - PAGE_JITTER_PX)
                    assert page.files_preview_delta == direction
                    pixels = crop(120, 180, 664, 1)
                    assert sum(bool(pixels[i:i + 3].strip(b'\0')) for i in range(0, len(pixels), 4)) > 620
                    shot(f'files-{direction}-drag{distance}')
            before = crop(120, 128, 664, 336)
            outgoing, incoming = page.files_grid, page.files_preview
            report(origin - direction * 600, 196, False)
            assert app.files_page == original + direction
            assert page.files_grid is incoming and page.files_preview is outgoing
            assert page.files_drag_x == direction * (page.files_pitch - 600 + PAGE_JITTER_PX)
            assert crop(120, 128, 664, 336) == before
            shot(f'files-{direction}-release0')
            advance(52)
            shot(f'files-{direction}-release52')
            if direction == 1:
                from memory_budget import LEAN_SHED, MemoryBudget, register_asset_caches

                budget = app.memory_budget = MemoryBudget(lambda: True)
                try:
                    register_asset_caches(app, ui._thumb_cache, home=('browse', 'home'), files=page.key)
                    assert budget.shed_caches(LEAN_SHED)[0] is False
                    assert page.files_preview is outgoing
                    assert app.files_title_layouts.bytes > 0
                finally:
                    app.memory_budget = None
            advance(240)
            assert page.files_drag_x == 0 and page.files_preview is outgoing
            if direction == 1:
                assert budget.shed_caches(LEAN_SHED)[0] is True
                assert page.files_preview is None
                assert not hasattr(app, 'files_title_layouts')
                assert not hasattr(app, 'files_directory_index')
            shot(f'files-{direction}-settled')
        assert not clicks

        # Small reversals on a noisy drag move the grid, then a held finger
        # with the same noise envelope produces no changed offset or flush.
        report(620, 196)
        noise = (0, 2, -1, -2, 1)
        for index, step in enumerate(range(8, 161, 8)):
            advance(10)
            report(620 - step + noise[index % len(noise)], 196)
        # Let the follower reach the outermost edge of this noise envelope.
        advance(10)
        report(458, 196)
        advance(50)
        held = page.files_drag_x
        assert abs(held + 160) <= 4
        frames.clear()
        damage.clear()
        for jitter in noise * 6:
            advance(10)
            report(460 + jitter, 196)
        advance(14)
        assert page.files_drag_x == held and not damage, (held, frames, damage)
        report(460, 196, False)
        advance(30)
        report(450, 196)
        caught_at = page.files_drag_x
        advance(30)
        assert caught_at and page.files_drag_x == caught_at and not clicks
        report(450, 196, False)
        advance(320)
        assert page.files_drag_x == 0 and not clicks
        report(450, 196)
        report(450, 196, False)
        advance(40)
        assert len(clicks) == 1
        print('Files 600 px drags, pixel-continuous release, stationary jitter and settle catch passed')

        for tab in ('settings', 'controls'):
            app.nav(tab)
            advance(40)
            scroll = app.current.list_scroll
            footer = crop(120, 352, 664, 24) if tab == 'settings' else None
            report(687, 200)
            advance(20)
            report(687, 262)
            advance(14)
            assert 0 < scroll.position < 32, (tab, scroll.position)
            if footer is not None:
                assert crop(120, 352, 664, 24) == footer
                shot('settings-pull')
            report(687, 262, False)
            advance(260)
            assert scroll.position == 0 and not app.moon.commands, (tab, scroll.position, app.moon.commands)
            shot(tab)

        app.ctl_tab = 'move'
        app.render()
        advance(40)
        scroll = app.current.list_scroll
        assert scroll.content is not None and scroll.axis == 'y'
        height = scroll.span
        scroll.resize(ui.MOTION, height + 220)
        report(170, 200)  # Start on Home all, which must never run during a drag.
        for y in (190, 180, 170, 160, 150):
            advance(10)
            report(170, y)
        advance(10)
        assert scroll.position == -50, scroll.position
        report(170, 150, False)
        advance(290)
        assert -150 <= scroll.position <= -130 and not app.moon.commands, scroll.position

        path = '0.gcode'
        app.open_start = ui.App.open_start.__get__(app)
        app.moon.meta = lambda _path: {'tools': [{'t': 0, 'type': 'PLA', 'color': None}]}
        app.moon.state['mmu'] = {'num_gates': 8, 'gate_color': ['777777'] * 8,
                                 'gate_material': ['PLA'] * 8, 'gate_status': [1] * 8}
        app.open_start(path)
        advance(40)
        app.pick_slot(path, app.plan(path, app.meta(path))[0])
        advance(40)
        strip = app.overlay_scroll
        assert strip.minimum == -536 and strip.position == 0
        assert 10 < strip.span - strip.content.get_child(4).get_x() < 64
        shot('slot-picker-peek')
        report(590, 210)
        for x in range(570, 349, -20):
            advance(10)
            report(x, 210)
        advance(12)
        assert strip.position == -240
        report(350, 210, False)
        advance(80)
        assert strip.position < -240 and not app.overrides
        report(200, 210)  # Catch the moving strip, then release over a slot.
        caught_at = strip.position
        advance(30)
        report(200, 210, False)
        advance(300)
        assert strip.position == caught_at and app.overlay_scroll is strip and not app.overrides
        report(660, 210)
        for x in (590, 490, 390, 290, 190, 104):
            advance(13)
            report(x, 210)
        advance(14)
        assert strip.position < strip.minimum
        report(104, 210, False)
        advance(260)
        assert strip.position == strip.minimum and not app.overrides and not app.moon.commands
        shot('slot-picker-last')
        report(625, 210)
        report(625, 210, False)
        advance(40)
        assert app.overlay is None and app.overrides == {path: {0: 7}}, app.overrides
        app.pick_slot(path, app.plan(path, app.meta(path))[0])
        assert app.overlay_scroll.position == app.overlay_scroll.minimum
        print('Settings and both Controls tabs, moving-strip catch, and extended slot picker passed')
    assert not errors, errors
    if app.display_pipeline is not None:
        app.display_pipeline.close()
    app.pointer.close()
    os.close(read_fd)
    os.close(write_fd)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--shots', type=Path)
    args = parser.parse_args()
    if args.shots is not None:
        args.shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kobra-scroll-') as work:
        run((args.baseline or HERE.parents[1] / 'app').resolve(), Path(work), args.baseline is not None, args.shots)
