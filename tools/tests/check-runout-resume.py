#!/usr/bin/env python3
"""Check Print recovery and heater selection with host LVGL and a fake Moonraker.

Run with KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-runout-resume.py.
"""

import os
from pathlib import Path
import tempfile
from threading import Event
import time
from types import SimpleNamespace

from host_app import host_lvgl, stage_app


def check_heating_step(app):
    def expect(bed, nozzle, name):
        app.moon.set(heater_bed=dict(zip(('temperature', 'target'), bed)),
                     extruder=dict(zip(('temperature', 'target'), nozzle)))
        values = {'bed': bed, 'nozzle': nozzle}
        expected = (name, *values[name]) if name else None
        assert app.heating_step() == expected, (bed, nozzle, expected)

    expect((24, 0), (24, 0), None)
    expect((100, 110), (210, 220), 'bed')   # tie
    expect((100, 110), (209, 220), 'bed')   # nozzle leads by 1°
    expect((101, 110), (208, 220), 'nozzle')  # nozzle leads by 3°
    expect((98, 110), (209, 220), 'nozzle')  # bed leads by 1°
    expect((98, 110), (208, 220), 'bed')    # tie after nozzle selection
    expect((108, 110), (217, 220), None)    # both within threshold
    expect((100, 90), (210, 220), 'nozzle')  # bed cooling
    expect((104, 110), (221, 220), 'bed')   # nozzle cooling
    expect((101, 90), (228, 220), None)
    print('Heater selection: 3° switch margin, bed on ties, cooling and at-target heaters skipped')


def run(work):
    stage_app(work, Path(__file__).resolve().parents[2] / 'app')
    for key in tuple(os.environ):
        if key.startswith('KOBRA_') and key != 'KOBRA_HOST_LVGL':
            del os.environ[key]
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                      KOBRA_ADAPTIVE_RAM='0', KOBRA_CACHE=str(work / 'cache'),
                      KOBRA_MOONRAKER='http://127.0.0.1:1')

    touch = (136, 428, False)
    main, moon, lv = host_lvgl(work, lambda: touch)
    posts = []
    load_started, release_load = Event(), Event()
    load_succeeds = False
    runout = {
        'online': True, 'webhooks': {'state': 'ready'},
        'print_stats': {'state': 'paused', 'filename': 'test.gcode', 'info': {'current_layer': 2}},
        'virtual_sdcard': {'progress': .42},
        'mmu': {'action': 'Idle', 'gate': 1, 'gate_status': [1, 0, 1, 0], 'filament': 'Loaded',
                'reason_for_pause': 'Filament runout on slot 2'},
    }

    class FakeMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.last_online = runout
            self._publish_state(runout)

        def quiet(self, *_args):
            pass

        _subscribe = _refresh_loop = _meta_loop = quiet

        def set(self, **objects):
            state = dict(self.state)
            for name, fields in objects.items():
                state[name] = dict(state.get(name, {}), **fields)
            self._publish_state(state)

    def request(path, method='GET', params=None, **_):
        if path.startswith('/printer/objects/query?'):
            return {'result': {'status': app.moon.state}}
        posts.append((method, path))
        if path == '/printer/print/resume':
            app.moon.set(print_stats={'state': 'printing'})
        if path == '/printer/gcode/script' and params['script'] == 'MMU_LOAD GATE=1':
            load_started.set()
            if release_load.wait(10) and load_succeeds:
                app.moon.set(mmu={'filament': 'Loaded'})
        return {'result': 'ok'}

    def pointer(app):
        device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
        device.set_display(app.disp)
        return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

    main.Moon = FakeMoon
    moon._req = request
    main.App.create_pointer = pointer
    main.App.create_display_pipeline = lambda _: None
    from ui_priority import Foreground

    Foreground.set_nice = lambda *_: None
    app = main.App()
    last_tick = time.monotonic()

    def pump(seconds, until=lambda: False):
        nonlocal last_tick
        end = time.monotonic() + seconds
        while True:
            now = time.monotonic()
            ms = int((now - last_tick) * 1000)
            lv.tick_inc(ms)
            last_tick += ms / 1000
            lv.timer_handler()
            app.handle_wake()
            if until() or now >= end:
                return
            time.sleep(.005)

    def text_objects(obj):
        if obj.has_flag(lv.OBJ_FLAG.HIDDEN):
            return
        if isinstance(obj, lv.label):
            yield obj
        for i in range(obj.get_child_count()):
            yield from text_objects(obj.get_child(i))

    def expect(label, shown=True):
        labels = tuple(' '.join(label.get_text().split()) for label in text_objects(app.scr))
        assert any(label in value for value in labels) == shown, (label, labels)

    def contact(seconds, x=136, y=428):
        nonlocal touch
        touch = (x, y, True)
        pump(seconds)
        touch = (x, y, False)
        pump(.6)

    def expect_posts(action, count):
        resumes = posts.count(('POST', '/printer/print/resume'))
        assert resumes == count, (action, posts)
        posts.clear()
        print(f'{action}: {resumes} Resume POSTs')

    def expect_load_in_progress():
        expect('Filament moving. Wait for the ACE to finish.')
        expect('filament moving')
        for text in ('Tap Filament, then Load.', 'Spool present', 'not loaded', 'load spool', 'Slot 2 loaded.'):
            expect(text, shown=False)

    def rail_target(caption):
        app.scr.update_layout()
        control = next(label for label in text_objects(app.scr) if label.get_text() == caption)
        control = control.get_parent()
        assert control.has_flag(lv.OBJ_FLAG.CLICKABLE)
        area = lv.area()
        control.get_click_area(area)
        bounds = area._pointer[0]
        return bounds.x1, bounds.y1, bounds.x2 + 1, bounds.y2 + 1

    def check_return():
        nonlocal touch
        version = app.moon.command_version
        contact(.12, x=352, y=428)
        assert app.view == ('browse', 'filament')
        target = rail_target('Print')
        left, top, right, bottom = target
        assert target == (8, 320, 96, 392)
        assert right <= main.RAIL_W and bottom <= main.ACT_Y  # Clear of slot rows and Print's Resume hold.
        _, controls_top, _, controls_bottom = rail_target('Controls')
        _, settings_top, _, _ = rail_target('Settings')
        assert controls_bottom - controls_top >= 64
        assert top - controls_bottom == settings_top - bottom == 8
        touch = ((left + right) // 2, top + 1, True)
        pump(.12)
        touch = (136, 428, True)  # Slide across to the Print screen's Resume position.
        pump(1.1)
        touch = (136, 428, False)
        pump(.6)
        assert app.view == ('browse', 'filament')
        assert app.moon.command_version == version

        for y in (top, bottom - 1):
            contact(.12, x=(left + right) // 2, y=y)
            assert app.view == ('print', 'print')
            assert app.moon.command_version == version
            if y == top:
                contact(.12, x=352, y=428)
                assert app.view == ('browse', 'filament')
        return target

    pump(.6)
    expect('Slot 2 ran out of filament.')
    expect('Resume anyway')
    empty_return = check_return()
    print(f'Print return control {empty_return}: top and bottom edges navigate, slide to Resume sends nothing')
    contact(.12)
    expect_posts('Tap with an empty slot', 0)
    contact(.6)
    expect_posts('Early release with an empty slot', 0)
    expect('Resume anyway')

    app.moon.set(mmu={'gate_status': [1, 1, 1, 0]})
    pump(.6)
    expect('New spool found in slot 2.')
    contact(.12)
    expect_posts('Tap with a replacement spool present', 0)

    app.moon.set(mmu={'action': 'Loading'})
    pump(.6)
    expect_load_in_progress()
    expect('Resume anyway', shown=False)
    contact(.12)
    expect_posts('Tap during ACE motion', 0)
    contact(1.2)
    expect_posts('Full hold during ACE motion', 0)

    app.moon.set(mmu={'action': 'Idle', 'filament': 'Unloaded'})
    pump(.6)
    expect('Tap Filament, then Load.')

    for load_succeeds in (False, True):
        load_started.clear()
        release_load.clear()
        app.moon.send('filament', gate=1, cool=False, recovering=True, tag='filament', what='Loading slot 2')
        try:
            pump(3, until=load_started.is_set)
            assert load_started.is_set()
            pump(.6)
            expect_load_in_progress()
            contact(.12)
            expect_posts('Tap during app Load', 0)
            contact(1.2)
            expect_posts('Full hold during app Load', 0)
        finally:
            release_load.set()
        pump(3, until=lambda: 'filament' not in app.moon.busy)
        assert 'filament' not in app.moon.busy
        if not load_succeeds:
            pump(3, until=lambda: app.toast_modal)
            assert app.toast_modal
            contact(.12, x=8, y=8)  # Dismiss the failure card via its scrim.
        pump(.6)
        expect('Tap Filament, then Load.', shown=not load_succeeds)
        expect('Slot 2 loaded. Tap Resume.', shown=load_succeeds)
        expect('ACE busy', shown=False)

    assert check_return() == empty_return, 'Recovery moved the return control after Load'
    contact(.12)
    expect_posts('Tap after a confirmed app Load', 1)
    app.moon._publish_state(runout)
    pump(.6)
    contact(1.2)
    expect_posts('Full hold with an empty slot', 1)
    expect('Slot 2 · still empty')
    # A stale Loaded reading from before runout survives spool insertion.
    app.moon.set(mmu={'gate_status': [1, 1, 1, 0]})
    pump(.6)
    expect('Slot 2 · still empty')
    app.moon.set(mmu={'filament': 'Unloaded', 'action': 'Loading'})
    pump(.6)
    expect('Slot 2 · still empty')
    app.moon.set(mmu={'filament': 'Loaded', 'action': 'Idle'})
    pump(.6)
    expect('Slot 2 · still empty', shown=False)

    app.moon.set(print_stats={'state': 'paused'}, mmu={'reason_for_pause': ''})
    pump(.6)
    contact(.12)
    expect_posts('Tap after an ordinary pause', 1)
    check_heating_step(app)


if __name__ == '__main__':
    if not os.environ.get('KOBRA_HOST_LVGL'):
        raise SystemExit('Set KOBRA_HOST_LVGL to the directory containing the host LVGL package.')
    with tempfile.TemporaryDirectory(prefix='runout-resume-test-') as directory:
        work = Path(directory)
        run(work)
        log = (work / 'app.log').read_text()
        assert 'Traceback (most recent call last)' not in log, log
