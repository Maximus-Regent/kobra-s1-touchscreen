"""Measure file and anonymous residency for thumbnail cache and frame packs."""
import importlib
import json
import mmap
from pathlib import Path
import sys
import tempfile

from profile_memory import PROC, mappings, values


def record(phase, **extra):
    result = values(PROC / 'smaps_rollup')
    groups = mappings()
    print(json.dumps(dict(phase=phase, rss_kib=result['Rss'], anon_kib=result['Anonymous'],
                          thumbnail_kib=groups['thumbnail_files']['Rss'],
                          pixel_pack_kib=groups['pixel_packs']['Rss'], **extra)))


def fault(buffer):
    for index in range(0, len(buffer), mmap.PAGESIZE):
        _ = buffer[index]


def files(appdir, directory):
    sys.path.insert(0, appdir)
    thumb = importlib.import_module('thumb_cache')
    cache = thumb.FilesThumbnailCache.__new__(thumb.FilesThumbnailCache)
    cache.directory = directory
    cache._disk = None
    thumb.convert = lambda number: bytes([number + 1]) * thumb.PIXEL_BYTES
    pixels = [cache._load((f'{i}.gcode', 1), i) for i in range(18)]
    for pixel in pixels:
        fault(pixel)
    record('warm', sources=len(pixels), checksum=sum(pixel[0] for pixel in pixels))
    for pixel in pixels[6:]:
        if isinstance(pixel, mmap.mmap):
            pixel.madvise(mmap.MADV_DONTNEED)
    record('pressure', sources=len(pixels))
    assert all(pixel[0] == i + 1 and pixel[-1] == i + 1 for i, pixel in enumerate(pixels))
    record('refault')


def pack(mode, path):
    frame_bytes = 304 * 404 * 4
    with open(path, 'rb') as source:
        pixels = (mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ)
                  if mode == 'window' else source.read())
    count = len(pixels) // frame_bytes
    buffer = memoryview(pixels)
    for frame in range(count):
        fault(buffer[frame * frame_bytes:(frame + 1) * frame_bytes])
        if mode == 'window' and frame >= 4:
            limit = (frame - 4) * frame_bytes // mmap.PAGESIZE * mmap.PAGESIZE
            if limit:
                pixels.madvise(mmap.MADV_DONTNEED, 0, limit)
    record('warm', frames=count)


if __name__ == '__main__':
    mode, path = sys.argv[1:]
    record('initial')
    if mode == 'thumb':
        with tempfile.TemporaryDirectory(prefix='files-thumbnails-', dir=Path.home()) as directory:
            files(path, directory)
    else:
        pack(mode, path)
