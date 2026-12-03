"""Probe the native scaler and exercise fallback and worker errors in an isolated app."""
import os
import sys

if os.environ.get('KOBRA_SCALER_STDLIB'):
    sys.path.append(os.environ['KOBRA_SCALER_STDLIB'])
sys.path.insert(0, sys.argv[1])
import files_thumb_pixels as pixels


def image(width, height):
    return bytes((row + column) % 2 * 255 if component != 3 else 255
                 for row in range(height) for column in range(width) for component in range(4))


# Exact coverage preserves the mean of a high-frequency checkerboard.
half = pixels.area_downscale(image(8, 8), 8, 8, 4, 4)
assert set(half[:3]) == {128} and all(value == 255 for value in half[3::4])
odd = pixels.area_downscale(image(13, 11), 13, 11, 5, 7)
assert len(odd) == 5 * 7 * 4 and min(odd[0::4]) >= 110 and max(odd[0::4]) <= 145

if len(sys.argv) > 2:
    pixels.VENDOR_LIB = sys.argv[2]
    scaler = pixels.LanczosScaler()
    assert scaler.scale is not None, 'Native swscale bindings were unavailable'
    raw = image(256, 256)
    result = scaler.downscale(bytearray(raw), 256, 256, 68, 68)
    assert len(result) == 68 * 68 * 4 and 100 <= result[(34 * 68 + 34) * 4] <= 155
    print('Exact ARM vendor bindings scaled a 256×256 checkerboard through sws_scale')

    real_cdll = pixels.ct.CDLL

    class CachedOnly:
        def __init__(self, library):
            self.library = library

        def __getattr__(self, name):
            if name == 'sws_getContext':
                raise AttributeError('test missing export')
            return getattr(self.library, name)

    def cached_bind(filename, *args, **kwargs):
        library = real_cdll(filename, *args, **kwargs)
        return CachedOnly(library) if filename.endswith('libswscale.so.6') else library

    pixels.ct.CDLL = cached_bind
    try:
        alternate = pixels.LanczosScaler()
        assert alternate.scale is not None
        assert alternate.downscale(bytearray(raw), 256, 256, 68, 68) == result
    finally:
        pixels.ct.CDLL = real_cdll
    print('sws_getCachedContext alternate matched native Lanczos byte for byte')
    sys.exit()

from pathlib import Path
import logging
import struct
import tempfile
import time
import zlib
import thumb_cache as cache


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages = []

    def emit(self, record):
        self.messages.append(record)


log = logging.getLogger('ui.files')
log.setLevel(logging.INFO)
capture = Capture()
log.addHandler(capture)

with tempfile.TemporaryDirectory() as temp:
    pixels.VENDOR_LIB = temp
    real_cdll = pixels.ct.CDLL
    pixels.ct.CDLL = lambda *_args, **_kwargs: object()
    try:
        for size in (256, 512):
            result = pixels.convert(image(size, size), size, size)
            assert len(result) == 200 * 100 * 4
            assert 100 < result[(20 * 200 + 100) * 4] < 155
    finally:
        pixels.ct.CDLL = real_cdll
    failures = [r for r in capture.messages if 'scaler lookup' in r.msg]
    assert len(failures) == 1 and failures[0].exc_info and 'av_get_pix_fmt' in failures[0].getMessage()
    assert 'PIL' not in sys.modules
    print('256×256 and 512×512 area fallbacks completed with one named traceback and no Pillow')

    original_kib = cache.available_kib
    cache.available_kib = lambda: 45 * 1024
    shared = cache.ThumbnailCache.__new__(cache.ThumbnailCache)
    shared.decoder, shared.pending, shared.worker = cache.PngDecoder(), None, None
    shared.notify = None
    shared.touching = lambda: False
    shared.enable_files(str(Path(temp) / 'xrgb'), lambda: True)
    window = shared.files
    good = bytes(cache.PIXEL_BYTES)

    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))

    png = Path(temp) / 'plate.png'
    rows = (b'\0' + b'\x40\x80\xc0\xff' * 256) * 256
    png.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 256, 256, 8, 6, 0, 0, 0))
                    + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
    stat = png.stat()
    key = (str(png), stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, 200, 100)
    assert shared.decoder.decode(key)[1:] == (256, 256)
    cache.available_kib = lambda: 35 * 1024
    assert shared.decoder.decode(key) is None
    cache.available_kib = lambda: 45 * 1024

    def lookup_failure(*_args, **_kwargs):
        raise AttributeError('Unable to resolve symbol', name='test_lookup')

    window._load = lambda key, *args, **kwargs: good if key == 'good' else lookup_failure()
    try:
        for key in ('bad', 'bad-again'):
            window.request({key: 'plate.png', 'good': 'fit.png'}, 2)
            window._pending.result(timeout=5)
            window.pump()
            assert window.ready == {'good': good}
        window._check_memory = lookup_failure
        window._memory_check_at = 0.0
        window.pump()
        window._pending.result(timeout=5)
        window.pump()
        assert 0 < window._retry_at - time.monotonic() <= 1
        errors = [r for r in capture.messages if 'Files thumbnail %s%s' in r.msg]
        assert len(errors) == 2 and all(r.exc_info and 'test_lookup' in r.getMessage() for r in errors)
        assert cache.MIN_AVAILABLE_KIB == 40 * 1024
        print('Per-tile failures isolated, outer failure retried, and legacy prewarm admits at 45 MiB')
    finally:
        cache.available_kib = original_kib
        shared.worker.shutdown()
