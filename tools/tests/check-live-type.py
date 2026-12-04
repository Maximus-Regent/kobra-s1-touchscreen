#!/usr/bin/env python3
"""Check the panel font metrics, live-value anchors and cache clearing with host LVGL.

Usage: KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-live-type.py
"""

import os
import runpy
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace


HERE = Path(__file__).resolve()
HOST = runpy.run_path(str(HERE.with_name('check-growth-deadline.py')))
DIGITS = '0123456789'
SPACE = '\u2007'


def fallback_fds():
    targets = (entry.resolve().name for entry in Path('/proc/self/fd').iterdir())
    return {name for name in targets if name.startswith('Filename-')}


def check(main, lv, app):
    from ui_type import CACHE_GLYPHS, GlyphWarmup, WARM_TEXT, name_layout

    display = app.disp
    root = lv.obj(None)
    lv.screen_load(root)
    assert set(CACHE_GLYPHS) == set(WARM_TEXT) == {entry[:2] for entry in main.T.values()}
    for token in ('hero', 'display', 'headline', 'body_s', 'body', 'label', 'caption'):
        width = main.measure('0', token)
        assert width > 0 and main.measure(SPACE, token) == width
        for suffix in ('', '0', '1', '9', ':', '\u00b0', '\u2026', '%', 'h', 'm', ' /'):
            assert len({main.measure(digit + suffix, token) for digit in DIGITS}) == 1, (token, suffix)
        face = main.font(*main.T[token][:2])
        descriptor = lv.ffi.new('lv_font_glyph_dsc_t *')
        assert lv._lvgl.lv_font_get_glyph_dsc(face._pointer, descriptor, ord('\u2026'), 0)
        assert descriptor.box_w > 1 and descriptor.box_h > 1

    top = main.text(root, '', 16, 10, 'body_s', width=52, align='right')
    for value in ('9\u00b0', '10\u00b0', '99\u00b0', '100\u00b0', '300\u00b0'):
        top.set_text(value)
        root.update_layout()
        assert top.get_text() == value and main.measure(value, 'body_s') <= top.get_width(), value
    clock_widths = {main.measure(f'1:{minute:02d} AM', 'body') for minute in range(60)}
    assert len(clock_widths) == 1
    update, _ = main.hero_readout(root, main.TX)
    number = root.get_child(1)
    unit = root.get_child(2)
    minutes = root.get_child(3)
    anchors = {}
    for value in ('9m', '10m', '59m', '1h 05m', '1h 11m', '9h 59m', '10h 00m', '100h 59m'):
        update(value)
        root.update_layout()
        assert number.get_x() == main.FX - 2
        assert number.get_text() == value.split()[0][:-1]
        anchors[value] = (unit.get_x(), minutes.get_x())
    assert anchors['10m'] == anchors['59m']
    assert anchors['1h 05m'] == anchors['1h 11m'] == anchors['9h 59m']

    fitted = main.name_text(root, 'A very long calibration model file.3mf', 16, 250, 'label', 175, 1)
    assert '\u2026' in fitted.get_text() and fitted.get_text().endswith('.3mf'), repr(fitted.get_text())
    assert main.measure(fitted.get_text(), 'label') <= fitted.get_width()

    # Warm another script without adding a visible label. Redrawing the Arabic
    # label after shedding must reload only the face it actually uses.
    main.name_text(root, 'می\u200cسازد.gcode', 16, 280, 'label', 175, 1)
    name_layout('מחזיק', 'label', 175, 1)
    assert fallback_fds() == {'Filename-Arabic.ttf', 'Filename-Hebrew.ttf'}

    warmup = GlyphWarmup(main._fonts, main.font)
    for _ in range(sum(len(value) for value in WARM_TEXT.values()) + 1):
        if warmup.jobs is None:
            break
        warmup.step()
    assert warmup.jobs is None
    root.invalidate()
    lv.refr_now(display)
    buffer = lv.ffi.buffer(HOST['host_lvgl'].keep[0])
    pixels = bytes(buffer)
    assert warmup.shed() and not warmup.shed()
    assert not fallback_fds()
    root.invalidate()
    lv.refr_now(display)
    assert bytes(buffer) == pixels
    assert fallback_fds() == {'Filename-Arabic.ttf'}
    assert warmup.recover() and warmup.shed()
    assert not fallback_fds()


def check_home(main, moon, lv):
    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.state = self.last_online = HOST['READY'].copy()

        def quiet(self, *_args):
            pass

        _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

    # Screenshot fixtures can provide an LVGL indev without a queued reader.
    main.App.create_pointer = lambda app: SimpleNamespace(indev=lv.evdev_create(lv.INDEV_TYPE.POINTER, None))
    main.App.create_display_pipeline = lambda *_: None
    main.Foreground.set_nice = lambda *_: None
    main.Moon = FixtureMoon

    app = main.App()
    assert not app.idle_input_pending()
    app.moon.state = app.moon.last_online = {
        **HOST['READY'],
        'print_stats': {'state': 'printing', 'filename': 'Calibration model with a long descriptive filename to fill the full print card.3mf',
                        'print_duration': 600, 'info': {'current_layer': 5, 'total_layer': 1234}},
        'virtual_sdcard': {},
    }
    app.render()
    app.browse = True
    app.nav('home')

    def find_text(obj, value):
        if isinstance(obj, lv.label) and obj.get_text() == value:
            return obj
        for i in range(obj.get_child_count()):
            if found := find_text(obj.get_child(i), value):
                return found

    size = lv.point()

    def check_label(value, token, *, inset=None):
        app.scr.update_layout()
        lv.refr_now(app.disp)
        label = find_text(app.scr, value)
        assert label is not None, value
        font = main.font(*main.T[token][:2])
        lv.text_get_size(size, value, font, 0, 0, label.get_width(), lv.TEXT_FLAG.NONE)
        # Each full phrase has to fit the available width without an extra line.
        assert size._pointer[0].y == len(value.splitlines()) * font._pointer.line_height, value
        assert size._pointer[0].y <= label.get_height(), value
        if inset is not None:
            assert label.get_parent().get_width() - label.get_x() - label.get_width() >= inset, value
            assert label.get_y() + label.get_height() <= 136, value
        for row in value.splitlines():
            assert main.measure(row, token, font) <= label.get_width(), value
        return label.get_x(), label.get_y(), label.get_width(), label.get_height()

    durations = (
        (0, '0m'), (1, '0m'), (59, '0m'), (60, '1m'), (9 * 60, '9m'),
        (10 * 60, '10m'), (59 * 60, '59m'), (60 * 60, '1h 00m'),
        ((9 * 60 + 59) * 60, '9h 59m'), (10 * 3600, '10h 00m'),
        ((12 * 60 + 5) * 60, '12h 05m'), ((99 * 60 + 59) * 60, '99h 59m'),
    )
    positions = set()
    for seconds, duration in durations:
        app.time_left = lambda: seconds
        for percent in (0, 5, 9, 10, 38, 99):
            app.moon.state['virtual_sdcard'] = {'progress': percent / 100}
            app.refresh_labels()
            positions.add(check_label(f'{percent}%\n{duration} left', 'caption', inset=16))
    assert len(positions) == 1, positions
    state_position = check_label('Printing', 'label')[:2]
    app.moon.state['virtual_sdcard'] = {'progress': 1}
    app.refresh_labels()
    assert check_label('Finishing', 'label')[:2] == state_position
    assert check_label('100%\nPlease wait…', 'caption', inset=16) in positions
    app.moon.state['virtual_sdcard'] = {'progress': .996}
    app.refresh_labels()
    assert check_label('99%\n99h 59m left', 'caption', inset=16) in positions
    assert check_label('Printing', 'label')[:2] == state_position

    app.moon.state['print_stats']['state'] = 'paused'
    app.render()
    assert check_label('Paused', 'label')[:2] == state_position
    assert check_label('99%\n99h 59m left', 'caption', inset=16) in positions
    app.moon.state['print_stats']['state'] = 'printing'

    ready = HOST['READY']
    state = app.moon.state
    heating_job = {**state['print_stats'], 'info': {'current_layer': 0, 'total_layer': 1234}}
    for heater, target, phase, caption in (
        ('extruder', 300, 'Heating', '8%\nHeating nozzle'),
        ('heater_bed', 110, 'Heating', '21%\nHeating bed'),
        ('extruder', 0, 'Starting', 'Preparing print…'),
    ):
        app.moon.state = {**ready, 'print_stats': heating_job,
                          heater: {'temperature': 24, 'target': target}}
        app.render()
        assert check_label(phase, 'label')[:2] == state_position
        assert check_label(caption, 'caption', inset=16) in positions

    # The wall-clock phrase belongs to Print's full-width readout.
    app.moon.state = state
    state['virtual_sdcard'] = {'progress': .38}
    app.back_to_print()
    midnight = time.mktime((2026, 12, 3, 0, 0, 0, 0, 0, -1))
    wall = midnight - 1
    main.time = SimpleNamespace(**{**vars(time), 'time': lambda: wall})
    minute = int(midnight) // 60 + 11 * 60 + 59
    app.print_eta_readout = lambda *_: (99 * 3600 + 59 * 60, minute)
    try:
        app.refresh_labels()
        check_label('Time left · Ends tomorrow around 11:59 AM', 'body')
        wall = midnight
        app.refresh_labels()
        check_label('Time left · Ends around 11:59 AM', 'body')
    finally:
        main.time = time

    app.browse = True
    for idle, busy in (
        ({**ready, 'extruder': {'temperature': 24, 'target': 300}}, None),
        ({**ready, 'mmu': {'action': 'Loading'}}, 'Loading filament'),
        ({**ready, 'mmu': {'action': 'Unloading'}}, 'Unloading filament'),
    ):
        app.moon.state = idle
        if busy:
            app.moon.busy['filament'] = busy
        app.nav('home')
        app.scr.update_layout()
        lv.refr_now(app.disp)
        for caption in ('Heating', '8%\nHeating nozzle', 'Heating 24°→300°', 'Loading filament…', 'Unloading filament…'):
            assert find_text(app.scr, caption) is None, caption
    app.moon.busy.pop('filament', None)
    return app


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        HOST['stage_app'](stage, HERE.parents[2] / 'app')
        os.environ.update(KOBRA_MOONRAKER='http://127.0.0.1:1', KOBRA_LVGL_STOCK='1',
                          KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0', KOBRA_ADAPTIVE_RAM='0',
                          KOBRA_CACHE=str(stage / 'cache'))
        main, moon, lv = HOST['host_lvgl'](stage)
        check(main, lv, check_home(main, moon, lv))
    print('Live type metrics, layout, Home caption and pressure redraw OK')
