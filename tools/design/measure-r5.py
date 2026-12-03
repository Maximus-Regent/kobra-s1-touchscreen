"""Round-three review pixel checks against round-five host or panel PNGs."""
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

DESIGN = Path(__file__).resolve().parents[1]
REVIEW = DESIGN.parent / 'review' / 'design-r3'
PANEL = DESIGN / 'after-proto'
ROOT = DESIGN / ('after-host' if sys.argv[1] == 'host' else 'after-proto')
PARTIAL = '--partial' in sys.argv[2:]
SILVER = (201, 206, 214)
WARN = (255, 195, 90)
TX3 = (138, 144, 153)
SURFACE = (28, 31, 36)


def frame(number):
    path, = ROOT.glob(f'r5-{number:02d}-*.png')
    return path, Image.open(path).convert('RGB')


def available(number):
    return not PARTIAL or any(ROOT.glob(f'r5-{number:02d}-*.png'))


def review_measure(script, path, *args):
    name = path.name if ROOT == PANEL else '../after-host/' + path.name
    result = subprocess.check_output([sys.executable, str(REVIEW / script), name, *map(str, args)], text=True)
    print(result.strip())
    return result


def has(image, box, color):
    return color in image.crop(box).getdata()


def extent(image, box, color):
    x0, y0, x1, y1 = box
    coords = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if image.getpixel((x, y)) == color]
    return (min(x for x, _ in coords), max(x for x, _ in coords)) if coords else None


def test_topbar_and_overlines():
    for number in (48, 49):
        if not available(number):
            continue
        path, image = frame(number)
        review_measure('extent.py', path, 16, 16, 672, 48)
        assert has(image, (16, 20, 115, 43), TX3)
        assert image.crop((536, 8, 784, 56)).getbbox() is None
    for number in (29, 30):
        path, image = frame(number)
        review_measure('extent.py', path, 16, 72, 412, 96)
        path_data = review_measure('extent.py', path, 132, 72, 160, 96)
        assert re.search(r' x \[13[2-4]\]', path_data), path_data
    if ROOT != PANEL:
        for number in (42, 44):
            path, _ = frame(number)
            result = review_measure('extent.py', path, 16, 72, 412, 96)
            assert re.search(r'wide gaps \[\(\d+, \d+, 16\)', result), result


def test_files_chips():
    path, files = frame(4)
    sample = review_measure('px.py', path, '149,219', '144,219', '147,219')
    assert '149,219 #000000' in sample and '144,219 #959ba3' in sample and '147,219 #565b64' in sample
    assert has(files, (144, 386, 160, 402), WARN), 'shared slot needs a warning glyph'
    assert has(files, (592, 214, 608, 230), (255, 77, 100)), 'no ABS needs a blocking glyph'
    _, mismatch = frame(58)
    assert has(mismatch, (368, 214, 384, 230), WARN), 'mismatch needs a warning glyph'
    _, group = frame(7)
    assert group.getpixel((149, 391)) == (0, 0, 0)
    if ROOT != PANEL:
        path, dark = frame(74)
        xs = [149, 158, 167, 176]
        review_measure('px.py', path, *(f'{x},219' for x in xs))
        for x in xs:
            assert dark.getpixel((x, 219)) == (0, 0, 0), (x, 'dark fill')
            assert dark.getpixel((x - 2, 219)) == (86, 91, 100), (x, 'one winding')
            assert dark.getpixel((x - 5, 219)) == (149, 155, 163), (x, 'silver rim')


def test_action_and_progress():
    _, mismatch = frame(14)
    assert not has(mismatch, (764, 117, 800, 165), WARN)
    _, loading = frame(60)
    min_x, max_x = extent(loading, (136, 454, 544, 458), TX3)
    feed_width = max_x - min_x + 1
    assert 204 <= feed_width <= 388, feed_width
    print(f'Feeding underline {feed_width}/408 px while busy')
    for box in ((136, 404, 544, 430), (136, 430, 544, 450)):
        color = (255, 255, 255) if box[1] == 404 else (185, 190, 198)
        left, right = extent(loading, box, color)
        assert abs((left + right) / 2 - 340) <= 2, (left, right)
    _, runout = frame(57)
    assert has(runout, (264, 428, 440, 451), WARN), 'runout action caption must be amber'
    _, disabled = frame(40)
    assert has(disabled, (232, 405, 251, 443), (92, 98, 107)), 'disabled play glyph needs TXOFF'
    _, loaded = frame(63)
    assert has(loaded, (670, 350, 684, 378), SILVER), 'idle loaded slot needs silver dot'
    if ROOT != PANEL:
        _, cap = frame(77)
        left, right = extent(cap, (136, 454, 544, 458), TX3)
        assert 386 <= right - left + 1 <= 388, (left, right)
        _, complete = frame(78)
        assert not has(complete, (136, 454, 544, 458), TX3), 'busy underline remained after completion'
        _, hot = frame(82)
        left, right = extent(hot, (136, 454, 544, 458), TX3)
        assert 203 <= right - left + 1 < 388, (left, right)
        _, skeleton = frame(53)
        for x in (392, 524, 656):
            assert skeleton.getpixel((x + 32, 186)) == SURFACE
        for x in (120, 456):
            assert skeleton.getpixel((x + 50, 344)) == SURFACE


def test_filament_accents():
    for number in range(65, 74):
        if not available(number):
            continue
        _, image = frame(number)
        surface, mark = {
            2: ((605, 336, 609, 372), (670, 350, 766, 379)),    # Home
            0: ((30, 344, 200, 353), (640, 132, 780, 156)),      # Print
            1: ((284, 109, 289, 258), (305, 244, 432, 285)),     # Filament
        }[number % 3]
        for box in (surface, mark):
            assert has(image, box, SILVER), (number, box, 'silver accent')
            assert not has(image, box, WARN), (number, box, 'reserved amber')
        swatch = {2: (625, 338, 654, 369), 0: (533, 111, 577, 153), 1: (332, 117, 403, 191)}[number % 3]
        pixels = image.crop(swatch).getdata()
        if number <= 67:
            assert any(r > 180 and g > 145 and 0 < b < 110 for r, g, b in pixels), number
        elif number <= 70:
            assert any(r > 180 and 70 < g < 155 and 0 < b < 90 for r, g, b in pixels), number
        else:
            assert any(9 < r < 48 and 9 < g < 48 and 9 < b < 48 for r, g, b in pixels), number


test_topbar_and_overlines()
test_files_chips()
test_action_and_progress()
test_filament_accents()
print(f'Round-five pixel checks passed for {ROOT.name}' + (' (available frames)' if PARTIAL else ''))
