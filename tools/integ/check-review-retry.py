"""Force a thumbnail deadline publication to overlap a new UI request."""

from pathlib import Path
import sys
import threading
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import thumb_cache


def overlap(change):
    window = thumb_cache.FilesThumbnailWindow('/unused', lambda: False, SimpleNamespace())
    window.pump = lambda: None
    window.request({'old': 'fixture.png'}, 1)
    old = window._window
    worker_has_deadline = threading.Event()
    ui_entered = threading.Event()
    release_worker = threading.Event()

    def delayed_clock():
        worker_has_deadline.set()
        if not release_worker.wait(2):
            raise RuntimeError('Test did not release the thumbnail worker')
        return 123.0

    def change_window():
        ui_entered.set()
        change(window)

    with patch.object(thumb_cache.time, 'monotonic', delayed_clock):
        worker = threading.Thread(target=window._retry_window, args=(old, 30))
        worker.start()
        assert worker_has_deadline.wait(2)
        ui = threading.Thread(target=change_window)
        ui.start()
        assert ui_entered.wait(2)
        release_worker.set()
        worker.join(2)
        ui.join(2)
        assert not worker.is_alive() and not ui.is_alive()

    assert window._window is not old
    assert window._retry_at == 0
    window._retry_window(old, 1)
    assert window._retry_at == 0
    with patch.object(thumb_cache.time, 'monotonic', return_value=123):
        window._retry_window(window._window, 1)
    assert window._retry_at == 124


if __name__ == '__main__':
    overlap(lambda window: window.request({'new': 'next.png'}, 1))
    overlap(lambda window: window.set_lean(True))
    print('PASS: previous worker cannot postpone a new Files request or a LEAN reprioritization')
