#!/usr/bin/env python3
"""Check that the screenshot audit distinguishes transparent padding from clipped ink."""

from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from screens import ROOT, SIZE, Renderer


def check_descender(renderer):
    from ui_type import BG, box, text

    lv, layout = renderer.lv, renderer.layout
    background = box(lv.layer_top(), 200, 300, 150, 26, bg=BG)
    container = box(background, 0, 0, 150, 24)
    label = text(container, 'Start print', 0, 0, 'body_s')

    def probe():
        container.update_layout()
        clip = layout.rect(container)
        findings = []
        layout.label(label, clip, lambda check, *_args: findings.append(check))
        lv._lvgl.lv_refr_now(lv.ffi.NULL)
        pixels = bytes(lv.ffi.buffer(renderer.framebuffer))
        image = Image.frombytes('RGB', SIZE, pixels, 'raw', 'BGRX')
        return findings, image.crop((200, 300, 350, 326))

    findings, fit = probe()
    assert not findings, findings

    container.set_height(26)
    findings, extra_room = probe()
    assert not findings, findings
    assert ImageChops.difference(fit, extra_room).getbbox() is None

    container.set_height(23)
    findings, clipped = probe()
    assert findings == ['text clipping'], findings
    damage = ImageChops.difference(fit, clipped).getbbox()
    assert damage is not None and damage[1:4:2] == (23, 24), damage


if __name__ == '__main__':
    with TemporaryDirectory(prefix='screens-layout-') as directory:
        work = Path(directory)
        renderer = Renderer(work)
        renderer.install(ROOT, work)
        check_descender(renderer)
    print('Transparent padding fits and a 1 px ink clip is reported')
