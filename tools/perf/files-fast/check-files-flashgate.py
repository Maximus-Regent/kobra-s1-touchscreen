"""Verify raw flash hits while a completed Pipeline job still owns scratch."""
from concurrent.futures import Future
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, sys.argv[1])
import thumb_cache as cache

old = '--before' in sys.argv
cache.available_kib = lambda: 72_000
decoded = []
published = []
raw = bytes(cache.PIXEL_BYTES)


def decode(source):
    decoded.append(source)
    return raw, cache.WIDTH, cache.HEIGHT


cache.convert = lambda pixels, *_args, **_kwargs: pixels
completed = Future()
completed.set_result(bytearray(4 * 1024 * 1024))
owner = SimpleNamespace(decoder=SimpleNamespace(decode_path=decode),
                        pending=('legacy', completed), notify=lambda: published.append(True))

with tempfile.TemporaryDirectory() as root:
    local = Path(root)
    window = cache.FilesThumbnailWindow(str(local), lambda: True, owner)
    entries = tuple((f'part{i}', f'plate{i}.png') for i in range(7))
    for key, _ in entries[1:]:
        (local / cache.files_cache_name(key)).write_bytes(raw)
    window._window = entries, 6
    window._prepare_window(window._window)
    assert not decoded
    if old:
        assert not published and not window.ready
        print('Before: completed Pipeline result blocks the five visible flash hits')
    else:
        assert len(published) == 5 and set(window.ready) == {key for key, _ in entries[1:6]}
        print('After: five flash hits publish while PNG scratch and read-ahead stay blocked')

    owner.pending = None
    window._window = entries, 0
    window._prepare_window(window._window)
    assert not decoded
    assert 'part6' not in window.ready
    if not old:
        assert len(published) == 5
    window._window = entries, 6
    window._prepare_window(window._window)
    assert decoded == ['plate0.png']
    assert len(window.ready) == 7
    print('Hidden window does no work. Once visible and scratch is released, only the actual miss decodes.')
