"""Stress the production loader and all four additive masks on the panel."""
import json
import resource
import time
from pathlib import Path

from bench_formats import lv, rss, stats
from hero3d import Hero3D


if Path('/tmp/panel.lock/owner').read_text().split()[0] != 'design3d':
    raise SystemExit('requires the design3d panel lock')

lv.init()
display = lv.linux_fbdev_create()
lv.linux_fbdev_set_file(display, '/dev/fb0')
display.set_rotation(lv.DISPLAY_ROTATION._180)
screen = lv.obj(None)
screen.remove_style_all()
screen.set_style_bg_color(lv.color_hex(0), 0)
screen.set_style_bg_opa(255, 0)
screen.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
lv.screen_load(screen)
lv.refr_now(display)
before_rss = rss()
hero = Hero3D('.', display, None, lambda: True, lambda: True, lambda: False)
hero.set_gates([{'c': c, 'ok': True} for c in (0xffffff, 0x20ff40, 0x2080ff, 0xffa520)])
assert hero.attach(screen, 104, 52)
lv.refr_now(display)
for base, masks in hero.assets.frames:
    Path(base[True][0]).read_bytes()
    for mask in masks:
        if mask:
            Path(mask[0]).read_bytes()

decode_times = []
mask_times = []
mask_expand_times = []
decode = hero.inflater.decode


def timed_decode(size, output, expected=None):
    start = time.perf_counter_ns()
    decode(size, output, expected)
    if expected is None:
        decode_times.append((time.perf_counter_ns() - start) / 1e6)


def timed(fn, samples):
    def measure(*args):
        start = time.perf_counter_ns()
        result = fn(*args)
        samples.append((time.perf_counter_ns() - start) / 1e6)
        return result

    return measure


hero.inflater.decode = timed_decode
for bank in hero.masks:
    for mask in bank:
        if mask is not None:
            if hero.assets.mask_compressed:
                mask.load_alpha = timed(mask.load_alpha, mask_times)
                mask.expand_alpha = timed(mask.expand_alpha, mask_expand_times)
            else:
                mask.load = timed(mask.load, mask_times)
load, draw, mask_load, mask_expand = [], [], [], []
cpu = time.process_time()
start = time.monotonic()
while time.monotonic() < start + 4:
    hero.position = (len(load) + 1) % hero.assets.count
    mask_first, expand_first = len(mask_times), len(mask_expand_times)
    a = time.perf_counter_ns()
    assert hero._present()
    b = time.perf_counter_ns()
    lv.refr_now(display)
    load.append((b - a) / 1e6)
    draw.append((time.perf_counter_ns() - b) / 1e6)
    mask_load.append(sum(mask_times[mask_first:]))
    mask_expand.append(sum(mask_expand_times[expand_first:]))
wall = time.monotonic() - start
cpu_pct = (time.process_time() - cpu) / wall * 100
print(json.dumps(dict(native=hero.inflater.native is not None, frames=len(load), seconds=round(wall, 3),
                      fps=round(len(load) / wall, 2), cpu_pct=round(cpu_pct, 1),
                      rss_kib=[before_rss, rss(), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss],
                      decode_ms=stats(decode_times), load_ms=stats(load), draw_ms=stats(draw),
                      mask_load_ms=stats(mask_load), mask_inflate_copy_ms=stats(mask_expand))), flush=True)
