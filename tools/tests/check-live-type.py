#!/usr/bin/env python3
"""Check the panel font metrics, live-value anchors and cache clearing with host LVGL.

Usage: KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-live-type.py
"""

import runpy
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve()
HOST = runpy.run_path(str(HERE.with_name('check-growth-deadline.py')))
DIGITS = '0123456789'
SPACE = '\u2007'


def check(main, lv):
    from ui_type import CACHE_GLYPHS, GlyphWarmup, WARM_TEXT

    lv.init()
    display = lv.linux_fbdev_create()
    root = lv.screen_active()
    assert set(CACHE_GLYPHS) == set(WARM_TEXT) == {entry[:2] for entry in main.T.values()}
    for token in ('hero', 'display', 'headline', 'body_s', 'body', 'label', 'caption'):
        width = main.measure('0', token)
        assert width > 0 and main.measure(SPACE, token) == width
        for suffix in ('', '0', '1', '9', ':', '\u2026', '%', 'h', 'm', ' /'):
            assert len({main.measure(digit + suffix, token) for digit in DIGITS}) == 1, (token, suffix)
        face = main.font(*main.T[token][:2])
        descriptor = lv.ffi.new('lv_font_glyph_dsc_t *')
        assert lv._lvgl.lv_font_get_glyph_dsc(face._pointer, descriptor, ord('\u2026'), 0)
        assert descriptor.box_w > 1 and descriptor.box_h > 1

    top = main.text(root, '', 16, 10, 'body_s', width=52, align='right')
    for value in ('9?', '10?', '99?', '100?', '300?'):
        top.set_text(value)
        root.update_layout()
        assert top.get_text() == value and main.measure(value, 'body_s') <= top.get_width(), value
    clock_widths = {main.measure(f'1:{minute:02d} AM', 'body') for minute in range(60)}
    assert len(clock_widths) == 1
    duration_widths = {main.measure(main.dur(minute * 60, fixed=True), 'caption') for minute in range(60)}
    assert len(duration_widths) == 1

    update, _ = main.hero_readout(root, main.TX, fixed_time=True)
    number = root.get_child(1)
    unit = root.get_child(2)
    minutes = root.get_child(3)
    anchors = []
    for value in ('9m', '10m', '59m', '1h 05m', '1h 11m', '10h 00m'):
        update(value)
        root.update_layout()
        anchors.append((number.get_x(), unit.get_x(), minutes.get_x()))
    assert len({pair[:2] for pair in anchors}) == 1
    assert len({pair[2] for pair in anchors[3:]}) == 1

    fitted = main.name_text(root, 'A very long calibration model file.3mf', 16, 250, 'label', 175, 1)
    assert '\u2026' in fitted.get_text() and fitted.get_text().endswith('.3mf'), repr(fitted.get_text())
    assert main.measure(fitted.get_text(), 'label') <= fitted.get_width()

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
    root.invalidate()
    lv.refr_now(display)
    assert bytes(buffer) == pixels


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        HOST['stage_app'](stage, HERE.parents[2] / 'app')
        main, _, lv = HOST['host_lvgl'](stage)
        check(main, lv)
    print('Live type metrics, layout and pressure redraw OK')
