"""Deterministic RGA smoke test and framebuffer flush benchmark for the Kobra S1."""

import hashlib
import json
import mmap
import os
from pathlib import Path
import resource
import struct
import sys
import time

from cffi import FFI


W, H = 800, 480
STRIDE = W * 4
SIZE = STRIDE * H
FLASH = Path(__file__).resolve().parent
STOCK = "/useremain/rinkhals/.current/opt/rinkhals/ui"
REGIONS = {
    "full": (0, 0, W, H),
    "small": (37, 41, 240, 72),
    "tiny": (113, 57, 31, 19),
}
SIGNATURE_FRAMES = {0, 1, 8, 9, 26, 27, 30, 31}


class Rga:
    def __init__(self, drm=-1, first_fb=0, second_fb=0):
        self.ffi = FFI()
        self.ffi.cdef("""
            typedef struct kobra_rga kobra_rga;
            kobra_rga *kobra_rga_open(char *, size_t, int, uint32_t, uint32_t);
            void kobra_rga_close(kobra_rga *);
            unsigned char *kobra_rga_pixels(kobra_rga *);
            int kobra_rga_rotate(kobra_rga *, const unsigned char *, int, int, int, int, int, int);
        """)
        self.lib = self.ffi.dlopen(str(FLASH / "fb_rga.so"))
        message = self.ffi.new("char[]", 512)
        self.ctx = self.lib.kobra_rga_open(message, len(message), drm, first_fb, second_fb)
        if self.ctx == self.ffi.NULL:
            raise RuntimeError(self.ffi.string(message).decode(errors="replace"))
        self.pixels = self.lib.kobra_rga_pixels(self.ctx)

    def close(self):
        self.lib.kobra_rga_close(self.ctx)

    def rotate(self, pixels, region, pitch, page=0):
        pixels = self.ffi.cast("const unsigned char *", pixels)
        return self.lib.kobra_rga_rotate(self.ctx, pixels, page, *region, pitch)


def panel_memory():
    available = int(next(row.split()[1] for row in Path("/proc/meminfo").read_text().splitlines()
                         if row.startswith("MemAvailable:")))
    if available < 60 * 1024:
        raise RuntimeError(f"MemAvailable is {available} KiB")
    stock_pid = os.environ["KOBRA_STOCK_UI_PID"]
    if Path(f"/proc/{stock_pid}/comm").read_text().strip() != "K3SysUi":
        raise RuntimeError("K3SysUi is missing")
    return available


def read_mapping():
    with open("/dev/fb0", "rb", buffering=0) as file:
        return mmap.mmap(file.fileno(), SIZE, flags=mmap.MAP_SHARED, prot=mmap.PROT_READ)


def verify_small():
    panel_memory()
    with read_mapping() as screen:
        expected = bytearray(screen)
        rga = Rga()
        try:
            # One job. Both mirrored coordinates are off the origin and the
            # source rows have padding. Check the entire surrounding scanout.
            x, y, w, h = 23, 37, 17, 13
            pitch = 20 * 4
            src = rga.ffi.buffer(rga.pixels, h * pitch)
            src[:] = b"\x81" * (h * pitch)
            for row in range(h):
                for col in range(w):
                    pixel = (col * 5717 + row * 2314241 + 0x17000000) & 0xFFFFFFFF
                    struct.pack_into("<I", src, row * pitch + col * 4, pixel)
                    out = ((H - 1 - y - row) * W + W - 1 - x - col) * 4
                    struct.pack_into("<I", expected, out, pixel)
            rc = rga.rotate(rga.pixels, (x, y, w, h), pitch)
            if rc:
                raise RuntimeError(f"first RGA job returned {rc}")
            actual = screen[:]
            if actual != expected:
                raw = sum(a != b for a, b in zip(actual, expected))
                rgb = sum(a != b for i, (a, b) in enumerate(zip(actual, expected)) if i % 4 != 3)
                raise RuntimeError(f"first RGA job differs in {raw} bytes ({rgb} RGB bytes)")
            print(json.dumps({"probe": "32-bit pixel exact over all 800×480 pixels",
                              "source": [x, y, w, h], "stride": pitch,
                              "min_available_kib": panel_memory()}), flush=True)
        finally:
            rga.close()


def scene(lv, w, h, x, y):
    screen = lv.obj(None)
    screen.remove_style_all()
    screen.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
    screen.set_style_bg_color(lv.color_hex(0x142338), 0)
    screen.set_style_bg_opa(255, 0)

    def rectangle(parent, x, y, width, height, color):
        obj = lv.obj(parent)
        obj.remove_style_all()
        obj.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
        obj.set_pos(x, y)
        obj.set_size(width, height)
        obj.set_style_bg_color(lv.color_hex(color), 0)
        obj.set_style_bg_opa(255, 0)
        return obj

    tile = rectangle(screen, x, y, w, h, 0x91A987)
    # Asymmetric overlapping geometry catches flipped origins and wrong strides.
    rectangle(tile, w // 13, h // 9, w // 3, h // 3, 0xF2135C)
    label = rectangle(tile, w // 4, h // 4, w // 2, h // 4, 0x286DE2)
    label.set_style_bg_opa(147, 0)
    rectangle(tile, w * 6 // 7, h * 6 // 7, w // 11, h // 9, 0x69FA35)
    return screen, tile


def rgb_hash(screen):
    data = bytearray(screen)
    data[3::4] = bytes(W * H)
    return hashlib.sha256(data).hexdigest()


def system_cpu_ticks():
    return list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))


def bench(mode, case, frames=36):
    minimum = panel_memory()
    sys.path.insert(0, STOCK)
    import lvgl as lv

    lv.init()
    disp = lv.linux_fbdev_create()
    lv.linux_fbdev_set_file(disp, "/dev/fb0")
    disp.set_rotation(lv.DISPLAY_ROTATION._180)
    x, y, w, h = REGIONS[case]
    native, ffi = lv._lvgl, lv.ffi
    rot = lv.DISPLAY_ROTATION._180.value
    fmt = lv.COLOR_FORMAT.XRGB8888.value
    if native.lv_display_get_color_format(disp._pointer) != fmt:
        raise RuntimeError("unexpected framebuffer format")

    rga = Rga() if mode == "rga" else None
    screen_map = read_mapping()
    failures = []
    flush_areas = []
    callback = None
    if mode != "stock":
        with open("/dev/fb0", "r+b", buffering=0) as file:
            write_map = mmap.mmap(file.fileno(), SIZE)
        framebuffer = ffi.from_buffer("uint8_t[]", write_map)
        if rga:
            disp.set_buffers(rga.pixels, None, SIZE, lv.DISPLAY_RENDER_MODE.PARTIAL)

        @ffi.callback("void(lv_display_t *, lv_area_t *, uint8_t *)")
        def callback(display, area, pixels):
            try:
                a = area[0]
                rw, rh = a.x2 - a.x1 + 1, a.y2 - a.y1 + 1
                source_pitch = native.lv_display_get_buf_active(display).header.stride
                flush_areas.append([a.x1, a.y1, rw, rh])
                if rga:
                    status = rga.rotate(pixels, (a.x1, a.y1, rw, rh), source_pitch)
                    if status:
                        failures.append({"status": status, "rect": flush_areas[-1],
                                         "pitch": source_pitch, "buffer_start": pixels == rga.pixels})
                else:
                    offset = (H - 1 - a.y2) * STRIDE + (W - 1 - a.x2) * 4
                    native.lv_draw_sw_rotate(pixels, framebuffer + offset, rw, rh, source_pitch,
                                             STRIDE, rot, fmt)
            except Exception as error:
                failures.append(str(error))
            finally:
                native.lv_display_flush_ready(display)

        disp.set_flush_cb(callback)

    root, tile = scene(lv, w, h, x, y)
    lv.screen_load(root)
    flushes = []
    wall_start = cpu_start = 0

    def begin_flush(_):
        nonlocal wall_start, cpu_start
        wall_start = time.perf_counter_ns()
        cpu_start = time.thread_time_ns()

    def finish_flush(_):
        cpu = time.thread_time_ns() - cpu_start
        wall = time.perf_counter_ns() - wall_start
        flushes.append([cpu / 1e6, wall / 1e6])

    disp.add_event_cb(begin_flush, lv.EVENT_CODE.FLUSH_START, None)
    disp.add_event_cb(finish_flush, lv.EVENT_CODE.FLUSH_FINISH, None)
    lv.refr_now(disp)
    if failures:
        raise RuntimeError(f"{mode} initial LVGL refresh: {failures}")
    samples, hashes = [], {}
    ticks_before = system_cpu_ticks()
    for i in range(-8, frames):
        if i % 8 == 0:
            minimum = min(minimum, panel_memory())
        flushes.clear()
        flush_areas.clear()
        tile.set_style_bg_color(lv.color_hex((0x2536A4 + i * 0x211151) & 0xFFFFFF), 0)
        wall_start_render = time.perf_counter_ns()
        cpu_start_render = time.process_time_ns()
        lv.refr_now(disp)
        render_cpu = (time.process_time_ns() - cpu_start_render) / 1e6
        render_wall = (time.perf_counter_ns() - wall_start_render) / 1e6
        if failures:
            raise RuntimeError(f"{mode} LVGL refresh {i}: {failures}")
        if len(flushes) != 1:
            raise RuntimeError(f"{mode}/{case} expected one flush, observed {len(flushes)}")
        if mode != "stock" and flush_areas != [[x, y, w, h]]:
            raise RuntimeError(f"{case} unexpected damage region {flush_areas}")
        if i >= 0:
            samples.append([*flushes[0], render_cpu, render_wall])
        if i in SIGNATURE_FRAMES:
            hashes[str(i)] = rgb_hash(screen_map)
    ticks_after = system_cpu_ticks()
    tick_delta = [b - a for a, b in zip(ticks_before, ticks_after)]
    print(json.dumps({"mode": mode, "case": case, "samples": samples, "rgb_sha256": hashes,
                      "system_idle_pct": 100 * tick_delta[3] / sum(tick_delta),
                      "min_available_kib": min(minimum, panel_memory()),
                      "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}),
          flush=True)
    lv.deinit()
    if rga:
        rga.close()
    screen_map.close()


if __name__ == "__main__":
    if sys.argv[1] == "probe":
        verify_small()
    else:
        bench(*sys.argv[1:])
