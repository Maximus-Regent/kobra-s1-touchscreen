"""Check the small dark markers and the two jog prompt pulses in native host pixels."""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / 'after-host'


def frame(number, prefix='r51'):
    path, = ROOT.glob(f'{prefix}-{number:02d}-*.png')
    with Image.open(path) as image:
        return image.convert('RGB')


dark = frame(74)
for x in (149, 158, 167, 176):
    assert dark.getpixel((x, 219)) == (0, 0, 0)
    assert dark.getpixel((x - 2, 219)) == (0, 0, 0)
    assert dark.getpixel((x - 5, 219)) == (149, 155, 163)

flash_levels = [frame(number).getpixel((118, 171)) for number in (83, 84, 85, 86)]
assert flash_levels == [(255, 255, 255), (0, 0, 0), (255, 255, 255), (0, 0, 0)], flash_levels

assert frame(88).getpixel((286, 168)) == (114, 145, 234)
assert frame(89).getpixel((286, 168)) == (255, 255, 255)


def qr_pixels(image, light):
    top = next(y for y in range(130, 240) if image.getpixel((674, y)) == light)
    return list(image.crop((672, top, 768, top + 96)).getdata())


qr_light = (240, 241, 243)
for number in (45, 46):
    original = qr_pixels(frame(number, 'r5'), (255, 255, 255))
    updated = qr_pixels(frame(number), qr_light)
    assert updated == [qr_light if pixel == (255, 255, 255) else pixel for pixel in original]

print('r5.1 dark rims, both Home all pulses, the paused selection ring and both QR matrices passed')
