"""Exercise the Files decode policy independently of the host renderer."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, sys.argv[1])
import files_thumb_pixels as pixels
import thumb_cache as cache

raw = bytearray(b'\xa0\x90\x80\xff' * (256 * 256))
calls = []


def decode(path):
    calls.append(path)
    return raw, 256, 256


def scale(_pixels, _sw, _sh, w, h):
    calls.append('native')
    return b'\xa0\x90\x80\xff' * (w * h)


scaler = pixels.native_scaler()
assert scaler.scale is None
cache.available_kib = lambda: 80 * 1024
owner = SimpleNamespace(decoder=SimpleNamespace(decode_path=decode), pending=None, notify=None)
with tempfile.TemporaryDirectory() as state:
    window = cache.FilesThumbnailWindow(str(Path(state) / 'cache'), lambda: True, owner)
    files = (('a', 'plate-a'), ('b', 'plate-b'))
    window._window = files, 1
    window._prepare_window(window._window)
    assert calls == ['plate-a']
    assert list(window.ready) == ['a']
    window._window = files[1:], 1
    window._prepare_window(window._window)
    assert calls == ['plate-a', 'plate-b'], 'Speculative miss blocked a newly visible tile'
    assert list(window.ready) == ['b']

    calls.clear()
    scaler.scale, scaler._downscale_native = object(), scale
    window._window = (('c', 'plate-c'),), 0
    window._prepare_window(window._window)
    assert calls == [] and not window.ready, 'Available native scaler bypassed the hidden-window gate'
    window._window = (('c', 'plate-c'), ('d', 'plate-d')), 1
    window._prepare_window(window._window)
    assert calls == ['plate-c', 'native', 'plate-d', 'native']

scaler.scale = None
polls = 0


def input_arrived():
    global polls
    polls += 1
    return polls < 3


try:
    scaler.downscale(raw, 256, 256, 68, 68, visible=input_arrived)
except pixels.FallbackPaused:
    pass
else:
    raise AssertionError('Fallback ignored UI cancellation')

pixels.FALLBACK_CPU_NS = 0
try:
    scaler.downscale(raw, 256, 256, 68, 68, visible=lambda: True)
except TimeoutError:
    pass
else:
    raise AssertionError('Fallback ignored its CPU budget')

print('Passed visible-only area fallback, speculative promotion, hidden native skip, native read-ahead, input cancellation, and CPU cap')
