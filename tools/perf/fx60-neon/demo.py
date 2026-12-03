"""Run static A/B scenes. Only execute while holding the panel lock."""
import argparse
import hashlib
import mmap
import signal
import time

from fx60 import Compositor, FX_FFI, SIZE, emit, emit_trace
from kms_display import Scanout


def load(path, pointer):
    with open(path, 'rb', buffering=0) as image:
        if image.readinto(FX_FFI.buffer(pointer, SIZE)) != SIZE or image.read(1):
            raise ValueError(f'{path} has the wrong length')


def benchmark(compositor, scanout, repeats):
    incoming = bytearray(SIZE)
    next_pixels = FX_FFI.from_buffer('uint8_t[]', incoming)
    load('home.raw', scanout.pixels)
    load('filament.raw', next_pixels)
    a = scanout.pixels
    page = scanout.pages[scanout.back][2]
    wall = FX_FFI.new('uint64_t *')
    cpu = FX_FFI.new('uint64_t *')
    # Run bandwidth before any animation. Limit each transfer batch to eight frames.
    for index in range(repeats):
        for name, dst, src in (('ram-to-ram', next_pixels, a),
                               ('ram-to-kms', page, a), ('kms-to-ram', next_pixels, page)):
            for bursts in (index % 2, 1 - index % 2):
                compositor.lib.fx_bandwidth(dst, src, bursts, 8, wall, cpu)
                emit('bandwidth', repeat=index + 1, path=name, bursts=bursts, bytes=8 * SIZE,
                     wall=wall[0], cpu=cpu[0])
                time.sleep(.1)
    load('filament.raw', next_pixels)
    expected = hashlib.sha256(incoming).digest()
    for index in range(repeats):
        for effect in ('slide', 'fade'):
            modes = [(False, True, True), (True, True, True)]
            modes.append((True, False, True) if effect == 'slide' else (True, True, False))
            if index % 2:
                modes.reverse()
            for content, bursts, dirty_only in modes:
                fb_id, mapping, back_pixels = scanout.pages[scanout.back]
                FX_FFI.memmove(back_pixels, a, SIZE)
                scanout.device.flip(fb_id)
                scanout.front, scanout.back = scanout.back, 1 - scanout.back
                time.sleep(.1)
                surface = compositor.surface(scanout, next_pixels, dirty_only=dirty_only)
                compositor.run(surface, effect, content, index % 2, bursts)
                trace = compositor.trace[0]
                observed = scanout.device.read_crtc(scanout.device.original.crtc_id).buffer_id
                emit_trace(trace, repeat=index + 1, effect=effect, content=content,
                           active_fb=observed, bursts=bursts, dirty_only=dirty_only, source='demo')
                if trace.error:
                    raise RuntimeError(f'native page flip failed with errno {trace.error}')
                scanout.front, scanout.back = trace.front, 1 - trace.front
                selected, mapping, _ = scanout.pages[trace.front]
                if selected != observed or hashlib.sha256(mapping).digest() != expected:
                    raise RuntimeError(f'{effect} CRTC did not select the exact incoming pixels')
                time.sleep(.1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    compositor = Compositor()
    if args.probe:
        print('ARM CFFI loader opened', flush=True)
        return

    def finish(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, finish)
    signal.signal(signal.SIGINT, finish)
    with open('/dev/fb0', 'r+b', buffering=0) as fb, mmap.mmap(fb.fileno(), SIZE) as framebuffer:
        scanout = Scanout(FX_FFI, framebuffer)
        try:
            benchmark(compositor, scanout, args.repeats)
        finally:
            scanout.close()
            emit('restored', framebuffer=scanout.device.original.buffer_id)


if __name__ == '__main__':
    main()
