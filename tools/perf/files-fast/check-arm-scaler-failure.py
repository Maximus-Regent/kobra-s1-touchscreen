"""Reproduce the C-arm Files worker failure using a DSO with a missing export."""
import logging
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import traceback

from PIL import Image

track = Path(__file__).resolve().parent
base = track.parent.parent / 'integ/sprint-stack/L8-kms-idle-noflash-memgate/app'
sys.path.insert(0, str(base))
import files_thumb_pixels as pixels
import thumb_cache as cache

logging.basicConfig(level=logging.INFO, format='%(name)s %(levelname)s %(message)s')
cache.available_kib = lambda: 72728

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    vendor = root / 'vendor'
    vendor.mkdir()
    subprocess.run(
        ['cc', '-shared', '-fPIC', '-x', 'c', '-o', str(vendor / 'libavutil.so.57'), '-'],
        input=b'int mock_only(void) { return 0; }\n', check=True)
    Image.new('RGBA', (256, 256), (180, 75, 45, 255)).save(root / 'resize.png')
    Image.new('RGBA', (64, 64), (180, 75, 45, 255)).save(root / 'fits.png')
    pixels.VENDOR_LIB = str(vendor)

    shared = cache.ThumbnailCache.__new__(cache.ThumbnailCache)
    shared.decoder, shared.pending, shared.worker = cache.PngDecoder(), None, None
    shared.notify = None
    shared.touching = lambda: False
    shared.enable_files(str(root / 'xrgb'), lambda: True)
    window = shared.files
    sources = {(name, 1, 100): str(root / f'{name}.png') for name in ('absent', 'resize', 'fits')}
    try:
        window.request(sources, len(sources))
        error = window._pending.exception(timeout=5)
        assert isinstance(error, AttributeError), error
        assert 'av_get_pix_fmt' in str(error), error
        traceback.print_exception(error)
        window.pump()
        assert not window.ready
        assert window._retry_at == float('inf')
        print('A missing vendor export aborted the admitted batch before the later valid file.', flush=True)

        # The host fallback demonstrates that the same sources work once the
        # scaler can initialize. The pressure monitor can retry an unchanged window.
        pixels.VENDOR_LIB = str(root / 'missing-vendor')
        window._memory_check_at = time.monotonic() - 1
        window.pump()
        window._pending.result(timeout=5)
        assert set(window.ready) == set(sources) - {('absent', 1, 100)}
        assert all(len(result) == 200 * 100 * 4 for result in window.ready.values())
        print('The unchanged window retried and published both 200×100 XRGB images.', flush=True)
    finally:
        if shared.worker is not None:
            shared.worker.shutdown()
