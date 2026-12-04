"""Check the shipped Home face against a scalar projection and LVGL's additive output.

Run with the same host LVGL and hero codec as tools/tests/screens.py.
"""
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops


ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'tools/tests'))
from screens import Renderer, SIZE, printer_state


STATUSES = (
    ('ready', 0, 0, None),
    ('paused', 0, 0, None),
    ('error', 0, 0, None),
    ('runout', 0, 0, None),
    ('offline', 0, 0, None),
    ('heating', 150, 71, None),
    ('printing', 0, 0, None),
    ('printing', 42, 42, 0x0086D6),
    ('printing', 100, 100, None),
)


def reference_tile(face, pose, gain, uv):
    """Recompute RGB from the baked footprint and packed UVs without native code."""
    address, width, height = face.poses[pose]
    offset = address - face.address
    unit = 255 if (width, height) == (200, 120) else 256
    output = bytearray(len(gain) * 3)
    for pixel, opacity in enumerate(gain):
        if not opacity:
            continue
        u = uv[2 * pixel] * (width - 1)
        v = uv[2 * pixel + 1] * (height - 1)
        if unit == 256:
            u += (u + 128) // 256
            v += (v + 128) // 256
        x, fx = divmod(u, unit)
        y, fy = divmod(v, unit)
        left = offset + 3 * (y * width + x)
        right = left + (3 if fx else 0)
        row = 3 * width if fy else 0
        for rgb, bgr in enumerate((2, 1, 0)):
            top = face.texture[left + bgr] * (unit - fx) + face.texture[right + bgr] * fx
            bottom = face.texture[left + row + bgr] * (unit - fx) + face.texture[right + row + bgr] * fx
            sample = (top * (unit - fy) + bottom * fy + unit ** 2 // 2) // unit ** 2
            output[pixel * 3 + rgb] = (sample * opacity + 127) // 255
    return output


def check_uv_bounds(directory):
    sizes = json.loads((ROOT / 'app/status_faces/manifest.json').read_text())['footprints']
    executable = directory / 'check-display-bounds'
    subprocess.run([
        'cc', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
        '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
        str(Path(__file__).with_name('check-display-bounds.c')),
        str(ROOT / 'native/hero_display/hero_display.c'), '-o', str(executable),
    ], check=True)
    subprocess.run([str(executable), *(f'{w}x{h}' for w, h in [*sizes, (2, 2), (128, 128)])], check=True)


def run(directory):
    check_uv_bounds(directory)
    renderer = Renderer(directory)
    renderer.install(ROOT, directory)
    app, lv = renderer.app, renderer.lv
    from hero_layout import HOME_HERO_RECT

    renderer.state(printer_state())
    app.nav('home')
    renderer.shot('display-proof-preflight', 'home')
    hero = app.current.hero3d
    hero.suspend()
    assert hero.shows_display_status
    origin_x, origin_y = HOME_HERO_RECT[:2]

    def capture(rect):
        lv._lvgl.lv_refr_now(lv.ffi.NULL)
        image = Image.frombytes('RGB', SIZE, bytes(lv.ffi.buffer(renderer.framebuffer)), 'raw', 'BGRX')
        return image.crop(rect)

    visible, exact = 0, 0
    command_version = app.moon.command_version
    for pose, light in product(range(hero.assets.count), (False, True)):
        hero.set_display_status(None)
        hero.position = pose
        app.moon.light = light
        key = hero._frame_key()
        if hero.shown.key != key:
            decoded = hero.frames.read_contact(key)
            assert decoded is not None and decoded.error is None, (pose, light, decoded)
            hero._publish(decoded)
        assert hero.frame == pose and hero.variant is light
        layer = hero.shown.display
        if layer is None:
            hero.set_display_status(STATUSES[0])
            assert not hero.shows_display_status
            continue
        visible += 1
        (x, y, width, height), gain, uv = layer
        rect = (origin_x + x, origin_y + y, origin_x + x + width, origin_y + y + height)
        base = capture(rect)
        for status in STATUSES:
            assert hero.set_display_status(status) and hero.shows_display_status
            face, _, tile = hero._display_buffers
            reference = reference_tile(face, pose, gain.data[:width * height], uv.data)
            native = Image.frombytes('RGB', (width, height), tile.data[:width * height * 4], 'raw', 'BGRX')
            assert native.tobytes() == reference, (pose, light, status, 'projection')
            expected = ImageChops.add(base, native)
            assert ImageChops.difference(capture(rect), expected).getbbox() is None, (pose, light, status, 'blend')
            exact += 1
    assert hero.assets.count * 2 == 144 and visible == 72 and exact == 72 * len(STATUSES)
    assert app.moon.command_version == command_version and not renderer.network_attempts
    archive = hero._display_buffers[0].archive
    hero.image.delete()
    assert archive.closed
    print(f'PASS {exact} exact native projections and LVGL blends across {visible} visible poses')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='kobra-display-proof-') as work:
        run(Path(work))
