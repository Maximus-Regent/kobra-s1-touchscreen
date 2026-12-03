"""Exercise the L8+KMS Files worker at each requested memory level."""
from concurrent.futures import Future
import logging
import os
from pathlib import Path
import sys
import tempfile
import threading

from PIL import Image

track = Path(__file__).resolve().parent
base = track.parent.parent / 'integ/sprint-stack/L8-kms-idle/app'
sys.path[:0] = [str(Path(sys.argv[1]) if len(sys.argv) > 1 else track / 'memgate'), str(base)]
import thumb_cache as cache


class GateTrace(logging.Handler):
    def __init__(self):
        super().__init__()
        self.transitions = []

    def emit(self, record):
        if record.msg.startswith('Files memory gate '):
            self.transitions.append(record.args[0])
            print(record.getMessage())


trace = GateTrace()
cache.files_log.addHandler(trace)
cache.files_log.setLevel(logging.INFO)

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    image = root / 'plate.png'
    large_image = root / 'large-plate.png'
    Image.new('RGBA', (256, 256), (200, 40, 50, 255)).save(image)
    Image.new('RGBA', (512, 512), (40, 200, 50, 255)).save(large_image)
    directory = root / 'xrgb'
    keys = [(f'{index}.gcode', 1, 60) for index in range(60)]
    memory_mib = 80
    cache.available_kib = lambda: memory_mib * 1024
    shared = cache.ThumbnailCache.__new__(cache.ThumbnailCache)
    shared.decoder, shared.pending, shared.worker = cache.PngDecoder(), None, None
    shared.notify = lambda: None
    shared.touching = lambda: False
    shared.enable_files(str(directory), lambda: True)
    window = shared.files

    def settle():
        if window._pending is not None:
            window._pending.result(timeout=5)
            window.pump()

    def request(start):
        window.request({key: str(large_image if index % 2 else image)
                        for index, key in enumerate(keys[start:start + 18])}, 6)
        settle()

    def sample_memory():
        # Trigger the memory check even when every requested thumbnail is resident.
        window._memory_check_at = 0
        window.pump()
        settle()

    def flash():
        return {path.name for path in directory.glob('*.xrgb')}

    try:
        request(0)
        assert set(window.ready) == set(keys[:18])
        assert len(flash()) == 18
        worker, = [thread for thread in threading.enumerate() if thread.name.startswith('thumbs_')]
        assert os.getpriority(os.PRIO_PROCESS, worker.native_id) == 19
        sample_memory()
        assert trace.transitions == ['admitted']
        print('80 MiB: visible page and read-ahead decoded')

        memory_mib = 45
        request(18)
        assert set(window.ready) == set(keys[18:36])
        assert len(flash()) == 36
        held_pixels = window.ready[keys[24]]
        print('45 MiB: new visible page and read-ahead decoded')

        memory_mib = 35
        sample_memory()
        assert set(window.ready) == set(keys[18:36])
        request(36)
        assert set(window.ready) == set(keys[36:42])
        assert len(flash()) == 36
        assert not window.allow_read_ahead
        print('35 MiB: uncached visible page decoded without read-ahead or flash writes')

        # Reuse a page with flash entries and restore its resident neighbors at 45 MiB.
        memory_mib = 45
        request(18)
        assert set(window.ready) == set(keys[18:36])
        memory_mib = 31
        sample_memory()
        assert set(window.ready) == set(keys[18:24])
        assert len(flash()) == 36
        print('31 MiB: neighbors dropped from RAM and flash preserved')

        memory_mib = 20
        sample_memory()
        assert set(window.ready) == set(keys[18:24])
        assert flash() == set(map(cache.files_cache_name, keys[18:24]))
        assert len(held_pixels) == cache.PIXEL_BYTES  # An LVGL descriptor can still hold this mapping.
        request(42)
        assert set(window.ready) == set(keys[42:48])
        assert not flash()
        print('20 MiB: flash and RAM pruned to the visible page; a new visible page still decoded')

        # A completed legacy future still owns its raw PNG scratch until the UI publishes it.
        completed = Future()
        completed.set_result(object())
        shared.pending = ('legacy', completed)
        request(0)
        assert not window.ready
        shared.pending = None
        window._retry_at = 0
        window.pump()
        settle()
        assert set(window.ready) == set(keys[:6])

        memory_mib = 45
        sample_memory()
        assert set(window.ready) == set(keys[:18])
        assert trace.transitions == ['admitted', 'hold', 'admitted', 'paused', 'critical', 'admitted']
        print('45 MiB recovery: read-ahead resumed and each gate transition logged once')
    finally:
        if shared.worker is not None:
            shared.worker.shutdown()
