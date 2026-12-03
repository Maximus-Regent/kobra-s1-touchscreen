"""Verify the Files worker's memory admission, read-ahead, and flash bound."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent / 'app'))
import thumb_cache as cache
import moon


def wait_for(check, pump):
    deadline = time.monotonic() + 5
    while not check():
        assert time.monotonic() < deadline
        pump()
        time.sleep(.004)


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    image = root / 'plate.png'
    Image.new('RGBA', (40, 40), (200, 40, 50, 255)).save(image)
    keys = [(f'{i}.gcode', 1, 60) for i in range(24)]
    memory, idle = 70000, False
    cache.available_kib = lambda: memory
    cache.FILES_DISK_LIMIT = 20 * cache.PIXEL_BYTES
    shared = cache.ThumbnailCache.__new__(cache.ThumbnailCache)
    shared.decoder, shared.pending, shared.worker = cache.PngDecoder(), None, None
    notifications = []
    shared.notify = lambda: notifications.append(threading.get_ident())
    shared.touching = lambda: False
    shared.enable_files(str(root / 'cache'), lambda: idle)
    worker = shared.files

    worker.request(dict.fromkeys(keys[:18], str(image)), 6)
    time.sleep(.03)
    assert not worker.ready
    memory = 100000
    worker._retry_at = 0
    wait_for(lambda: set(worker.ready) == set(keys[:6]), worker.pump)
    time.sleep(.12)
    assert set(worker.ready) == set(keys[:6])
    idle = True
    worker._retry_at = 0
    wait_for(lambda: set(worker.ready) == set(keys[:18]), worker.pump)
    worker.request(dict.fromkeys(keys[6:], str(image)), 6)
    wait_for(lambda: set(worker.ready) == set(keys[6:]), worker.pump)
    assert len(list((root / 'cache').glob('*.xrgb'))) == 20
    workers = [thread for thread in threading.enumerate() if thread.name.startswith('thumbs_')]
    assert len(workers) == 1 and os.getpriority(os.PRIO_PROCESS, workers[0].native_id) == 19

    # A fresh worker can draw the retained raw data after the PNG source is gone.
    image.unlink()
    shared.enable_files(str(root / 'cache'), lambda: True)
    restarted = shared.files
    restarted.request({keys[-1]: None}, 1)
    wait_for(lambda: keys[-1] in restarted.ready, restarted.pump)
    assert restarted.ready[keys[-1]] == worker.ready[keys[-1]]
    shared.worker.shutdown()
    assert workers[0].ident in notifications

print('72 MiB guard, nice-19 priority, idle read-ahead, 18-image window, flash eviction and PNG-free cache hit passed')

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    moon.GCODES, moon.CACHE = temporary, str(root / 'cache')
    plate, small = root / 'plate.png', root / 'small.png'
    Image.new('RGBA', (512, 512), (200, 40, 50, 255)).save(plate)
    Image.new('RGBA', (128, 128), (200, 40, 50, 255)).save(small)
    name = 'fixture.gcode.3mf'
    item = root / name
    with zipfile.ZipFile(item, 'w') as archive:
        archive.writestr('Metadata/slice_info.config', '<plate/>')
        archive.writestr('Metadata/plate_1.gcode', '; total layer number: 10\n')
        archive.write(plate, 'Metadata/plate_1.png')
        archive.write(small, 'Metadata/plate_1_small.png')
    first = moon._meta_3mf(name, lambda: None)
    assert first['thumb_w'] == 512 and first['thumb_small_w'] == 128
    stamp = item.stat().st_mtime_ns
    with zipfile.ZipFile(item, 'a') as archive:
        archive.writestr('Metadata/additional', b'New file size with the same mtime')
    os.utime(item, ns=(stamp, stamp))
    second = moon._meta_3mf(name, lambda: None)
    assert first['_revision'][1] == second['_revision'][1]
    assert first['_revision'][2] != second['_revision'][2]
    assert first['thumb'] != second['thumb']

print('3MF selects the full plate image and versions extracted PNGs on size-only edits')
