"""Compare the conversion bytes and measure pixel mappings without allocator trim."""

import ctypes as ct
import gc
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
import files_thumb_pixels as files
import thumb_cache as thumbs


def smaps():
    rows = Path('/proc/self/smaps').read_text().splitlines()
    resident = mapped = count = 0
    anonymous_shmem = False
    for row in rows:
        if row and row[0].isdigit() and '-' in row.split()[0]:
            anonymous_shmem = '/dev/zero (deleted)' in row
        elif row.startswith('Rss:'):
            rss = int(row.split()[1])
            resident += rss
            if anonymous_shmem and rss:
                mapped += rss
                count += 1
    return dict(rss_kib=resident, shmem_kib=mapped, shmem_vmas=count)


def fixtures():
    for width, height in ((45, 52), (212, 88), (256, 256), (512, 212)):
        data = bytearray(width * height * 4)
        for y in range(height):
            for x in range(width):
                i = (y * width + x) * 4
                alpha = (0, 7, 70, 180, 255)[(x + 2 * y) % 5] if 3 < x < width - 3 else 0
                data[i:i + 4] = bytes((x % 47, y % 63, (x + y) % 37, alpha))
        yield data, width, height


# Hash both the visible area fallback and (when copied from the printer) the
# native scaler with mixed transparent/translucent dark pixels.
if len(sys.argv) > 3:
    files.VENDOR_LIB = sys.argv[3]
hashes = [hashlib.sha256(files.convert(*image, visible=lambda: True)).hexdigest() for image in fixtures()]
print(json.dumps(dict(pixel_sha256=hashes)), flush=True)
if not hasattr(thumbs, 'pixel_buffer'):
    sys.exit()

lib = ct.CDLL(None)
lib.mallopt(-1, -1)  # M_TRIM_THRESHOLD
lib.mallopt(-4, 0)   # M_MMAP_MAX. Explicit pixel mappings are independent.
before = smaps()
cache = thumbs.ThumbnailCache.__new__(thumbs.ThumbnailCache)
cache.decoder = thumbs.PngDecoder()
source = Path(sys.argv[2])
stat = source.stat()
decode_key = (str(source), stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, 256, 232)
files_tile = bytearray([107, 94, 83, 255] * (50 * 50))
tiles = [files.convert(files_tile, 50, 50, mapped=True) for _ in range(30)]
previews = []
for _ in range(46):
    decoded, output = cache._decode(decode_key)
    # Fault each page once, like an LVGL draw into the backing.
    for offset in range(0, len(output), 4096):
        output[offset] = 123
    previews.append(output)
del decoded, output
grown = smaps()
del tiles, previews
gc.collect()
lean = smaps()
print(json.dumps(dict(before=before, grown=grown, lean=lean,
                      shmem_released_kib=grown['shmem_kib'] - lean['shmem_kib'])), flush=True)
assert grown['shmem_vmas'] - lean['shmem_vmas'] == 76, (grown, lean)
assert grown['rss_kib'] - lean['rss_kib'] >= 12500, (grown, lean)
