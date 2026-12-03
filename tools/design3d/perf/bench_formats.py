"""Measure panel frame formats using the stock fbdev setup at (104, 52)."""
import argparse
import json
import os
import resource
import statistics
import sys
import time
import zlib
from pathlib import Path

sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
import lvgl as lv


FLASH = Path('/useremain/tmp/design3d/packs')
WIDTH, HEIGHT = 320, 428
PIXELS = {'xrgb8888': 4, 'rgb888': 3, 'rgb565': 2, 'a8': 1, 'argb8888': 4}


def rss():
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith('VmRSS:'):
            return int(line.split()[1])
    raise RuntimeError('VmRSS unavailable')


def stats(values):
    ordered = sorted(values)
    return [round(statistics.median(ordered), 3), round(ordered[(9 * len(ordered) - 1) // 10], 3)]


def snapshot(name):
    destination = Path(os.environ.get('KOBRA_RESULTS', '.')) / f'{name}.bgra.z'
    compressor = zlib.compressobj(1)
    with open('/dev/fb0', 'rb', buffering=0) as panel, destination.open('wb') as out:
        remaining = 800 * 480 * 4
        while remaining:
            block = panel.read(min(remaining, 65536))
            if not block:
                raise OSError('short framebuffer read')
            out.write(compressor.compress(block))
            remaining -= len(block)
        out.write(compressor.flush())


class Buffer:
    def __init__(self, capacity):
        self.pixels = bytearray(capacity)
        self.pointer = lv.ffi.from_buffer('uint8_t[]', self.pixels)
        self.dsc = lv.ffi.new('lv_image_dsc_t *')
        self.dsc.header.magic = 0x19
        self.dsc.data = self.pointer

    def load(self, path, fmt, width, height, compressed=False, cold=False):
        stride = width * PIXELS[fmt]
        size = stride * height
        self.dsc.header.cf = getattr(lv.COLOR_FORMAT, fmt.upper()).value
        self.dsc.header.w = width
        self.dsc.header.h = height
        self.dsc.header.stride = stride
        self.dsc.data_size = size
        with path.open('rb', buffering=0) as src:
            if cold:
                os.posix_fadvise(src.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            start = time.perf_counter_ns()
            if compressed:
                data = src.read()
            else:
                count = src.readinto(memoryview(self.pixels)[:size])
                if count != size:
                    raise ValueError(f'short frame: {path}')
            read_ms = (time.perf_counter_ns() - start) / 1e6
        decode_ms = 0
        if compressed:
            start = time.perf_counter_ns()
            self.pixels[:size] = zlib.decompress(data)
            decode_ms = (time.perf_counter_ns() - start) / 1e6
        return read_ms, decode_ms

    def show(self, image):
        lv._lvgl.lv_image_set_src(image._pointer, self.dsc)
        image.invalidate()


def setup():
    lv.init()
    display = lv.linux_fbdev_create()
    lv.linux_fbdev_set_file(display, '/dev/fb0')
    display.set_rotation(lv.DISPLAY_ROTATION._180)
    screen = lv.obj(None)
    screen.remove_style_all()
    screen.set_style_bg_color(lv.color_hex(0), 0)
    screen.set_style_bg_opa(255, 0)
    screen.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
    image = lv.image(screen)
    image.set_pos(104, 52)
    image.set_size(WIDTH, HEIGHT)
    image.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
    lv.screen_load(screen)
    lv.refr_now(display)
    return display, image


def measure(args):
    if Path('/tmp/panel.lock/owner').read_text().split()[0] != 'design3d':
        raise RuntimeError('requires the design3d panel lock')
    directory = FLASH / ('argb-masks' if args.mask == 'argb8888' else args.format)
    manifest = json.loads((directory / 'manifest.json').read_text())
    frames = manifest['frames']
    display, image = setup()
    draw_header = display.get_buf_active()._pointer.header
    initial_rss = rss()
    initial_cache = bool(lv.image_cache_is_enabled())
    png = args.format == 'png'
    if args.cache:
        lv.image_cache_resize(args.cache * WIDTH * HEIGHT * 4 + 4096, True)
    elif initial_cache:
        lv.image_cache_resize(0, True)
    buffers = None if png else [Buffer(WIDTH * HEIGHT * PIXELS[args.format.split('-')[0]]) for _ in range(2)]
    masks = []
    if args.mask:
        for slot, color in enumerate((0xffffff, 0x20ff40, 0x2080ff, 0xffa520), 1):
            child = lv.image(image)
            child.set_style_image_recolor(lv.color_hex(color), 0)
            child.set_style_image_recolor_opa(255, 0)
            child.set_blend_mode(lv.BLEND_MODE.ADDITIVE)
            capacity = max(f['spool_masks'][str(slot)]['w'] * f['spool_masks'][str(slot)]['h'] for f in frames)
            masks.append((child, [Buffer(capacity * PIXELS[args.mask]) for _ in range(2)]))

    def show(index, bank, cold=False):
        start = time.perf_counter_ns()
        path = directory / frames[index]['light_on']
        read_ms = decode_ms = 0
        if png:
            image.set_src(str(path))
        else:
            buf = buffers[bank]
            read_ms, decode_ms = buf.load(path, args.format.split('-')[0], WIDTH, HEIGHT,
                                         args.format.endswith('-zlib'), cold)
            buf.show(image)
        for slot, (child, pair) in enumerate(masks, 1):
            info = frames[index]['spool_masks'][str(slot)]
            buf = pair[bank]
            buf.load(directory / info['file'], args.mask, info['w'], info['h'])
            buf.show(child)
            child.set_pos(info['x'], info['y'])
        ready = time.perf_counter_ns()
        lv.refr_now(display)
        finish = time.perf_counter_ns()
        return ((ready - start) / 1e6, (finish - ready) / 1e6, (finish - start) / 1e6, read_ms, decode_ms)

    for n in range(len(frames)):
        (directory / frames[n]['light_on']).read_bytes()
    count = min(args.cache, len(frames)) if args.hot else len(frames)
    for n in range(count if args.hot else 2):
        show(n, n % 2)
    samples, memory = [], []
    cpu = time.process_time()
    start = time.monotonic()
    deadline = start + 4
    while time.monotonic() < deadline:
        n = len(samples)
        samples.append(show(n % count, n % 2))
        if n % 8 == 0:
            memory.append(rss())
    wall = time.monotonic() - start
    cpu_pct = (time.process_time() - cpu) * 100 / wall
    after_rss = rss()
    peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    read_temp = bytearray(WIDTH * HEIGHT * 4)
    cold, warm, png_decode = [], [], []
    if not args.mask and not args.cache:
        for frame in frames[:20]:
            path = directory / frame['light_on']
            with path.open('rb', buffering=0) as src:
                os.posix_fadvise(src.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                start = time.perf_counter_ns()
                src.readinto(read_temp)
                cold.append((time.perf_counter_ns() - start) / 1e6)
                src.seek(0)
                start = time.perf_counter_ns()
                src.readinto(read_temp)
                warm.append((time.perf_counter_ns() - start) / 1e6)
        if png:
            # The generated binding treats the decoder state as opaque. Subtract paired
            # cached refreshes of the same image to estimate decode plus cache insertion.
            lv.image_cache_resize(2 * WIDTH * HEIGHT * 4 + 4096, True)
            for index in range(20):
                uncached = show(index, 0)[1]
                image.invalidate()
                start = time.perf_counter_ns()
                lv.refr_now(display)
                cached = (time.perf_counter_ns() - start) / 1e6
                png_decode.append(max(0, uncached - cached))
            lv.image_cache_resize(0, True)
    if not args.cache:
        suffix = args.mask or args.format
        for n in (0, 17):
            show(n, 0)
            snapshot(f'design3d-{suffix}-f{n:03d}')
    result = dict(format=args.format, mask=args.mask, initial_cache=initial_cache,
                          cache_enabled=bool(lv.image_cache_is_enabled()), cache_frames=args.cache,
                          hot=args.hot, frames=len(samples), seconds=round(wall, 3),
                          fps=round(len(samples) / wall, 2), cpu_pct=round(cpu_pct, 1),
                          rss_kib=[initial_rss, after_rss, max(memory), peak_rss], display_cf=display.get_color_format(),
                          color_depth=getattr(lv, 'COLOR_DEPTH', None), draw_stride=draw_header.stride,
                          draw_height=draw_header.h, draw_cf=draw_header.cf,
                          ms=dict(zip(('load_show', 'refr_now', 'total', 'read', 'inflate'), map(stats, zip(*samples)))),
                          cold_read_ms=stats(cold) if cold else None, warm_read_ms=stats(warm) if warm else None,
                          png_decode_ms=stats(png_decode) if png_decode else None,
                          bytes_72={k: round(sum((directory / f[k]).stat().st_size for f in frames) * 72 / len(frames))
                                    for k in ('light_on', 'light_off')},
                          mask_bytes_72=round(sum((directory / m['file']).stat().st_size for f in frames
                                                  for m in f['spool_masks'].values()) * 72 / len(frames)))
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('format')
    parser.add_argument('--mask', choices=('a8', 'argb8888'))
    parser.add_argument('--cache', type=int, default=0)
    parser.add_argument('--hot', action='store_true')
    measure(parser.parse_args())
