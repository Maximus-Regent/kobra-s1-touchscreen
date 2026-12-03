"""Check the r4 framebuffer matrix and update the review index."""
import os
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image

DESIGN = Path(__file__).resolve().parents[1]
PANEL = DESIGN / 'after-proto'
HOST = DESIGN / 'after-host'
INDEX = PANEL / 'README.md'


def capture_order():
    env = dict(os.environ)
    env.pop('KOBRA_R4_HOST', None)
    scenario = subprocess.check_output(
        [sys.executable, str(DESIGN / 'tools/r4_scenarios.py'), 'all'], env=env, text=True
    )
    return ['r4-01-first-frame', *re.findall(
        r'^(?:shot |capture_hold \d+ \d+ |wake \d+ \d+ )(r4-[\w-]+)$', scenario, re.M
    )]


def check_frames(directory, names):
    frames = [directory / (name + '.png') for name in names]
    for path in frames:
        with Image.open(path) as image:
            assert image.size == (800, 480), (path.name, image.size)
            image.verify()
    for before, after in zip(frames, frames[1:]):
        result = subprocess.run(['cmp', '-s', before, after], check=False)
        assert result.returncode == 1, (before.name, after.name, result.returncode)
    return frames


def check_layout(directory):
    def opened(name):
        return Image.open(directory / f'r4-{name}.png').convert('RGB')

    def extent(image, bounds, matches):
        x0, y0, x1, y1 = bounds
        pixels = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if matches(image.getpixel((x, y)))]
        if not pixels:
            raise AssertionError(f'no ink in {bounds}')
        xs, ys = zip(*pixels)
        return min(xs), min(ys), max(xs), max(ys)

    white = lambda rgb: min(rgb) > 180
    heat = opened('29-print-heating')
    digits = extent(heat, (16, 105, 169, 211), white)
    degree = extent(heat, (173, 105, 222, 161), white)
    assert abs(digits[1] - degree[1]) <= 1, (digits, degree)

    paused = opened('57-paused-runout')
    warn = (255, 195, 90)
    assert paused.getpixel((555, 107)) == warn
    assert paused.getpixel((555, 134)) == (0, 0, 0)

    gray = (138, 144, 153)
    heated = opened('59-filament-loading-progress')
    filled = sum(heated.getpixel((x, 455)) == gray for x in range(136, 544))
    assert abs(filled - 204) <= 3, filled
    offline = opened('48-offline')
    clock = extent(offline, (528, 17, 682, 46), lambda rgb: min(rgb) > 85)
    assert 650 <= clock[2] <= 655, clock

    cjk = opened('52-files-cjk')
    latin_second = extent(cjk, (356, 436, 556, 460), white)
    mixed_second = extent(cjk, (580, 436, 780, 460), white)
    print('Second line ink bounds, Latin / CJK and Latin:', latin_second, mixed_second)
    latin_suffix = extent(cjk, (490, 436, 528, 460), white)
    cjk_suffix = extent(cjk, (604, 436, 636, 460), white)
    assert abs(latin_suffix[3] - cjk_suffix[3]) <= 1, (latin_suffix, cjk_suffix)

    for name in ('45-print-failed', '46-printer-stopped'):
        qr_area = extent(opened(name), (670, 138, 780, 256), white)
        assert (qr_area[0], qr_area[2]) == (672, 767), (name, qr_area)
    try:
        from zxingcpp import read_barcode
    except ImportError:
        return
    for name in ('45-print-failed', '46-printer-stopped'):
        result = read_barcode(opened(name).crop((666, 129, 778, 258)))
        assert result and result.text == 'http://192.0.2.147:7125/server/files/klippy.log', name
    print('Both Klipper log QR codes decode to the fixture LAN URL.')


def publish(names, partial=False):
    available = [name for name in names if (PANEL / (name + '.png')).is_file()]
    check_frames(PANEL, available if partial else names)
    if not partial:
        check_layout(PANEL)
    summary = (
        f'{len(available)} of {len(names)} physical framebuffer captures are available. The headless run covers every state.'
        if partial else f'{len(names)} verified 800×480 physical framebuffer captures, in capture order.'
    )
    header = [
        '# Round 4 prototype captures', '',
        summary, '',
        'The panel runner uses the isolated :7199 fixture, compares successive PNGs with `cmp`, and',
        'verifies exactly one deployed screen app before releasing the FIFO lock.', '',
        'Run `tools/cap_r4.sh all` in WSL. It prepares files locally and stages them to the printer only after',
        'acquiring the lock. The runner accepts `browse`, `printing`, `finish` and `system` for targeted repeats.', '',
        '| State | Physical panel | Headless LVGL |', '|---|---|---|',
    ]
    for name in names:
        title = name.split('-', 2)[2].replace('-', ' ')
        filename = name + '.png'
        panel = f'[{filename}]({filename})' if name in available else 'Pending'
        host = f'[{filename}](../after-host/{filename})' if (HOST / filename).exists() else '—'
        header.append(f'| {title} | {panel} | {host} |')
    old = INDEX.read_text(encoding='utf-8')
    old = old[old.index('# Round 3 prototype captures'):]
    INDEX.write_text('\n'.join(header) + '\n\n' + old, encoding='utf-8')

    for name, crop, out in (
        ('r4-02-home.png', (112, 64, 416, 468), 'r4-hero-1x.png'),
        ('r4-04-files.png', (352, 136, 552, 236), 'r4-files-thumb-1x.png'),
    ):
        if (PANEL / name).is_file():
            with Image.open(PANEL / name) as frame:
                frame.crop(crop).save(DESIGN / 'evidence' / out)


if __name__ == '__main__':
    names = capture_order()
    assert len(names) == len(set(names)), 'duplicate scenario names'
    if sys.argv[1:] == ['host']:
        check_frames(HOST, names)
        check_layout(HOST)
    elif sys.argv[1:] == ['partial']:
        publish(names, partial=True)
        print('Published currently available panel frames')
        raise SystemExit(0)
    elif not sys.argv[1:]:
        publish(names)
    else:
        raise SystemExit('usage: index-r4.py [host|partial]')
    print(f'{len(names)} frames verified')
