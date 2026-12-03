"""Check page ownership and the first two partial frames after a snapshot cut."""
from types import SimpleNamespace
from unittest.mock import patch

from cffi import FFI
import kms_display as kms


class Device:
    fd = 3
    flip_deadline = 1.0

    def __init__(self):
        self.submitted = []
        self.pending = False
        self.buffer_id = 0

    def create_buffer(self):
        self.buffer_id += 1
        return self.buffer_id, self.buffer_id, kms.STRIDE, bytearray(kms.SIZE)

    def remember_console(self):
        pass

    def queue(self, fb_id):
        assert not self.pending
        self.pending = True
        self.submitted.append(fb_id)

    def wait(self):
        assert self.pending
        self.pending = False
        return 42


ffi = FFI()
device = Device()
with patch.object(kms, 'Display', return_value=device), patch.object(kms, 'available_kib', return_value=90000):
    if hasattr(kms.Scanout, 'collect_flip'):
        boot_pixels = bytearray(b'B' * kms.SIZE)
        boot = kms.Scanout(ffi, boot_pixels)
        if hasattr(boot, '_first_mirror'):
            home = ffi.new('uint8_t[]', b'H' * kms.SIZE)
            boot.write(lambda src, dest, *_: ffi.memmove(dest, src, kms.SIZE),
                       home, 0, 800, 480, kms.STRIDE, True)
            assert boot_pixels[0] == ord('B') and device.submitted == [1]
            boot.collect_flip()
            assert boot_pixels[0] == ord('H')
            print('First normal flip leaves fbcon untouched until DRM completion')
        device.__init__()
    fb0 = bytearray(kms.SIZE)
    scanout = kms.Scanout(ffi, fb0)

snap_pixels = ffi.from_buffer('uint8_t[]', bytearray(b'\x3a' * kms.SIZE))
snapshot = kms.Snapshot(kms.Page(3, 3, kms.STRIDE, snap_pixels), -1, None)
scanout._snapshots.append(snapshot)


def rotate(source, dest, width, height, src_stride, dest_stride):
    assert height == 1
    ffi.memmove(dest, source, width * 4)


assert scanout.present_snapshot(snapshot)
assert device.submitted == [3] and scanout.try_begin_frame() is None
assert not scanout.snapshot_writable(snapshot)
if hasattr(scanout, '_first_mirror'):
    assert fb0[:8] == bytes(8)
red = ffi.new('uint8_t[]', b'abcd')
scanout.write(rotate, red, 0, 1, 1, 4, True)
assert device.submitted == [3] and device.pending
scanout.collect_flip()
assert device.submitted == [3, 1] and device.pending
assert not scanout.snapshot_writable(snapshot)
scanout.wait_idle()
assert scanout.snapshot_writable(snapshot)
assert fb0[:8] == b'abcd::::'

blue = ffi.new('uint8_t[]', b'efgh')
scanout.write(rotate, blue, 4, 1, 1, 4, True)
assert device.submitted == [3, 1, 2]
scanout.wait_idle()
first = scanout.try_begin_frame()
assert bytes(ffi.buffer(first.pixels, 12)) == b'abcd::::::::'
green = ffi.new('uint8_t[]', b'ijkl')
scanout.write(rotate, green, 8, 1, 1, 4, True)
assert device.submitted == [3, 1, 2, 1]
assert bytes(ffi.buffer(first.pixels, 16)) == b'abcdefghijkl::::'
assert fb0[:16] == b'abcdefghijkl::::'

# While a normal page is queued, its alternate can still be on screen.
visible = scanout._pages[1][0]
yellow = ffi.new('uint8_t[]', b'mnop')
scanout.write(rotate, yellow, 12, 1, 1, 4, True)
assert bytes(ffi.buffer(visible.pixels, 16)) == b'abcdefgh::::::::'
scanout.collect_flip()
assert device.submitted == [3, 1, 2, 1, 2]
assert bytes(ffi.buffer(visible.pixels, 20)) == b'abcdefghijklmnop::::'
scanout.wait_idle()
print('Verified nonblocking snapshot queue, next-flip correction, and staged ordinary damage')
