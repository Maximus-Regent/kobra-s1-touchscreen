#!/usr/bin/env python3
"""Check the screenshot audit against actual host framebuffer changes and hit tests."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from PIL import Image, ImageChops

from screens import ACCENTED_JOB, POINTED_HEBREW_JOB, ROOT, SIZE, Renderer


def shot(renderer, rect=None):
    lv = renderer.lv
    lv._lvgl.lv_refr_now(lv.ffi.NULL)
    pixels = bytes(lv.ffi.buffer(renderer.framebuffer))
    image = Image.frombytes('RGB', SIZE, pixels, 'raw', 'BGRX')
    return image.crop(rect) if rect else image


def ink_pixels(blank, frame):
    r, g, b = ImageChops.difference(blank, frame).split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b).point([0] + [255] * 255, '1')


def pixels_hit(lv, obj, mask, origin):
    left, top, right, bottom = mask.getbbox()
    point = lv.point()._pointer
    for y in range(top, bottom):
        point[0].y = y + origin[1]
        for x in range(left, right):
            point[0].x = x + origin[0]
            if mask.getpixel((x, y)) and lv._lvgl.lv_obj_hit_test(obj._pointer, point):
                return True
    return False


def outcomes(samples, label, *, rounding_allowance=0):
    bad = samples[True, False]
    extra = samples[False, True]
    positives = bad + samples[True, True]
    negatives = extra + samples[False, False]
    assert positives and negatives, (label, samples)
    print(f'{label}: {bad}/{positives} missed, {extra}/{negatives} false positives')
    assert bad == 0 and extra <= rounding_allowance, (label, samples)


def check_vertical(renderer, roles, value, *, filename=False):
    from filename_text import script
    from ui_type import BG, box, name_text, text

    lv, layout = renderer.lv, renderer.layout
    background = box(lv.layer_top(), 100, 60, 600, 180, bg=BG)
    region = (100, 60, 700, 240)
    blank = shot(renderer, region)
    parent = box(background, 0, 0, 600, 180)
    samples = Counter()
    mismatches = []
    for role in roles:
        parent.set_pos(0, 0)
        parent.set_height(180)
        label = (name_text(parent, value, 20, 40, role, 550, 1) if filename
                 else text(parent, value, 20, 40, role))
        background.update_layout()
        label_y = label.get_y()
        reference = shot(renderer, region)
        assert ImageChops.difference(blank, reference).getbbox(), (role, value)

        def clipped_by(container):
            checks = []
            layout.label(label, layout.rect(container), lambda check, *_, **_details: checks.append(check),
                         check_glyphs=True)
            assert 'missing glyph' not in checks, (value, checks)
            return 'text clipping' in checks

        native_clip = clipped_by(parent)
        if filename:
            # Verify that the app used a real fallback glyph, including for
            # the shaped Arabic text, before testing the bounds of its ink.
            face = layout.ink.draw.font
            descriptor = lv.ffi.new('lv_font_glyph_dsc_t *')
            fallback_glyphs = [char for char in label.get_text() if script(char)]
            assert fallback_glyphs, (role, value, label.get_text())
            for char in fallback_glyphs:
                assert lv._lvgl.lv_font_get_glyph_dsc(face, descriptor, ord(char), 0), char
                assert not descriptor.is_placeholder and descriptor.resolved_font != face, char

            # Compare the app's CLIP mode with the same line drawn with overhang.
            # Use that unclipped reference for the parent-edge sweep, even when
            # the app's own label already cuts off part of an accent.
            height = label.get_height()
            assert label.get_long_mode() == lv.LABEL_LONG_MODE.CLIP.value
            renderer.main.widget_event(label, lambda event: event.set_ext_draw_size(40),
                                       lv.EVENT_CODE.REFR_EXT_DRAW_SIZE)
            label.refresh_ext_draw_size()
            label.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
            unclipped = shot(renderer, region)
            lost = ImageChops.difference(reference, unclipped).getbbox()
            assert native_clip == bool(lost), (role, value, native_clip, lost)
            if lost:
                print(f'{role} filename {value!r} clips at its own edge, pixels at {lost} within {region}')

            # Also inject own-height clipping for each face.
            label.set_long_mode(lv.LABEL_LONG_MODE.CLIP)
            label.set_height(height // 2)
            background.update_layout()
            assert ImageChops.difference(reference, shot(renderer, region)).getbbox(), (role, value)
            assert clipped_by(parent), f'Missed vertical clipping inside filename label {value!r}'
            label.set_height(height)
            label.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
            reference = unclipped
        else:
            assert not native_clip, (role, value)

        # Move only the parent's edge across ink. Keep the label stationary in the framebuffer.
        for edge in ('top', 'bottom'):
            for distance in range(0, 65):
                top = 40 + distance if edge == 'top' else 0
                bottom = 40 + distance if edge == 'bottom' else 180
                parent.set_pos(0, top)
                parent.set_height(bottom - top or 1)
                label.set_y(label_y - top)
                background.update_layout()
                found = clipped_by(parent)
                actual = shot(renderer, region)
                lost = ImageChops.difference(reference, actual).getbbox() is not None
                samples[lost, found] += 1
                if lost != found:
                    mismatches.append((role, edge, distance))
        label.delete()
    background.delete()
    if mismatches:
        print(f'{value!r} mismatches: {mismatches[:12]}')
    return samples


def check_wrapped(renderer):
    from ui_type import BG, T, box, font, text

    lv, layout = renderer.lv, renderer.layout
    region = (100, 60, 180, 160)
    background = box(lv.layer_top(), 100, 60, 80, 100, bg=BG)
    blank = shot(renderer, region)
    parent = box(background, 0, 0, 80, 100)
    # With this width the words wrap automatically. The j has a negative x offset,
    # and explicit nonzero spacing makes the second baseline independently testable.
    label = text(parent, 'jjjj jjjj', 8, 8, 'body_s', width=36, ls=2)
    label.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
    label.set_height(lv.SIZE_CONTENT)
    label.set_style_text_line_space(9, 0)
    reference = shot(renderer, region)
    rendered = ink_pixels(blank, reference)
    bounds = rendered.getbbox()
    line_height = font(*T['body_s'][:2])._pointer.line_height
    assert bounds and label.get_height() == 2 * line_height + 9, 'Expected two rendered lines'
    assert label.get_text() == 'jjjj jjjj'
    for edge, setter, size, last in (
        ('right', parent.set_width, 80, bounds[2] + 3),
        ('bottom', parent.set_height, 100, bounds[3] + 3),
    ):
        samples = Counter()
        for distance in range(12, last):
            setter(distance)
            background.update_layout()
            checks = []
            layout.label(label, layout.rect(parent), lambda check, *_, **_details: checks.append(check))
            lost = ImageChops.difference(reference, shot(renderer, region)).getbbox() is not None
            samples[lost, 'text clipping' in checks] += 1
        setter(size)
        outcomes(samples, f'wrapped two-line {edge} edge')
    # Walk through the wrap threshold and compare against real rasterized ink.
    # At a single width, an incorrect breaker can still put both words on the
    # same lines. Sweeping the width moves the threshold through that error.
    parent.set_height(100)
    lines = set()
    for width in range(30, 66):
        label.set_width(width)
        background.update_layout()
        actual = ink_pixels(blank, shot(renderer, region))
        ink, _ = layout.label(label, region, lambda *_, **_details: None)
        assert ink is not None and actual.tobytes() == ink.crop(region).tobytes(), (
            f'wrapped ink disagrees with framebuffer at label width {width}', actual.getbbox(), ink.rect)
        lines.add(label.get_height())
    assert 2 * line_height + 9 in lines and line_height in lines, lines
    print('wrapped ink agrees at all 36 label widths')
    background.delete()


def check_overlap(renderer, app):
    from ui_type import BG, S, box, text

    lv, layout = renderer.lv, renderer.layout
    background = box(app.scr, 200, 200, 360, 180, bg=BG)
    region = (200, 200, 560, 380)
    blank = shot(renderer, region)
    wrapper = box(background, 0, 0, 32, 180)
    wrapper.add_flag(lv.OBJ_FLAG.OVERFLOW_VISIBLE)
    renderer.main.widget_event(wrapper, lambda event: event.set_ext_draw_size(100),
                               lv.EVENT_CODE.REFR_EXT_DRAW_SIZE)
    wrapper.refresh_ext_draw_size()
    first = text(wrapper, 'Holding', 16, 20, 'body_s')
    first_ink = ink_pixels(blank, shot(renderer, region))
    second = text(background, 'Ready', 0, 0, 'body_s')
    button = box(background, 0, 0, 64, 64, bg=S)
    renderer.main.tap(button, lambda: None)
    button_label = text(button, 'Go', 15, 22, 'body_s')
    neighbor = box(background, 16, 100, 64, 64, bg=S)
    renderer.main.tap(neighbor, lambda: None)
    point = lv.point()._pointer
    samples = Counter()
    hide, disabled = lv.OBJ_FLAG.HIDDEN, lv.STATE.DISABLED

    def overlaps():
        _, findings, _ = layout.check(app, shot(renderer))
        return [item for item in findings if item['check'] == 'widget overlap']

    def hit(obj, x, y):
        point[0].x, point[0].y = x + region[0], y + region[1]
        return lv._lvgl.lv_obj_hit_test(obj._pointer, point)

    def check(tag, expected):
        findings = overlaps()
        found = bool(findings)
        assert len(findings) <= 1, findings
        samples[tag, expected, found] += 1

    for obj in (second, button, neighbor):
        obj.add_flag(hide)
    for x in range(15, 112, 4):
        second.set_pos(x, 24)
        first.add_flag(hide)
        second.remove_flag(hide)
        second_ink = ink_pixels(blank, shot(renderer, region))
        first.remove_flag(hide)
        check('ink vs ink', ImageChops.logical_and(first_ink, second_ink).getbbox() is not None)
    # The narrow label fits between the words even though the bounding boxes overlap.
    first.set_text('Hold             Hold')
    second.set_text('I')
    second.set_pos(70, 24)
    check('ink vs ink', False)
    first.set_text('Holding')
    second.set_text('Ready')
    second.add_flag(hide)

    button.remove_flag(hide)
    button.set_ext_click_area(6)
    points = [(x, y) for y in range(first_ink.height) for x in range(first_ink.width)
                  if first_ink.getpixel((x, y))]
    assert points
    for x in range(32, 117, 4):
        button.set_pos(x, 18)
        background.update_layout()
        check('ink vs hit box', any(hit(button, px, py) for px, py in points))
    button.add_state(disabled)
    button.set_x(40)
    assert not overlaps()
    button.remove_state(disabled)

    first.add_flag(hide)
    button_label.add_flag(hide)
    neighbor.remove_flag(hide)
    for x in range(56, 105, 2):
        button.set_pos(x, 100)
        background.update_layout()
        check('hit box vs hit box', any(hit(neighbor, px, 130) and hit(button, px, 130) for px in range(150)))
    neighbor.add_flag(hide)
    button_label.remove_flag(hide)

    button.set_pos(45, 18)
    first.remove_flag(hide)
    assert len(overlaps()) == 1
    layout.allow_overlap(first, button, 'The fixture intentionally draws a badge across its sibling button.')
    assert not overlaps()
    second.set_pos(50, 24)
    second.remove_flag(hide)
    assert any('Holding / Ready' == item['subject'] for item in overlaps())
    pair = frozenset((first._pointer, button._pointer))
    button.delete()
    assert pair not in layout.overlap_exemptions
    background.delete()
    for tag in ('ink vs ink', 'ink vs hit box', 'hit box vs hit box'):
        outcomes(Counter({(lost, found): samples[tag, lost, found]
                          for lost in (True, False) for found in (True, False)}), tag)


def check_painted_overlap(renderer, app):
    from ui_type import BG, S, TX, box, image_from_dsc, text

    lv, layout = renderer.lv, renderer.layout
    region = (200, 200, 320, 300)
    background = box(app.scr, 200, 200, 120, 100, bg=BG)
    blank = shot(renderer, region)
    # The visible rectangle is inset from the image bounds on all four sides.
    alpha = lv.ffi.new('uint8_t[]', bytes(255 if 6 <= x < 26 and 6 <= y < 26 else 0
                                         for y in range(32) for x in range(32)))
    source = lv.ffi.new('lv_image_dsc_t *')
    header = source.header
    header.magic, header.cf = 0x19, lv.COLOR_FORMAT.A8.value
    header.w, header.h, header.stride = 32, 32, 32
    source.data, source.data_size = alpha, 32 * 32
    icon = image_from_dsc(background, 20, 20, source)
    icon.set_style_image_recolor(lv.color_hex(TX), 0)
    icon.set_style_image_recolor_opa(255, 0)
    badge_image = image_from_dsc(background, 28, 22, source)
    badge_image.set_style_image_recolor(lv.color_hex(TX), 0)
    badge_image.set_style_image_recolor_opa(255, 0)
    badge = box(background, 20, 22, 12, 20, bg=S)
    label = text(background, 'Go', 0, 22, 'body_s')
    control = box(background, 0, 10, 64, 64)
    renderer.main.tap(control, lambda: None)
    control.set_ext_click_area(4)
    widgets = (icon, badge_image, badge, label, control)
    hide = lv.OBJ_FLAG.HIDDEN

    def expose(*visible):
        for widget in widgets:
            (widget.remove_flag if widget in visible else widget.add_flag)(hide)

    def overlaps():
        _, findings, _ = layout.check(app, shot(renderer))
        return [item for item in findings if item['check'] == 'widget overlap']

    for first, second, name in (
        (icon, badge_image, 'image vs image'),
        (icon, badge, 'image vs decorative box'), (icon, label, 'image vs ink'),
        (icon, control, 'image vs hit box'), (badge, label, 'decorative box vs ink'),
        (badge, control, 'decorative box vs hit box'),
    ):
        badge.set_x(28)
        expose(first)
        first_ink = ink_pixels(blank, shot(renderer, region))
        assert first_ink.getbbox(), name
        samples = Counter()
        for x in range(10, 64, 3):
            second.set_x(x)
            expose(second)
            frame = shot(renderer, region)
            if second is control:
                expected = pixels_hit(lv, control, first_ink, region)
            else:
                expected = ImageChops.logical_and(first_ink, ink_pixels(blank, frame)).getbbox() is not None
            expose(first, second)
            findings = overlaps()
            assert len(findings) <= 1, findings
            samples[expected, bool(findings)] += 1
        outcomes(samples, name)

    badge.set_x(28)
    expose(icon, badge)
    assert len(overlaps()) == 1
    layout.allow_overlap(icon, badge, 'This fixture explicitly allows its badge over the icon.')
    assert not overlaps()
    label.set_parent(icon)
    label.set_pos(6, 2)
    expose(icon, badge, label)
    assert any('ink' in item['detail'] and 'image' in item['detail'] for item in overlaps())
    pair = frozenset((icon._pointer, badge._pointer))
    badge.delete()
    assert pair not in layout.overlap_exemptions
    background.delete()


def check_layer_overlap(renderer, app):
    from ui_type import BG, S, S2, box, text

    lv, layout = renderer.lv, renderer.layout
    region = (100, 80, 340, 240)
    screen = box(app.scr, 100, 80, 240, 160, bg=BG)
    control = box(screen, 84, 32, 64, 64, bg=S)
    renderer.main.tap(control, lambda: None)
    control.set_ext_click_area(8)
    control.update_layout()
    base = shot(renderer, region)
    # This represents a non-modal layer surface that can cover controls visually
    # even if it doesn't intercept pointer events.
    toast = box(lv.layer_top(), 100, 100, 64, 64, bg=S2)
    samples = Counter()

    def findings():
        return layout.check(app, shot(renderer))[1]

    for x in range(100, 290, 5):
        toast.set_x(x)
        painted = ink_pixels(base, shot(renderer, region))
        expected = pixels_hit(lv, control, painted, region)
        samples[expected, any(item['check'] == 'layer overlap' for item in findings())] += 1
    outcomes(samples, 'layer paint vs screen hit box')

    toast.set_x(110)  # Its paint runs short of the control; its extended click area does not.
    assert not findings()
    renderer.main.tap(toast, lambda: None)
    toast.set_ext_click_area(8)
    assert len([item for item in findings() if item['check'] == 'layer overlap']) == 1
    layout.allow_overlap(toast, control, 'This fixture explicitly allows the toast over the control.')
    assert not findings()
    toast.delete()

    layer = lv.layer_top()
    layer.set_style_bg_color(lv.color_hex(S2), 0)
    layer.set_style_bg_opa(255, 0)
    assert ImageChops.difference(base, shot(renderer, region)).getbbox(), 'Expected top-layer root paint'
    assert [item['check'] for item in findings()] == ['layer overlap']
    print('top-layer root paint vs active screen target: detected')

    app.overlay = box(lv.layer_top(), 0, 0, *SIZE, bg=BG, opa=160)
    renderer.main.tap(app.overlay, lambda: None)
    panel = box(app.overlay, 140, 100, 220, 120, bg=S)
    caption = text(panel, 'Modal', 24, 24, 'body_s')
    assert not findings()
    button = box(panel, 24, 16, 100, 64, bg=S2)
    renderer.main.tap(button, lambda: None)
    assert [item['check'] for item in findings()] == ['widget overlap']
    caption.delete()
    assert not findings()
    print('modal scrim vs inactive screen: 0/2 false positives')
    app.overlay.delete()
    app.overlay = None
    layer.set_style_bg_opa(0, 0)
    screen.delete()


def check_file_footer(renderer, app):
    lv, layout = renderer.lv, renderer.layout
    tile = renderer.app.make_file_tile(app.scr, 0)
    tile.set_pos(200, 200)
    tile.remove_flag(lv.OBJ_FLAG.HIDDEN)
    art = tile.preview
    art.remove_flag(lv.OBJ_FLAG.HIDDEN)
    width, height = renderer.main.FILES_THUMB_W, renderer.main.FILES_THUMB_H
    pixels = lv.ffi.new('uint8_t[]', bytes([255]) * (width * height))
    source = lv.ffi.new('lv_image_dsc_t *')
    header = source.header
    header.magic, header.cf = 0x19, lv.COLOR_FORMAT.A8.value
    header.w, header.h, header.stride = width, height, width
    source.data, source.data_size = pixels, width * height
    lv._lvgl.lv_image_set_src(art._pointer, source)
    chip_region = tile.chip.obj
    renderer.app.draw_file_chip(chip_region, 'fixture.gcode', {'time': 120}, None, False)

    def overlaps():
        _, findings, _ = layout.check(app, shot(renderer))
        return [item for item in findings if item['check'] == 'widget overlap']

    assert not overlaps(), 'The chip belongs in the thumbnail footer'
    chip_region.set_y(56)
    findings = overlaps()
    for expected in ('image', 'decorative box'):
        assert any(item['detail'].startswith(f"'{expected} at (208, 208)'") and
                   'ink' in item['detail'] for item in findings), (expected, findings)
    print('Files chip: permitted within the footer, reported against the well and art above it')
    tile.delete()


def check_overlaps(renderer):
    lv = renderer.lv
    app = SimpleNamespace(scr=lv.obj(None), overlay=None)
    app.modal_open = lambda: app.overlay is not None
    lv.screen_load(app.scr)
    try:
        check_overlap(renderer, app)
        check_painted_overlap(renderer, app)
        check_layer_overlap(renderer, app)
        check_file_footer(renderer, app)
    finally:
        lv.screen_load(renderer.app.scr)
        app.scr.delete()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cjk-font', type=Path, help='path to the printer’s NotoSansHans-Medium.otf')
    parser.add_argument('--sweep', action='store_true', help='test additional roles and text samples')
    args = parser.parse_args()
    if args.cjk_font and not args.cjk_font.is_file():
        parser.error('--cjk-font must point to a readable font file')
    roles = ('body_s', 'body', 'label', 'caption', 'title', 'headline') if args.sweep else ('body_s',)
    with TemporaryDirectory(prefix='screens-layout-') as directory:
        work = Path(directory)
        renderer = Renderer(work)
        renderer.install(ROOT, work)

        import ui_type

        check_overlaps(renderer)
        check_wrapped(renderer)
        cases = {'Latin': ('Start print',), 'Greek': ('Ελληνικά',), 'Cyrillic': ('Привет мир',)}
        if args.sweep:
            cases['Latin'] += ('Back to print', 'Retry connection', 'Stop drying', 'gjpqy,;Qy', 'Print again',
                               'ÅÄÖ Çǧþ', 'jjjj', 'Ppy', 'Slot 2 · Charcoal PLA', 'File: Charcoal · shared slot',
                               '((()))|', 'Qqg', 'Tiếng Việt')
        for script, lines in cases.items():
            outcomes(sum((check_vertical(renderer, roles, line) for line in lines), Counter()), script)
        for name, value in (('Arabic', ACCENTED_JOB), ('Hebrew', POINTED_HEBREW_JOB.removesuffix('.gcode'))):
            outcomes(check_vertical(renderer, roles, value, filename=True), f'{name} filename fallback')
        # The firmware font is optional on the host. Use a bundled glyph above the
        # app's CJK threshold to exercise the alternate-face path on every CI run.
        ui_type.CJK = str(args.cjk_font or Path(ui_type.HERE) / 'fonts' / 'Inter-Medium.ttf')
        if args.cjk_font:
            outcomes(check_vertical(renderer, roles, '中文測試長文件'), 'Han')
            # LVGL rounds two alpha fringe pixels to the background color in this fixture.
            outcomes(check_vertical(renderer, roles, 'のテキストがすぎます'),
                     'Kana', rounding_allowance=2)
            outcomes(check_vertical(renderer, roles, '測試スプール', filename=True),
                     'CJK filename fallback')
        else:
            outcomes(check_vertical(renderer, roles, '🄰 Clear'), 'alternate Tiny TTF face')


if __name__ == '__main__':
    main()
