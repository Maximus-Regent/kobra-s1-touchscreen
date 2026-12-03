"""Verify dirty console mirroring with the existing strict KMS ownership model."""

from runpy import run_path
import sys
from unittest.mock import patch


suite = sys.argv.pop(2)
namespace = run_path(suite)
kms = namespace['kms']
fixture = namespace['Ownership']()
fixture.setUp()
scanout = fixture.create()


def mirror():
    with patch.object(kms.time, 'monotonic', return_value=scanout.service_deadline):
        scanout.service()


try:
    fixture.write(scanout, 1)
    scanout.drain_events()
    mirror()
    assert fixture.ffi.console == b'\x01' * kms.SIZE

    first = (12, 7, 4)
    second = (2 * kms.STRIDE + 252, 9, 6)
    fixture.write(scanout, 2, *first)
    fixture.write(scanout, 3, *second)
    assert fixture.ffi.console == b'\x01' * kms.SIZE
    scanout.wait_idle()
    with patch.object(scanout, '_copy', wraps=scanout._copy) as copy:
        mirror()
    assert [call.args[1:] for call in copy.call_args_list] == [first, second]
    assert fixture.ffi.console == scanout._device.pages[scanout._device.front][:]

    # On graceful close a newer prepared page can have replaced shadow, while
    # the old front remains the newest confirmed image. The mirror uses front.
    fixture.write(scanout, 4, *first)
    fixture.write(scanout, 5, *second)
    confirmed = scanout._device.pages[scanout._pending.fb_id][:]
    with patch.object(kms.os, 'close'):
        scanout.close()
    assert fixture.ffi.console == confirmed
    print('PASS: boot mirror, two deferred partial flips and close with shadow ahead matched full console RGB')
finally:
    fixture.doCleanups()
