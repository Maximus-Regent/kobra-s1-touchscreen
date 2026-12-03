"""Exercise the same LVGL widget on the host or the physical framebuffer."""
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median, quantiles
import sys
from time import perf_counter_ns
import zlib


STATES = {
    'owner': ((0xFFFFFF, 0x9EA6B4, 0x212721, None), 1, 0xFFFFFF),
    'colourful': ((0xE53935, 0xF2C200, None, 0x2E7D32), 2, 0x4FD88A),
    'empty': ((None, None, None, None), None, 0xFFFFFF),
    'loaded': ((0xFFFFFF, 0x9EA6B4, 0x212721, 0xA442EB), 4, 0xFF6A1A),
}
OCCUPANCY_PALETTE = (0xFFFFFF, 0x9EA6B4, 0x212721, 0xA442EB)


def occupancy_state(mask):
    return tuple(color if mask & (1 << i) else None for i, color in enumerate(OCCUPANCY_PALETTE)), None, 0xFFFFFF


def kib():
    try:
        for line in Path('/proc/self/smaps_rollup').read_text().splitlines():
            if line.startswith('Rss:'):
                return int(line.split()[1])
    except OSError:
        pass
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith('VmRSS:'):
            return int(line.split()[1])
    raise RuntimeError('VmRSS is unavailable')


def run(app_dir, out, mode):
    if mode == 'host':
        sys.path.insert(0, '/home/z/design-host/pylv')
    sys.path.insert(0, str(app_dir))
    import lvgl as lv
    from ace_widget import AceWidget as Implementation, ffi, C
    from main import delete_widgets, widget_event
    def AceWidget(*args):
        return Implementation(*args, delete_widgets=delete_widgets, widget_event=widget_event)

    lv.init()
    fb_size = 800 * 480 * 4
    if mode == 'host':
        display = lv.display_create(800, 480)
        C.lv_display_set_color_format(display._pointer, lv.COLOR_FORMAT.XRGB8888.value)
        framebuffer = ffi.new('uint8_t[]', fb_size)
        display.set_buffers(framebuffer, None, fb_size, lv.DISPLAY_RENDER_MODE.FULL)

        @ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
        def flushed(d, area, pixels):
            C.lv_display_flush_ready(d)

        display.set_flush_cb(flushed)
    else:
        display = lv.linux_fbdev_create()
        lv.linux_fbdev_set_file(display, '/dev/fb0')
        display.set_rotation(lv.DISPLAY_ROTATION._180)
    parent = lv.obj(None)
    parent.remove_style_all()
    parent.set_style_bg_color(lv.color_hex(0), 0)
    parent.set_style_bg_opa(255, 0)
    lv.screen_load(parent)
    C.lv_refr_now(ffi.NULL)
    rss_before = kib()
    pack = Path(os.environ.get('KOBRA_ACE_DIR', app_dir / 'assets' / 'ace'))
    widget = AceWidget(parent, 104, 72, pack)
    assert [widget.bay_at(x, 210) for x in (157, 158, 222, 223, 287, 288, 352, 353, 418, 419)] == [
        None, 1, 1, 2, 2, 3, 3, 4, 4, None]
    assert [widget.bay_at(200, y) for y in (128, 129, 322, 323)] == [None, 1, 1, None]
    for state in STATES.values():
        assert widget.set_state(*state), 'could not compose a warmup state'
        assert not widget.set_state(*state), 'identical state must be a no-op'
        C.lv_refr_now(ffi.NULL)
    rss_first = kib()
    times = []
    for _ in range(10):
        for state in STATES.values():
            start = perf_counter_ns()
            assert widget.set_state(*state)
            times.append((perf_counter_ns() - start) / 1e6)
    rss_after = kib()
    hashes = {}
    for name, state in STATES.items():
        assert widget.set_state(*state), f'could not compose {name}'
        hashes[name] = sha256(widget._data).hexdigest()
        C.lv_refr_now(ffi.NULL)
        if mode == 'host':
            raw = bytes(ffi.buffer(framebuffer))
        else:
            with open('/dev/fb0', 'rb') as device:
                raw = device.read(fb_size)
        assert len(raw) == fb_size
        (out / f'exact-{name}.raw.z').write_bytes(zlib.compress(raw, 1))
    occupancy_hashes = {}
    if mode == 'host':
        for mask in range(16):
            assert widget.set_state(*occupancy_state(mask))
            rgb = sha256()
            for channel in (2, 1, 0):
                rgb.update(widget._data[channel::4])
            occupancy_hashes[mask] = rgb.hexdigest()
        # A readable manifest with an unusable layer must leave the hero hidden.
        import gc
        from shutil import copytree
        from tempfile import TemporaryDirectory
        from unittest import TestCase
        from weakref import ref

        with TemporaryDirectory() as temp:
            broken = Path(temp) / 'pack'
            copytree(pack, broken)
            patch = broken / 'spool' / 'e4.argb.z'
            patch.write_bytes(bytes(patch.stat().st_size))
            failed = AceWidget(parent, 0, 0, broken)
            assert failed.set_state(*STATES['loaded'])
            with TestCase().assertLogs('ace_widget', level='WARNING') as logged:
                assert not failed.set_state(*STATES['owner']) and failed.image.has_flag(lv.OBJ_FLAG.HIDDEN)
                assert failed._data is None
                assert not failed.set_state(STATES['owner'][0], 2, 0xFFFFFF)
            assert len(logged.records) == 1 and 'e4.argb.z' in logged.output[0]
            assert failed.set_state(*STATES['loaded'])
            failed.destroy()
            failed.destroy()
            with TestCase().assertLogs('ace_widget', level='WARNING') as logged:
                for _ in range(2):
                    absent = AceWidget(parent, 0, 0, broken / 'missing')
                    assert not absent.set_state(*STATES['owner']) and absent.image.has_flag(lv.OBJ_FLAG.HIDDEN)
                    absent.destroy()
            assert len(logged.records) == 1 and 'manifest.json' in logged.output[0]
        event_parent = lv.obj(parent)
        disposable = AceWidget(event_parent, 0, 0, pack, lambda slot: None)
        lifetime = ref(disposable)
        del disposable
        gc.collect()
        assert lifetime() is not None
        delete_widgets(event_parent)
        lv.timer_handler()
        gc.collect()
        assert lifetime() is None
    widget.destroy()
    widget.destroy()
    result = dict(hashes=hashes, occupancy_hashes=occupancy_hashes, samples_ms=times,
                  median_ms=median(times), p90_ms=quantiles(times, n=10)[8],
                  rss_before_kib=rss_before, rss_after_four_kib=rss_first, rss_after_kib=rss_after,
                  rss_delta_kib=rss_after - rss_before, retained_image_bytes=368 * 280 * 4)
    (out / f'{mode}-widget.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('hashes', 'occupancy_hashes', 'samples_ms')}))


if __name__ == '__main__':
    run(Path(sys.argv[2]).resolve(), Path(sys.argv[3]), sys.argv[1])
