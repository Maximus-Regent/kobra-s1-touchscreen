#!/usr/bin/env python3
"""Capture and validate every consecutive hero presentation in a panel run."""
import argparse
import hashlib
import json
import mmap
from pathlib import Path
import time

from hero_layout import HOME_HERO_RECT

STRIDE = 800 * 4
X, Y, BOX_W, BOX_H = HOME_HERO_RECT
BOX_X, BOX_Y = 800 - X - BOX_W, 480 - Y - BOX_H
FRAME_SIZE = BOX_W * BOX_H * 4
TRACE_ROWS = 8
LINE_NS = 26240


def digest(data):
    return hashlib.sha256(data).hexdigest()


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--count', type=int, default=220)
parser.add_argument('--trace', type=Path, required=True)
parser.add_argument('--assets', type=Path, default=Path('boot-assets'))
parser.add_argument('--fixture', type=Path, help='File-backed host fixture without physical timestamps')
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()

count = int((args.assets / 'hero.index').read_text().split()[1])
with (args.assets / 'hero.raw').open('rb') as hero:
    hashes = [digest(hero.read(FRAME_SIZE)) for _ in range(count)]
_, _, dirty_top, _, dirty_height = (args.assets / 'hero.damage').read_text().split()
dirty_top, dirty_height = int(dirty_top), int(dirty_height)

args.trace.with_suffix('.ready').touch()
deadline = time.monotonic() + 145
while not args.trace.exists():
    if time.monotonic() >= deadline:
        raise SystemExit('Player trace did not start')
    time.sleep(.015)
rows, failed, late, last_index = [], 0, 0, 0
with args.trace.open() as trace, open(args.fixture or '/dev/fb0', 'rb') as fb_file:
    with mmap.mmap(fb_file.fileno(), STRIDE * 480, prot=mmap.PROT_READ) as fb:
        while len(rows) < args.count and time.monotonic() < deadline:
            start = trace.tell()
            line = trace.readline()
            if not line.endswith('\n'):
                trace.seek(start)
                time.sleep(.004)
                continue
            index, vblank, done, *times = map(int, line.split())
            pixels = b''.join(fb[y * STRIDE + BOX_X * 4:y * STRIDE + (BOX_X + BOX_W) * 4]
                              for y in range(BOX_Y, BOX_Y + BOX_H))
            observed = digest(pixels)
            now = time.monotonic_ns()
            expected = hashes[index]
            consecutive = index == (last_index + 1) % count
            failed += observed != expected or not consecutive
            checks = [vblank + (BOX_Y + dirty_top + part * TRACE_ROWS) * LINE_NS - stamp
                      for part, stamp in enumerate(times)]
            if len(checks) != (dirty_height + TRACE_ROWS - 1) // TRACE_ROWS:
                raise SystemExit('missing physical scanline timestamps')
            minimum = min(checks)
            late += args.fixture is None and minimum <= 0
            rows.append(dict(index=index, observed=observed, expected=expected, min_scanline_margin_ns=minimum,
                             vblank=vblank, copy_done=done, captured=now, consecutive=consecutive))
            last_index = index
            if len(rows) % 20 == 0:
                with open('/proc/meminfo') as memory:
                    available = next(int(line.split()[1]) for line in memory if line.startswith('MemAvailable:'))
                if available <= 61440:
                    raise SystemExit(f'Available RAM crossed the guard: {available} KiB')

result = dict(physical_scanline_check=args.fixture is None, captures=len(rows), mismatched_or_skipped=failed, scanline_deadline_misses=late,
              min_scanline_margin_ns=min((row['min_scanline_margin_ns'] for row in rows), default=None))
args.output.write_text(json.dumps({'summary': result, 'captures': rows}, indent=2) + '\n')
print(json.dumps(result))
raise SystemExit(int(len(rows) < args.count or failed != 0 or late != 0))
