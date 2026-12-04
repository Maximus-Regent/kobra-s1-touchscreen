#!/usr/bin/env python3
"""Check the screenshot audit against actual host framebuffer changes and hit tests."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from screens import ROOT, SIZE, Renderer


def shot(renderer, rect=None):
    lv = renderer.lv
    lv._lvgl.lv_refr_now(lv.ffi.NULL)
    pixels = bytes(lv.ffi.buffer(renderer.framebuffer))
    image = Image.frombytes('RGB', SIZE, pixels, 'raw', 'BGRX')
    return image.crop(rect) if rect else image


def ink_pixels(blank, frame):
    r, g, b = ImageChops.difference(blank, frame).split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b).point([0] + [255] * 255, '1')


def outcomes(samples, label, *, rounding_allowance=0):
    bad = samples[True, False]
    extra = samples[False, True]
    positives = bad + samples[True, True]
    negatives = extra + samples[False, False]
    assert positives and negatives, (label, samples)
    print(f'{label}: {bad}/{positives} missed, {extra}/{negatives} false positives')
    assert bad == 0 and extra <= rounding_allowance, (label, samples)


def check_vertical(renderer, roles, value, *, fallback=False):
    from ui_type import BG, T, box, text, font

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
        label = text(parent, value, 20, 40, role)
        background.update_layout()
        label_y = label.get_y()
        reference = shot(renderer, region)
        assert ImageChops.difference(blank, reference).getbbox(), (role, value)
        descriptor = lv.ffi.new('lv_font_glyph_dsc_t *')
        face = font(T[role][0], 'cjk' if fallback else T[role][1])._pointer
        for char in value:
            if char.isspace():
                continue
            assert lv._lvgl.lv_font_get_glyph_dsc(face, descriptor, ord(char), 0), char
            assert not descriptor.is_placeholder, char

        # Move only the parent's edge across ink. Keep the label stationary in the framebuffer.
        for edge in ('top', 'bottom'):
            for distance in range(0, 65):
                top = 40 + distance if edge == 'top' else 0
                bottom = 40 + distance if edge == 'bottom' else 180
                parent.set_pos(0, top)
                parent.set_height(bottom - top or 1)
                label.set_y(label_y - top)
                background.update_layout()
                checks = []
                layout.label(label, layout.rect(parent), lambda check, *_: checks.append(check))
                actual = shot(renderer, region)
                lost = ImageChops.difference(reference, actual).getbbox() is not None
                found = 'text clipping' in checks
                samples[lost, found] += 1
                if lost != found:
                    mismatches.append((role, edge, distance, checks))
        label.delete()
    background.delete()
    if mismatches:
        print(f'{value!r} mismatches: {mismatches[:12]}')
    return samples


def check_overlap(renderer):
    from ui_type import BG, S, box, text

    lv, layout = renderer.lv, renderer.layout
    background = box(lv.layer_top(), 200, 200, 360, 180, bg=BG)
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
        _, findings, _ = layout.check(renderer.app, shot(renderer))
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
    button.delete()
    assert not layout.overlap_exemptions
    background.delete()
    for tag in ('ink vs ink', 'ink vs hit box', 'hit box vs hit box'):
        outcomes(Counter({(lost, found): samples[tag, lost, found]
                          for lost in (True, False) for found in (True, False)}), tag)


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

        check_overlap(renderer)
        cases = {'Latin': ('Start print',), 'Greek': ('Ελληνικά',), 'Cyrillic': ('Привет мир',)}
        if args.sweep:
            cases['Latin'] += ('Back to print', 'Retry connection', 'Stop drying', 'gjpqy,;Qy', 'Print again',
                               'ÅÄÖ Çǧþ', 'jjjj', 'Ppy', 'Slot 2 · Charcoal PLA', 'File: Charcoal · shared slot',
                               '((()))|', 'Qqg', 'Tiếng Việt')
        for script, lines in cases.items():
            outcomes(sum((check_vertical(renderer, roles, line) for line in lines), Counter()), script)
        # The firmware font is optional on the host. Use a bundled glyph above the
        # app's CJK threshold to exercise the alternate-face path on every CI run.
        ui_type.CJK = str(args.cjk_font or Path(ui_type.HERE) / 'fonts' / 'Inter-Medium.ttf')
        if args.cjk_font:
            outcomes(check_vertical(renderer, roles, '中文測試長文件', fallback=True), 'Han')
            # LVGL rounds two alpha fringe pixels to the background color in this fixture.
            outcomes(check_vertical(renderer, roles, 'のテキストがすぎます', fallback=True),
                     'Kana', rounding_allowance=2)
        else:
            outcomes(check_vertical(renderer, roles, '🄰 Clear', fallback=True), 'alternate Tiny TTF face')


if __name__ == '__main__':
    main()
