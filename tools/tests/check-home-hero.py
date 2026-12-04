#!/usr/bin/env python3
"""Exercise Home hero colour, dim/wake and print transitions on host LVGL."""

import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

from host_app import host_lvgl, stage_app


CASES = ('colour', 'wake', 'print', 'start', 'start-cancel')
FIXTURES = runpy.run_path(str(Path(__file__).with_name('check-growth-deadline.py')))
READY = FIXTURES['READY']


class HomeFixture:
    def __init__(self, source, work):
        stage_app(work, source)
        os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_HERO_INTRO='0',
                          KOBRA_INSTANT_NAV='0', KOBRA_PRINTMODE='1', KOBRA_ADAPTIVE_RAM='0',
                          KOBRA_TAB='home', KOBRA_CACHE=str(work / 'cache'),
                          KOBRA_MOONRAKER='http://127.0.0.1:1', KOBRA_DIM_AFTER='180')
        self.touch = (0, 0, False)
        main, moon, lv = host_lvgl(work, lambda: self.touch)
        self.main, self.lv = main, lv
        from hero3d import Hero3D
        from printmode import IDLE_CONFIRM_SECONDS
        from ui_priority import Foreground

        Foreground.set_nice = lambda *_: None
        main.App.create_display_pipeline = lambda _: None
        main.available_kib = lambda: 65_536
        self.brightness = []
        main.App.backlight = lambda _, level: self.brightness.append(level)
        main.backlight_can_ramp = lambda: False

        class FixtureMoon(moon.Moon):
            def __init__(self, **kwargs):
                super().__init__(**kwargs)
                self.state = self.last_online = READY

            def quiet(self, *_):
                pass

            _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

        def pointer(app):
            device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
            device.set_display(app.disp)
            device.get_read_timer().pause()
            return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

        main.Moon = FixtureMoon
        main.App.create_pointer = pointer
        self.steps = []
        original_step = Hero3D._step

        def record_step(hero, timer):
            self.steps.append((hero.frame, hero.lean()))
            return original_step(hero, timer)

        Hero3D._step = record_step
        self.app = main.App()
        self.idle_seconds = IDLE_CONFIRM_SECONDS
        self.home_key = main.BROWSE_VIEWS['home']
        assert self.app.view == self.home_key
        self.hero = hero = self.app.active_home_hero()
        assert hero is not None and hero.ok, 'Home must use the decoded hero'
        assert self.app.first_frame_rendered
        self.confirm_idle()
        self.decodes = []
        decode = hero.frames.decode

        def record_decode(key):
            self.decodes.append((key[0], self.app.printmode.lean))
            return decode(key)

        hero.frames.decode = record_decode

    def confirm_idle(self):
        assert self.app.printmode.idle_since is not None
        self.app.printmode.idle_since -= self.idle_seconds

        def rich():
            self.app.tick()
            return not self.app.printmode.lean

        self.until(rich)

    def step(self):
        self.lv.tick_inc(20)
        self.lv.timer_handler()
        time.sleep(.004)

    def until(self, condition):
        deadline = time.monotonic() + 4
        while not condition():
            assert time.monotonic() < deadline, (self.app.view, self.hero.phase, self.hero.shown.key)
            self.step()

    def publish(self, state):
        self.app.moon._publish_state(state)
        self.app.tick()

    def point(self, x, y, down):
        self.touch = (x, y, down)
        self.app.read_touch()

    def drag(self, target, *, frozen=False):
        from hero3d import DEGREES_PER_PIXEL, VELOCITY_WINDOW

        x, y, _, _ = self.main.HOME_HERO_RECT
        x, y = x + 35, y + 130
        offset = round((target - self.hero.frame) * self.hero.assets.step / DEGREES_PER_PIXEL)
        self.lv.refr_now(self.app.disp)
        self.point(x, y, True)
        assert self.hero.pressed != frozen, 'hero accepted a drag while printing' if frozen else 'drag missed hero'
        self.point(x + offset, y, True)
        if not frozen:
            self.until(lambda: self.hero.frame == target)
            time.sleep(VELOCITY_WINDOW + .02)
        self.point(x + offset, y, False)
        if not frozen:
            self.until(lambda: self.hero.timer is None and not self.hero.frames.reading)
            assert self.hero.frame == target

    def menu(self):
        self.lv.refr_now(self.app.disp)
        x, y = self.main.FX + 48, self.main.TOP_Y + self.main.TOP_H // 2
        self.point(x, y, True)
        self.point(x, y, False)
        self.until(lambda: self.app.view == self.home_key)

    def pixels(self, rect):
        x, y, w, h = rect
        framebuffer = self.lv.ffi.buffer(host_lvgl.keep[0])
        stride = self.main.W * 4
        return b''.join(framebuffer[row * stride + x * 4:row * stride + (x + w) * 4]
                        for row in range(y, y + h))


def check_colour(fixture):
    app, hero = fixture.app, fixture.hero
    home = app.current
    hx, hy, _, _ = fixture.main.HOME_HERO_RECT
    _, x, y, w, h, _ = hero.assets.frames[0][1][bool(app.moon.light)][1]
    rect = hx + x, hy + y, w, h

    def update(gate, colours, expected, cache=None):
        fixture.publish({**READY, 'mmu': {'action': 'Idle', 'filament': 'Loaded', 'gate': gate,
                                          'gate_status': [1, 1], 'gate_color': colours}})
        fixture.until(lambda: hero.shown.key[2] == expected and hero.timer is None)
        assert app.current is home and app.active_home_hero() is hero and hero.frame == 0
        assert hero.shown.key[3] == cache and not hero.from_cache
        fixture.lv.refr_now(app.disp)
        return fixture.pixels(rect)

    fixture.lv.refr_now(app.disp)
    empty = fixture.pixels(rect)
    red = update(0, ['ff0000', '0000ff'], 0xff0000)
    blue = update(1, ['ff0000', '0000ff'], 0x0000ff)
    parked = hero.cache_dir / '00ff00'
    parked.mkdir(parents=True)
    # The source marker remains after the on-disk frame is no longer available.
    hero.prepare_tint()
    fixture.until(lambda: hero.assets.identity is not None)
    (parked / 'source').write_text(hero.assets.identity)
    green = update(1, ['ff0000', '00ff00'], 0x00ff00, parked)
    for painted, channel in ((red, 2), (blue, 0), (green, 1)):
        own = sum(painted[channel::4]) - sum(empty[channel::4])
        others = [sum(painted[c::4]) - sum(empty[c::4]) for c in range(3) if c != channel]
        assert own > max(0, *others), (channel, own, others)
    print('PASS Home tint: cold red/blue gates and parked green on the same gate')


def check_wake(fixture):
    app, hero, lv = fixture.app, fixture.hero, fixture.lv
    # Compare the printer image without the overlapping rail or Home card.
    rect = (146, 100, 270, 352)
    front = fixture.pixels(rect)
    rear = hero.assets.count // 2
    fixture.drag(rear)
    lv.refr_now(app.disp)
    expected = fixture.pixels(rect)
    assert expected != front
    frozen = hero.shown
    painted = []
    fixture.main.widget_event(app.disp, lambda _: painted.append(fixture.pixels(rect)), lv.EVENT_CODE.FLUSH_FINISH)

    app.last_touch -= fixture.main.DIM_AFTER
    app.tick()
    assert app.dimmed and fixture.brightness[-1] == fixture.main.DIM_LEVEL
    hero.image.invalidate()
    lv.refr_now(app.disp)
    assert painted and all(pixels == expected for pixels in painted), 'wrong dimmed hero pixels'
    assert hero.shown is frozen and hero.timer is None
    painted.clear()

    assert app.wake_on_press() and app._wake_pending
    hero.image.invalidate()
    app.service_display_wake()
    assert app.wake_paint is not None
    fixture.until(lambda: time.monotonic() >= app.wake_paint[1])
    app.service_display_wake()
    assert not app.dimmed and not app._wake_pending and fixture.brightness[-1] == 255
    assert app.active_home_hero() is hero and hero.shown is frozen and hero.frame == rear
    assert painted and all(pixels == expected for pixels in painted), 'wrong wake hero pixels'
    print(f'PASS Home wake: dim and wake both painted the same rear frame {rear}')


def check_print(fixture):
    app, hero, main = fixture.app, fixture.hero, fixture.main
    rear = hero.assets.count // 2
    fixture.drag(rear)
    frozen = hero.shown
    fixture.decodes.clear()
    fixture.steps.clear()
    printing = {**READY, 'idle_timeout': {'state': 'Printing'},
                'print_stats': {'state': 'printing', 'filename': 'fixture.gcode'}}
    fixture.publish(printing)
    assert app.view == main.VIEWS['print'] and app.printmode.lean and hero.shown is frozen

    fixture.menu()
    assert app.active_home_hero() is hero and app.printmode.lean
    for _ in range(8):
        fixture.step()
    assert hero.shown is frozen and hero.timer is None and not fixture.decodes and not fixture.steps, (
        'Home performed hero work while printing', rear, hero.frame, fixture.decodes, fixture.steps)
    fixture.drag(rear - 8, frozen=True)
    app.moon._set_light(not app.moon.light)
    fixture.publish({**printing, 'virtual_sdcard': {'progress': .25}})
    for _ in range(8):
        fixture.step()
    assert hero.shown is frozen and hero.timer is None and not fixture.decodes and not fixture.steps
    assert app.current.snapshot_key()[:3] == frozen.key[:3]

    # A released boot frame can still need its live layers. That bypasses the
    # generic LEAN check, so the Print Menu must independently block hero updates.
    with (patch.object(hero, '_boot_needs_live_frame', True),
          patch.object(hero, 'update', wraps=hero.update) as update):
        assert app.printmode.lean and hero.needs_live_frame and not app.modal_open()
        app.refresh_labels()
        update.assert_not_called()
    print(f'PASS Print Menu: frame {rear} preserved, zero decodes and hero timer ticks')

    fixture.publish({**READY, 'print_stats': {'state': 'cancelled', 'filename': 'fixture.gcode'}})
    assert app.view == main.VIEWS['done']
    fixture.menu()
    fixture.confirm_idle()
    fixture.until(lambda: hero.variant == bool(app.moon.light) and hero.timer is None)
    assert app.active_home_hero() is hero and hero.frame == rear
    fixture.decodes.clear()
    fixture.steps.clear()
    fixture.drag(rear - 8)
    assert fixture.decodes and fixture.steps
    print(f'PASS Print recovery: Home scrubbed from frame {rear} to {hero.frame}')


def check_start(fixture, *, cancelled=False):
    from queue import Empty
    from unittest.mock import patch
    import moon

    app, hero, main = fixture.app, fixture.hero, fixture.main
    filename = 'fixture.gcode'
    mmu = {'action': 'Idle', 'num_gates': 1, 'gate_status': [1],
           'gate_color': ['ff0000'], 'gate_material': ['PLA'], 'ttg_map': [0]}
    state = {**READY, 'mmu': mmu}
    if cancelled:
        # A previous cancellation of this same file must not clear a new Start.
        state['print_stats'] = {'state': 'cancelled', 'filename': filename, 'print_duration': 12}
    fixture.publish(state)
    app.moon.files = [{'path': filename}]
    app.moon._meta[filename] = {
        '_revision': (filename, 0, 0), 'time': 120,
        'tools': [{'t': 0, 'type': 'PLA', 'color': 0xff0000}],
    }
    rear = hero.assets.count // 2
    fixture.drag(rear)
    frozen = hero.shown
    app.open_start(filename)
    assert app.view == ('browse', 'start')
    fixture.lv.refr_now(app.disp)
    fixture.decodes.clear()
    fixture.steps.clear()
    x, y = main.X0 + 120, main.ACT_Y + main.ACT_H // 2
    # Hold Home navigation until the released tap has entered lean mode.
    with patch.object(app, 'render'):
        fixture.point(x, y, True)
        fixture.point(x, y, False)
        fixture.until(lambda: app.printmode.lean)
    app.nav('home')
    assert app.view == fixture.home_key
    command = app.moon.command('start')
    assert command is not None and not command.finished
    assert app.frame_pending == 'start' and not app.printing()
    for _ in range(8):
        fixture.step()
    assert hero.shown is frozen and hero.timer is None and not fixture.decodes and not fixture.steps, (
        'Home performed hero work during pending Start', rear, hero.frame, fixture.decodes, fixture.steps)
    assert app.current.snapshot_key()[:3] == frozen.key[:3]
    fixture.drag(rear - 8, frozen=True)

    requests = []

    def request(path, method='GET', data=None, timeout=6):
        requests.append((path, method, data, timeout))
        if method == 'GET':
            return {'result': {'status': {'mmu': {'ttg_map': [0]}}}}
        if not cancelled:
            raise moon.MoonError('fixture rejected the start')
        return {'result': 'ok'}

    # Run the queued command only after checking the pending Home frame.
    one_job = SimpleNamespace(get=app.moon._jobs.get_nowait)
    with patch.object(moon, '_req', request), patch.object(moon, '_lower_worker_priority'):
        try:
            moon.Moon._job_loop(app.moon, one_job)
        except Empty:
            pass
    assert requests == [
        ('/printer/objects/query?mmu=ttg_map', 'GET', None, 6),
        ('/printer/print/start', 'POST', {'filename': filename}, 75),
    ]
    app.tick()
    assert command.finished and command.failed != cancelled
    if cancelled:
        assert app.frame_pending == 'start'
        fixture.publish({**state, 'print_stats': {**state['print_stats'], 'print_duration': 0}})
    assert app.frame_pending is None and not app.printing()
    assert app.printmode.lean and not hero.can_animate()
    app.dismiss_toast()
    fixture.until(lambda: app.printmode.idle_since is not None)
    fixture.confirm_idle()
    fixture.drag(rear - 8)
    assert fixture.decodes and fixture.steps
    outcome = 'cancellation' if cancelled else 'rejection'
    print(f'PASS pending Start: frame {rear} frozen with zero work, then scrubbed to {hero.frame} after {outcome}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=(*CASES, 'all'))
    parser.add_argument('--app', type=Path, default=Path(__file__).resolve().parents[2] / 'app')
    args = parser.parse_args()
    if args.case == 'all':
        for case in CASES:
            subprocess.run([sys.executable, '-B', __file__, case, '--app', str(args.app)], check=True)
    else:
        with tempfile.TemporaryDirectory(prefix='kobra-home-hero-') as tmp:
            work = Path(tmp)
            fixture = HomeFixture(args.app.resolve(), work)
            if args.case in ('start', 'start-cancel'):
                check_start(fixture, cancelled=args.case == 'start-cancel')
            else:
                {'colour': check_colour, 'wake': check_wake, 'print': check_print}[args.case](fixture)
            assert 'Traceback' not in (work / 'app.log').read_text()
