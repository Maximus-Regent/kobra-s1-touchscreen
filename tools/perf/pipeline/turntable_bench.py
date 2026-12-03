"""Measure the actual LVGL renderer with a 304x404 turntable on the printer."""
import argparse
import hashlib
import json
import resource
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from bench_memory import require_headroom
from panel_bench import require_panel_lock, rss_kib, use_kms_transfer


def percentiles(samples):
    ordered = sorted(samples)
    return [round(statistics.median(ordered), 3), round(ordered[(95 * len(ordered) - 1) // 100], 3)]


def run(args):
    require_panel_lock()
    min_available = require_headroom()
    sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
    import lvgl as lv
    from turntable import Turntable

    lv.init()
    display = lv.linux_fbdev_create()
    lv.linux_fbdev_set_file(display, '/dev/fb0')
    display.set_rotation(lv.DISPLAY_ROTATION._180)
    pipeline = None
    if args.flush in ('drm', 'drm-direct', 'drm-copy'):
        if args.flush != 'drm':
            use_kms_transfer(args.flush == 'drm-direct')
        from fbdev_180 import DisplayPipeline

        pipeline = DisplayPipeline(lv, display, 800, 480)
        if pipeline.scanout is None:
            raise RuntimeError('Expected DRM turntable scanout')
    elif args.flush:
        from fb_experiment import install
        resources = install(lv, SimpleNamespace(disp=display), args.flush, 'partial')
    screen = lv.obj(None)
    screen.remove_style_all()
    screen.set_style_bg_color(lv.color_hex(0x101318), 0)
    screen.set_style_bg_opa(255, 0)
    image = lv.image(screen)
    image.set_pos(160, 60)
    lv.screen_load(screen)
    lv.refr_now(display)
    count = len(list((args.asset_dir / 'light_off').glob('f[0-9][0-9][0-9].png')))
    empty_rss = rss_kib()
    opened = time.perf_counter_ns()
    neighborhood = None
    if args.method == 'png-async':
        from png_neighborhood import PngNeighborhood
        neighborhood = PngNeighborhood(lv, args.asset_dir / 'light_off', count, 304, 404)
        neighborhood.warm(range(4))
        pinned = None

        def show(index):
            nonlocal pinned
            requested = neighborhood.request(index, args.step)
            if requested is None:
                return False
            # Retain the displayed source even if its LRU entry gets replaced.
            pinned = requested
            lv._lvgl.lv_image_set_src(image._pointer, pinned[1])
            return True
    elif args.method.startswith('png'):
        warm_set = args.method in ('png-cache', 'png-preload')
        if warm_set:
            lv.image_cache_resize(8 * 304 * 404 * 4 + 4096, True)
            if args.method == 'png-cache':
                count = 8
        def show(index):
            image.set_src(str(args.asset_dir / 'light_off' / f'f{index:03d}.png'))
    else:
        pixel_format, _ = args.method.split('-')
        pack = Turntable(lv, args.asset_dir / f'{pixel_format}.raw', 304, 404, pixel_format)
        count = pack.count

        def show(index):
            pack.show(image, index)
    open_ms = (time.perf_counter_ns() - opened) / 1e6
    warmup = []
    if args.method in ('png-cache', 'png-preload'):
        for index in range(min(count, 8)):
            mark = time.perf_counter_ns()
            show(index)
            lv.refr_now(display)
            warmup.append((time.perf_counter_ns() - mark) / 1e6)

    rss = []
    samples = []
    shown = 0
    cpu_start = time.process_time()
    start = time.perf_counter_ns()
    deadline = start
    for frame in range(args.frames):
        index = frame * args.step % count
        before = time.perf_counter_ns()
        painted = show(index) is not False
        if painted:
            lv.refr_now(display)
            if pipeline is not None:
                pipeline.present()
            shown += 1
        ready = time.perf_counter_ns()
        if painted:
            samples.append((ready - before) / 1e6)
        if frame % 8 == 0:
            rss.append(rss_kib())
            min_available = min(min_available, require_headroom())
        if args.hz:
            deadline += int(1e9 / args.hz)
            remaining = (deadline - time.perf_counter_ns()) / 1e9
            if remaining > 0:
                time.sleep(remaining)
            else:
                deadline = ready
    duration = (time.perf_counter_ns() - start) / 1e9
    cpu = (time.process_time() - cpu_start) / duration * 100
    rss.append(rss_kib())
    peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    if pipeline is not None:
        scanout = pipeline.scanout
        if scanout is None or scanout.front is None:
            raise RuntimeError('DRM turntable did not complete its presentation')
        page_id, page, _ = scanout.pages[scanout.front]
        if scanout.device.read_crtc(scanout.device.original.crtc_id).buffer_id != page_id:
            raise RuntimeError('CRTC is scanning a different turntable page')
        pixels = bytearray(page[:800 * 480 * 4])
    else:
        with open('/dev/fb0', 'rb', buffering=0) as framebuffer:
            pixels = bytearray(framebuffer.read(800 * 480 * 4))
    # Padding byte differs across XRGB operations and does not reach scanout.
    pixels[3::4] = bytes(800 * 480)
    print(json.dumps(dict(method=args.method, flush=args.flush or 'stock', count=count, hz=args.hz,
                          fps=round(shown / duration, 2), frames=shown, requested=args.frames,
                          ms=percentiles(samples),
                          first_ms=round(samples[0], 3), open_ms=round(open_ms, 3),
                          warmup_ms=percentiles(warmup) if warmup else None,
                          cpu=round(cpu, 1), empty_rss_kib=empty_rss, sampled_rss_kib=max(rss),
                          peak_rss_kib=peak_rss, min_available_kib=min_available,
                          decode_ms=percentiles(neighborhood.decode_ms) if neighborhood else None,
                          hash=hashlib.sha256(pixels).hexdigest())), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('method', choices=('png-cold', 'png-cache', 'png-preload', 'png-async',
                                           'argb8888-window', 'rgb888-window', 'rgb565-window'))
    parser.add_argument('--flush', choices=('lv', 'neon', 'drm', 'drm-direct', 'drm-copy'))
    parser.add_argument('--asset-dir', type=Path, default=Path('/useremain/tmp/pipeline/turntable'))
    parser.add_argument('--frames', type=int, default=96)
    parser.add_argument('--step', type=int, default=1)
    parser.add_argument('--hz', type=int, default=0)
    run(parser.parse_args())
