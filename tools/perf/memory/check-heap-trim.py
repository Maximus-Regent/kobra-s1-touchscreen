"""Check the app's allocator gate and idle callback using isolated libc doubles."""
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, sys.argv[1])
from heap_trim import HeapTrim


with patch('ctypes.CDLL', return_value=SimpleNamespace()):
    manager = HeapTrim()
    manager.start(Mock(), Mock())
    assert manager.trim is None and manager.timer is None

libc = SimpleNamespace(malloc_trim=Mock(return_value=1), mallopt=Mock())
with patch('ctypes.CDLL', return_value=libc), patch('os.confstr', return_value=None):
    manager = HeapTrim()
    app = SimpleNamespace(last_touch=9, touching=lambda: False, modal_open=lambda: False)
    timer = Mock()
    lv = SimpleNamespace(timer_create=Mock(return_value=timer))
    busy = Mock(return_value=True)
    manager.start(lv, app, busy=busy)
    libc.mallopt.assert_not_called()
    with patch('heap_trim.time.monotonic', return_value=10):
        manager._when_idle(timer)
    libc.malloc_trim.assert_not_called()
    with patch('heap_trim.time.monotonic', return_value=12):
        manager._when_idle(timer)
    libc.malloc_trim.assert_not_called()
    busy.return_value = False
    with patch('heap_trim.time.monotonic', return_value=12):
        manager._when_idle(timer)
    libc.malloc_trim.assert_called_once_with(0)
    timer.pause.assert_called_once()

print('Missing symbol disabled the timer. uClibc used trim(0) after input went idle without mallopt.')
