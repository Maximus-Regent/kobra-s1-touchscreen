"""Panel-session helper (runs on the printer, nice 19, while no UI is running): bake the thumbnails the
capture visits (Files tiles for every extracted plate image; Home/Start/Done sizes for the print-family file)
into the same cache the app reads, so screenshots don't depend on the background worker's timing."""
import glob
import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import thumbs

C = os.environ.get('KOBRA_CACHE', '/useremain/tmp/design')
OUT = os.path.join(C, 'thumbs')
os.makedirs(OUT, exist_ok=True)
WELL, S, BG = 0x111316, 0x1c1f24, 0x000000


def mem():
    for line in open('/proc/meminfo'):
        if line.startswith('MemAvailable:'):
            return int(line.split()[1]) // 1024
    return 999


jobs = []
for src in sorted(glob.glob(C + '/*_thumb.png')):
    jobs.append((src, 200, 100, 8, WELL, S, 32))
    if 'Base_plinth' in src or 'ABS_flex' in src:
        jobs += [(src, 128, 128, 8, WELL, S, 0), (src, 256, 144, 16, WELL, BG, 0), (src, 256, 192, 16, WELL, BG, 0)]
t0 = time.time()
n = 0
for src, w, h, r, well, outside, band in jobs:
    if time.time() - t0 > 40 or mem() < 72:
        print('prewarm stopped: %.0f s, MemAvailable %d MB' % (time.time() - t0, mem()))
        break
    dst = thumbs.cache_path(OUT, src, os.stat(src).st_mtime_ns, w, h, r, well, outside, band)
    if not os.path.exists(dst):
        thumbs.convert(src, dst, w, h, r, well, outside, band)
        n += 1
print('prewarm: %d new of %d, %.1f s, MemAvailable %d MB' % (n, len(jobs), time.time() - t0, mem()))
