#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
export PYTHONDONTWRITEBYTECODE=1
python3 - <<'PY'
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from kms_display import Scanout
from kms_motion import AppMotion, FRAME_BYTES, Pixels, Transition, WIDTH, HEIGHT, pixels

for filename in Path().glob('*.py'):
    ast.parse(filename.read_text(), filename=str(filename))

with patch('kms_display.Display') as new_display:
    new_display.return_value.create_buffer.side_effect = [
        (1, WIDTH * 4, bytearray(FRAME_BYTES)), (2, WIDTH * 4, bytearray(FRAME_BYTES))]
    scanout = Scanout(SimpleNamespace(from_buffer=lambda fmt, buf: memoryview(buf)), bytearray(FRAME_BYTES))
    assert len(scanout.pages) == 2 and scanout.previous == [(0, WIDTH, HEIGHT)]
print('Pipeline Scanout constructor passes with two mock dumb pages')

renderer = Pixels(Path('build/kms_pixels-host.so').resolve())
stride = WIDTH + 8
old, new = (bytearray(Path('build', name + '.raw').read_bytes()) for name in ('home', 'filament'))
out = bytearray(b'\x7f' * (stride * HEIGHT * 4))
for x in (0, 1, 17, WIDTH // 2, WIDTH - 1, WIDTH):
    for left, right in ((old, new), (new, old)):
        renderer.slide(pixels(out), stride, pixels(left), pixels(right), x)
        for y in range(HEIGHT):
            expected = left[(y * WIDTH + x) * 4:(y + 1) * WIDTH * 4] + right[y * WIDTH * 4:(y * WIDTH + x) * 4]
            start = y * stride * 4
            assert out[start:start + WIDTH * 4] == expected, (x, y)
            assert out[start + WIDTH * 4:start + stride * 4] == b'\x7f' * 32
for a in (0, 1, 128, 255, 256):
    renderer.fade(pixels(out), stride, pixels(old), pixels(new), a)
    for y in range(HEIGHT):
        lo, hi = y * WIDTH * 4, (y + 1) * WIDTH * 4
        expected = bytes((x * (256 - a) + z * a + 128) >> 8 for x, z in zip(old[lo:hi], new[lo:hi]))
        start = y * stride * 4
        assert out[start:start + WIDTH * 4] == expected, (a, y)
        assert out[start + WIDTH * 4:start + stride * 4] == b'\x7f' * 32
print('All pixels match in both slide directions, six offsets and five fade weights')

class Device:
    caps = {'monotonic': 1}
    original = SimpleNamespace(mode=SimpleNamespace(htotal=820, vtotal=500, clock=31250))

    def __init__(self):
        self.now = 2_000_000_000
        self.seq = 0xfffffffe
        self.pending = False
        self.offsets = []

    def create_page(self, width):
        return SimpleNamespace(pixels=bytearray(width * HEIGHT * 4), pitch=width * 4)

    def pan(self, page, x, *, test=False):
        if not test:
            assert not self.pending
            self.pending = True
            self.offsets.append(x)

    def sequence(self):
        return self.seq, self.now

    def event(self, timeout=0):
        assert self.pending
        if timeout == 0:
            return None
        self.pending = False
        self.seq = (self.seq + 1) & 0xffffffff
        self.now += 13_120_000
        return self.seq, self.now

for direction in (False, True):
    device = Device()
    with patch('kms_motion.time.monotonic_ns', lambda: device.now):
        t = Transition(device, renderer, 'pan', direction)
        t.outgoing(bytearray(FRAME_BYTES))
        t.incoming(bytearray(FRAME_BYTES))
        assert t.step() is False and device.pending
        assert t.step() is False and len(device.offsets) == 1
        for _ in range(30):
            if t.step(wait=.02):
                break
            assert len(device.offsets) < 30
        else:
            raise AssertionError('Transition did not reach its terminal frame')
        assert len(t.rows) == 22
        assert t.rows[-1]['progress'] == WIDTH
        assert t.rows[1]['seq'] == 0
        assert device.offsets[-1] == (0 if direction else WIDTH)
        assert device.offsets == sorted(set(device.offsets), reverse=direction)
print('Atomic schedule advances one offset per frame in both directions, including 32-bit sequence wrap')

clock = Device()
clock.pages = [clock.create_page(WIDTH), clock.create_page(WIDTH)]
source = bytearray(b'\x11' * FRAME_BYTES)
ffi = SimpleNamespace(from_buffer=lambda fmt, buf: memoryview(buf), release=lambda ref: ref.release())
pipeline_state = SimpleNamespace(front=0, back=1, pending=None, device=clock, ffi=ffi,
                                 shadow=source, pixels=memoryview(source), settle=lambda: None)
pipeline = SimpleNamespace(scanout=pipeline_state)
timer = SimpleNamespace(paused=False, ready=lambda: None)
timer.pause = lambda: setattr(timer, 'paused', True)
timer.resume = lambda: setattr(timer, 'paused', False)
clock.legacy_flip = lambda page: clock.pan(page, 0)
real_event = clock.event
clock.event = lambda wait=0: real_event(.02)
incoming = bytearray(b'\x77' * FRAME_BYTES)
with (patch('kms_motion.Pixels', lambda: renderer),
      patch('kms_motion.time.monotonic_ns', lambda: clock.now),
      patch.object(Transition, 'evidence')):
    app_motion = AppMotion('fade', pipeline, timer)
    app_motion.begin(True)
    assert app_motion.transition.old is source and pipeline_state.shadow is not source
    for i in range(20):
        app_motion.update(lambda: pipeline_state.shadow.__setitem__(slice(None), incoming))
        if app_motion.transition is None:
            break
        assert timer.paused
    else:
        raise AssertionError('Fade never returned to the pipeline')
    assert not timer.paused and len(clock.offsets) == 17
    assert clock.pages[pipeline_state.front].pixels == incoming
    assert pipeline_state.previous == [(0, WIDTH, HEIGHT)] and pipeline_state.pending is None
    assert source == bytearray(b'\x11' * FRAME_BYTES)
print('Fade swaps shadows and hands the 17th presented page to LVGL without another copy or commit')
PY
