"""Time deterministic LVGL refreshes with the printer's framebuffer driver."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import statistics
import time

WIDTH, HEIGHT = 800, 480
TRACK = Path(__file__).resolve().parent
STOCK = "/useremain/rinkhals/.current/opt/rinkhals/ui"
INTER = "/useremain/home/rinkhals/apps/90-kobra-ui/fonts/Inter-Medium.ttf"
MIN_AVAILABLE_KIB = 60 * 1024


def check_headroom():
    with open("/proc/meminfo", encoding="ascii") as meminfo:
        available = next(int(line.split()[1]) for line in meminfo if line.startswith("MemAvailable:"))
    pid = os.environ.get("KOBRA_STOCK_UI_PID")
    if pid and Path(f"/proc/{pid}/comm").read_text().strip() != "K3SysUi":
        raise RuntimeError("The stock UI process has changed during the benchmark")
    if available <= MIN_AVAILABLE_KIB:
        raise RuntimeError(f"MemAvailable fell to {available / 1024:.1f} MiB")
    return available


def make_box(lv, parent, x, y, width, height, color, radius=0, opacity=255):
    obj = lv.obj(parent)
    obj.remove_style_all()
    obj.set_pos(x, y)
    obj.set_size(width, height)
    obj.set_style_bg_color(lv.color_hex(color), 0)
    obj.set_style_bg_opa(opacity, 0)
    obj.set_style_radius(radius, 0)
    obj.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
    return obj


def make_label(lv, parent, font, x, y, label):
    obj = lv.label(parent)
    obj.set_pos(x, y)
    obj.set_style_text_font(font, 0)
    obj.set_style_text_color(lv.color_hex(0xEFEFEF), 0)
    obj.set_text(label)
    return obj


def scene(lv, name, font):
    screen = lv.obj(None)
    screen.remove_style_all()
    screen.set_style_bg_opa(255, 0)
    screen.set_style_bg_color(lv.color_hex(0x101318), 0)
    screen.remove_flag(lv.OBJ_FLAG.SCROLLABLE)

    if name in ("full", "partial"):
        for index in range(12):
            x = 20 + 192 * (index % 4)
            y = 18 + 152 * (index // 4)
            card = make_box(lv, screen, x, y, 178, 138, 0x343D46, 16)
            make_box(lv, card, 14, 16, 145, 38, 0x55A783, 12, 144)
            make_label(lv, card, font, 14, 73, f"Slot {index + 1:02d}")
        if name == "full":
            overlay = make_box(lv, screen, 0, 0, WIDTH, HEIGHT, 0x000008, opacity=154)
            dialog = make_box(lv, overlay, 212, 136, 376, 208, 0x252B32, 19)
            make_label(lv, dialog, font, 24, 24, "Printing preferences")
            make_box(lv, dialog, 24, 84, 328, 62, 0x98B8DD, 12)
        else:
            button = make_box(lv, screen, 567, 340, 172, 68, 0x353E4A, 14)
            label = make_label(lv, button, font, 18, 20, "Load 36%")

            def change(index):
                button.set_style_bg_color(lv.color_hex(0x47596A if index % 2 else 0x353E4A), 0)
                label.set_text("Load 48%" if index % 2 else "Load 36%")

            return screen, change

    if name == "text":
        for index in range(48):
            x = 16 + 262 * (index % 3)
            y = 9 + 29 * (index // 3)
            make_label(lv, screen, font, x, y, f"{index:02d}  Printing · 215 °C")

    if name == "images":
        for index in range(8):
            x = 18 + 196 * (index % 4)
            y = 35 + 213 * (index // 4)
            card = make_box(lv, screen, x, y, 176, 173, 0x242831, 14)
            image = lv.image(card)
            image.set_pos(9, 9)
            image.set_src("A:" + str(TRACK / "fixtures" / f"thumb{index}.png"))
            image.set_scale(300)
            make_label(lv, card, font, 13, 134, f"Part {index + 1:02d}")

    return screen, lambda index: screen.invalidate()


def run(args):
    import sys

    min_available = check_headroom()
    if args.binding == "stock":
        sys.path.insert(0, STOCK)
    else:
        sys.path.insert(0, str(TRACK / args.binding))
    import lvgl as lv

    lv.init()
    if args.scene == "decode":
        decode(lv, args)
        lv.deinit()
        return
    if args.panel:
        disp = lv.linux_fbdev_create()
        lv.linux_fbdev_set_file(disp, "/dev/fb0")
        if (disp.get_horizontal_resolution(), disp.get_vertical_resolution()) != (WIDTH, HEIGHT):
            raise RuntimeError("Framebuffer did not initialize to 800x480")
    else:
        disp = lv.display_create(WIDTH, HEIGHT)
        disp.set_color_format(lv.COLOR_FORMAT.XRGB8888)
        pixels = lv.ffi.new("uint8_t[]", WIDTH * HEIGHT * 4)
        disp.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.DIRECT)
        @lv.ffi.callback("void(lv_display_t *, lv_area_t *, uint8_t *)")
        def flush_ready(display, area, data):
            lv._lvgl.lv_display_flush_ready(display)

        disp.set_flush_cb(flush_ready)

    if args.rotation:
        disp.set_rotation(lv.DISPLAY_ROTATION._180)
    if args.cache_bytes is not None:
        lv.image_cache_resize(args.cache_bytes, True)
    font = lv.tiny_ttf_create_file("A:" + INTER, 20)
    if not font:
        raise RuntimeError("Inter failed to load")
    screen, change = scene(lv, args.scene, font)
    lv.screen_load(screen)
    lv.refr_now(disp)
    for index in range(args.warmups):
        if index % 6 == 0:
            min_available = min(min_available, check_headroom())
        change(index)
        lv.refr_now(disp)

    times, cpu_times = [], []
    for index in range(args.frames):
        if index % 6 == 0:
            min_available = min(min_available, check_headroom())
        start = time.perf_counter_ns()
        cpu_start = time.process_time_ns()
        change(index)
        lv.refr_now(disp)
        cpu_times.append((time.process_time_ns() - cpu_start) / 1e6)
        times.append((time.perf_counter_ns() - start) / 1e6)
    min_available = min(min_available, check_headroom())
    ordered = sorted(times)

    if args.panel:
        with open("/dev/fb0", "rb", buffering=0) as fb:
            raw = fb.read(WIDTH * HEIGHT * 4)
    else:
        raw = bytes(lv.ffi.buffer(pixels))
    if len(raw) != WIDTH * HEIGHT * 4:
        raise RuntimeError(f"Expected {WIDTH * HEIGHT * 4} bytes, got {len(raw)}")
    rgb = bytearray(raw)
    # XRGB's high byte is padding, so ignore it in visual comparisons.
    rgb[3::4] = bytes(WIDTH * HEIGHT)
    if args.dump_dir:
        args.dump_dir.mkdir(parents=True, exist_ok=True)
        capture = args.dump_dir / f"{args.binding}-{args.scene}-{args.rotation}.xrgb.gz"
        with gzip.open(capture, "wb", compresslevel=1) as stream:
            stream.write(rgb)

    print(json.dumps({
        "binding": args.binding,
        "library": lv._library_path,
        "scene": args.scene,
        "rotation": args.rotation,
        "panel": args.panel,
        "format": disp.get_color_format(),
        "draw_buffer_bytes": disp.get_buf_active()._pointer[0].data_size,
        "image_cache": lv.image_cache_is_enabled(),
        "cache_override_bytes": args.cache_bytes,
        "mean_ms": statistics.mean(times),
        "median_ms": statistics.median(times),
        "p95_ms": ordered[(len(ordered) * 95 + 99) // 100 - 1],
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "min_available_kib": min_available,
        "rgb_sha256": hashlib.sha256(rgb).hexdigest(),
        "samples_ms": times,
        "samples_cpu_ms": cpu_times,
    }), flush=True)
    lv.deinit()


def decode(lv, args):
    from cffi import FFI

    # The generated binding correctly keeps the LVGL decoder descriptor opaque.
    # Use the bundled LodePNG's public functions to measure file read and decode.
    ffi = FFI()
    ffi.cdef("""
        unsigned lodepng_decode32_file(unsigned char **out, unsigned *w, unsigned *h, const char *filename);
    """)
    native = ffi.dlopen(lv._library_path)
    lv.image_cache_resize(0, True)
    paths = [f"A:{TRACK}/fixtures/frame{i}.png".encode() for i in range(8)]
    output = ffi.new("unsigned char **")
    width, height = ffi.new("unsigned *"), ffi.new("unsigned *")
    times, cpu_times = [], []
    hashes = []
    min_available = check_headroom()
    for index in range(args.frames + args.warmups):
        if index % 6 == 0:
            min_available = min(min_available, check_headroom())
        start = time.perf_counter_ns()
        cpu_start = time.process_time_ns()
        result = native.lodepng_decode32_file(output, width, height, paths[index % len(paths)])
        cpu_elapsed = (time.process_time_ns() - cpu_start) / 1e6
        elapsed = (time.perf_counter_ns() - start) / 1e6
        # The pinned LVGL fork returns lv_draw_buf_t through LodePNG's byte pointer.
        draw_buf = lv.ffi.cast("lv_draw_buf_t *", int(ffi.cast("uintptr_t", output[0])))
        try:
            if result or draw_buf == lv.ffi.NULL or (width[0], height[0]) != (304, 404):
                raise RuntimeError(f"304x404 PNG decode failed for frame {index % len(paths)} (code {result})")
            if draw_buf.header.stride != 304 * 4 or draw_buf.data_size < 304 * 404 * 4:
                raise RuntimeError("Unexpected LodePNG draw-buffer layout")
            if index < len(paths):
                pixels = lv.ffi.buffer(draw_buf.data, 304 * 404 * 4)
                hashes.append(hashlib.sha256(pixels).hexdigest())
        finally:
            if draw_buf != lv.ffi.NULL:
                lv._lvgl.lv_draw_buf_destroy(draw_buf)
            output[0] = ffi.NULL
        if index >= args.warmups:
            times.append(elapsed)
            cpu_times.append(cpu_elapsed)
    print(json.dumps({
        "binding": args.binding,
        "library": lv._library_path,
        "scene": args.scene,
        "image_cache": lv.image_cache_is_enabled(),
        "median_ms": statistics.median(times),
        "p95_ms": sorted(times)[(len(times) * 95 + 99) // 100 - 1],
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "min_available_kib": min(min_available, check_headroom()),
        "frame_sha256": hashes,
        "samples_ms": times,
        "samples_cpu_ms": cpu_times,
    }), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binding", choices=("stock", "scalar", "tuned"))
    parser.add_argument("scene", choices=("full", "partial", "text", "images", "decode"))
    parser.add_argument("--panel", action="store_true")
    parser.add_argument("--rotation", type=int, choices=(0, 180), default=180)
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--warmups", type=int, default=8)
    parser.add_argument("--cache-bytes", type=int)
    parser.add_argument("--dump-dir", type=Path)
    options = parser.parse_args()
    if options.frames < 1 or options.warmups < 0:
        parser.error("Use at least one measured frame and zero or more warmups")
    if options.cache_bytes is not None and options.cache_bytes < 0:
        parser.error("The image cache size must be nonnegative")
    if options.panel or options.scene == "decode":
        owner = Path("/tmp/panel.lock/owner").read_text().split()
        if not owner or owner[0] != "lvglbuild":
            parser.error("The lvglbuild track must hold the panel lock")
    run(options)
