"""Compare the pipeline's CPU and RGA writes into the inactive KMS page."""

import json
import mmap
import resource
import struct
import sys
import time

from cffi import FFI
from kms_display import Scanout
from panel import REGIONS, SIGNATURE_FRAMES, SIZE, STOCK, STRIDE, H, W
from panel import Rga, panel_memory, rgb_hash, scene, system_cpu_ticks


def map_fbdev():
    with open("/dev/fb0", "r+b", buffering=0) as file:
        return mmap.mmap(file.fileno(), SIZE)


def open_rga(scanout):
    return Rga(scanout.device.fd, scanout.pages[0][0], scanout.pages[1][0])


def verify_small():
    panel_memory()
    with map_fbdev() as framebuffer:
        scanout = Scanout(FFI(), framebuffer)
        try:
            rga = open_rga(scanout)
            try:
                page = scanout.pages[0][1]
                expected = bytearray(page)
                x, y, w, h = 23, 37, 17, 13
                pitch = 80
                source = rga.ffi.buffer(rga.pixels, pitch * h)
                for row in range(h):
                    for col in range(w):
                        pixel = (col * 5717 + row * 2314241 + 0x17000000) & 0xFFFFFFFF
                        struct.pack_into("<I", source, row * pitch + col * 4, pixel)
                        offset = ((H - 1 - y - row) * W + W - 1 - x - col) * 4
                        struct.pack_into("<I", expected, offset, pixel)
                rc = rga.rotate(rga.pixels, (x, y, w, h), pitch, page=0)
                if rc:
                    raise RuntimeError(f"first KMS RGA blit returned {rc}")
                if page[:] != expected:
                    raise RuntimeError("first KMS RGA blit differed from the 32-bit software expectation")
                print(json.dumps({"probe": "inactive KMS page matched all 384000 words",
                                  "source": [x, y, w, h], "stride": pitch,
                                  "min_available_kib": panel_memory()}), flush=True)
            finally:
                rga.close()
        finally:
            scanout.close(restore=False)


def bench(mode, case, frames=36):
    minimum = panel_memory()
    sys.path.insert(0, STOCK)
    import lvgl as lv

    lv.init()
    disp = lv.linux_fbdev_create()
    lv.linux_fbdev_set_file(disp, "/dev/fb0")
    disp.set_rotation(lv.DISPLAY_ROTATION._180)
    ffi, native = lv.ffi, lv._lvgl
    fmt = lv.COLOR_FORMAT.XRGB8888.value
    if native.lv_display_get_color_format(disp._pointer) != fmt:
        raise RuntimeError("expected XRGB8888 LVGL draw buffer")
    rotation = lv.DISPLAY_ROTATION._180.value
    x, y, w, h = REGIONS[case]

    with map_fbdev() as framebuffer:
        scanout = Scanout(ffi, framebuffer)
        rga = None
        try:
            if mode == "rga":
                rga = open_rga(scanout)
            draw = rga.pixels if rga else native.lv_display_get_buf_active(disp._pointer).data
            disp.set_buffers(draw, None, SIZE, lv.DISPLAY_RENDER_MODE.PARTIAL)

            def rotate_sw(pixels, destination, width, height, source_stride, destination_stride):
                native.lv_draw_sw_rotate(pixels, destination, width, height, source_stride,
                                         destination_stride, rotation, fmt)

            def rotate_rga(pixels, page, offset, width, height, source_stride):
                row, column = divmod(offset, STRIDE)
                region = (W - width - column // 4, H - height - row, width, height)
                rc = rga.rotate(pixels, region, source_stride, page)
                if rc:
                    raise RuntimeError(f"RGA returned {rc} for {region}, page {page}, stride {source_stride}")
                return True

            write_page = rotate_rga if rga else None
            failures, flushes, flush_areas = [], [], []

            @ffi.callback("void(lv_display_t *, lv_area_t *, uint8_t *)")
            def flush(display, area, pixels):
                try:
                    a = area[0]
                    rw, rh = a.x2 - a.x1 + 1, a.y2 - a.y1 + 1
                    offset = (H - 1 - a.y2) * STRIDE + (W - 1 - a.x2) * 4
                    source_stride = native.lv_display_get_buf_active(display).header.stride
                    flush_areas.append((a.x1, a.y1, rw, rh))
                    scanout.write(rotate_sw, pixels, offset, rw, rh, source_stride,
                                  native.lv_display_flush_is_last(display), write_page)
                except Exception as error:
                    failures.append(str(error))
                finally:
                    native.lv_display_flush_ready(display)

            wall_start = cpu_start = 0

            def begin_flush(_):
                nonlocal wall_start, cpu_start
                wall_start = time.perf_counter_ns()
                cpu_start = time.thread_time_ns()

            def finish_flush(_):
                cpu = (time.thread_time_ns() - cpu_start) / 1e6
                wall = (time.perf_counter_ns() - wall_start) / 1e6
                flushes.append((cpu, wall))

            disp.set_flush_cb(flush)
            disp.add_event_cb(begin_flush, lv.EVENT_CODE.FLUSH_START, None)
            disp.add_event_cb(finish_flush, lv.EVENT_CODE.FLUSH_FINISH, None)
            root, tile = scene(lv, w, h, x, y)
            controls = [(tile, (x, y, w, h))]
            if case == "small":
                # Alternating disjoint damage exercises repair of the other page
                # from the shadow, so a bad page history cannot match by chance.
                second = lv.obj(root)
                second.remove_style_all()
                second.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
                nx, ny = x + w + 17, y + 40
                second.set_pos(nx, ny)
                second.set_size(w, h)
                second.set_style_bg_opa(255, 0)
                second.set_style_bg_color(lv.color_hex(0x568594), 0)
                controls.append((second, (nx, ny, w, h)))
            lv.screen_load(root)
            lv.refr_now(disp)
            if failures:
                raise RuntimeError(f"{mode} initial refresh: {failures}")
            if scanout.settle() is None:
                raise RuntimeError("missing startup flip")

            samples, hashes, seen_pages = [], {}, set()
            ticks_before = system_cpu_ticks()
            for index in range(-8, frames):
                if index % 8 == 0:
                    minimum = min(minimum, panel_memory())
                flushes.clear()
                flush_areas.clear()
                control, region = controls[index % len(controls)]
                control.set_style_bg_color(lv.color_hex((0x2536A4 + index * 0x211151) & 0xFFFFFF), 0)
                started = time.monotonic_ns()
                cpu_start_render = time.process_time_ns()
                lv.refr_now(disp)
                cpu_render = (time.process_time_ns() - cpu_start_render) / 1e6
                wall_render = (time.monotonic_ns() - started) / 1e6
                if failures:
                    raise RuntimeError(f"{mode} refresh {index}: {failures}")
                if len(flushes) != 1 or flush_areas != [region]:
                    raise RuntimeError(f"{case} unexpected flushes: {flush_areas}")
                visible = scanout.settle()
                if visible is None or not 0 < visible - started < 1_000_000_000:
                    raise RuntimeError(f"missing or invalid KMS event on refresh {index}: {visible}")
                page_id, page, _ = scanout.pages[scanout.front]
                if index >= 0:
                    samples.append([*flushes[0], cpu_render, wall_render, (visible - started) / 1e6])
                if index in SIGNATURE_FRAMES:
                    active = scanout.device.read_crtc(scanout.device.original.crtc_id)
                    if active.buffer_id != page_id:
                        raise RuntimeError(f"expected CRTC framebuffer {page_id}, observed {active.buffer_id}")
                    hashes[str(index)] = rgb_hash(page)
                    seen_pages.add(scanout.front)
            ticks_after = system_cpu_ticks()
            tick_delta = [b - a for a, b in zip(ticks_before, ticks_after)]
            if seen_pages != {0, 1}:
                raise RuntimeError(f"pixel checks covered unexpected pages {seen_pages}")
            print(json.dumps({"mode": mode, "case": case, "samples": samples,
                              "rgb_sha256": hashes, "pages_checked": sorted(seen_pages), "flips": len(samples),
                              "system_idle_pct": 100 * tick_delta[3] / sum(tick_delta),
                              "min_available_kib": min(minimum, panel_memory()),
                              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}),
                  flush=True)
        finally:
            if rga:
                rga.close()
            scanout.close()
    lv.deinit()


if __name__ == "__main__":
    if sys.argv[1] == "probe":
        verify_small()
    else:
        bench(*sys.argv[1:])
