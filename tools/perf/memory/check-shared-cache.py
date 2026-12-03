"""Check shared-worker admission while a Pipeline result owns decoded scratch."""
from concurrent.futures import Future
import sys
from types import SimpleNamespace

sys.path.insert(0, sys.argv[1])
from thumb_cache import FilesThumbnailWindow


future = Future()
future.set_result(object())
shared = SimpleNamespace(pending=(('pipeline',), future), notify=None)
window = FilesThumbnailWindow(None, lambda: True, shared)
key = ('size-aware.gcode', 100, 12345)
window._window = (((key, 'source'),), 1)
requests = []


def load(revision, source):
    requests.append((revision, source))
    return b'image'


window._load = load
window._run()
if '--before' in sys.argv:
    assert requests == [(key, 'source')]
    print('The base started a Files decode while Pipeline still held its result.')
    raise SystemExit(0)
assert not requests
shared.pending = None
window._run()
assert requests == [(key, 'source')]
assert window.ready[key] == b'image'
print('Files deferred while Pipeline held its result, then published the exact requested revision.')
