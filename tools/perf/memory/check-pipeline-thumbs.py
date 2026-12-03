"""Pair the READY KMS cache's display-size PNG buffers and verify pixel parity."""
import hashlib
import json
import mmap
import os
from pathlib import Path
from statistics import median
import sys
import tempfile
import time

from profile_memory import PROC, mappings, values

sys.path[:0] = ['/home/z/design-host/pylv', sys.argv[1]]
import lvgl as lv
from thumb_cache import ThumbnailCache


def measure(root):
    lv.init()
    display = lv.display_create(800, 480)
    display.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    display_buffer = lv.ffi.new('uint8_t[]', 800 * 480 * 4)
    display.set_buffers(display_buffer, None, len(display_buffer), lv.DISPLAY_RENDER_MODE.FULL)
    cache = ThumbnailCache(lv)
    backed = []
    if hasattr(cache, 'pixel_directory'):
        cache.pixel_directory = str(root / 'thumbnail-pixels')
        normal_decode = cache._decode

        def remember_mapping(key):
            result = normal_decode(key)
            if result and result[1] is not None:
                backed.append(result[1])
            return result

        cache._decode = remember_mapping
    src = '/home/z/design-host/r4/gcodes/plinth.png'
    images = [lv.image(lv.screen_active()) for _ in range(18)]
    stat = os.stat(src)
    for index, image in enumerate(images):
        assert cache.apply(image, src, stat, 184 + index, 104)
    render_times = []
    render = cache._render

    def timed_render(*args):
        start = time.perf_counter()
        render(*args)
        render_times.append((time.perf_counter() - start) * 1000)

    cache._render = timed_render
    end = time.monotonic() + 8
    while len(cache.entries) < len(images) and time.monotonic() < end:
        cache._pump(None)
        time.sleep(.005)
    assert len(cache.entries) == len(images)

    def digest():
        result = hashlib.sha256()
        for entry in cache.entries.values():
            result.update(lv.ffi.buffer(entry.pixels, entry.source.data_size))
        return result.hexdigest()

    def report(phase):
        rollup = values(PROC / 'smaps_rollup')
        print(json.dumps(dict(phase=phase, entries=len(cache.entries), pixels_bytes=cache.bytes,
                              mapped_buffers=len(backed), rss_kib=rollup['Rss'],
                              anon_kib=rollup['Anonymous'], mapped_kib=mappings()['thumbnail_files']['Rss'],
                              render_median_ms=round(median(render_times), 3))), flush=True)

    original = digest()
    report('warm')
    for pixels in backed:
        pixels.flush()
        pixels.madvise(mmap.MADV_DONTNEED)
    report('discard')
    assert digest() == original
    print(json.dumps(dict(digest=original)), flush=True)

    if hasattr(cache, 'pixel_directory'):
        broken = root / 'unavailable'
        broken.touch()
        cache.pixel_directory = str(broken / 'nested')
        key = next(iter(cache.entries))
        decoded, backing = normal_decode(key)
        assert decoded and backing is None
        print('Reserved-file failure uses the bounded anonymous buffer')

    cache.worker.shutdown()


with tempfile.TemporaryDirectory(dir=Path.home()) as runtime:
    measure(Path(runtime))
