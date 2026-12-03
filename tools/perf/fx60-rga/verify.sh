#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash build.sh
bash make-patch.sh
${CXX:-g++} -std=gnu++17 -Wall -Wextra -Werror -isystem ../rga/.reference/include \
    check-blend-packing.cpp -o .build/check-blend-packing
.build/check-blend-packing
echo 'Blend packing checks passed for all three proposals'
for script in run-panel.sh update-staged.sh retest.sh refresh-retest-stage.sh summarize-retest.sh; do bash -n "$script"; done
for script in panel-session.sh retest-session.sh; do sh -n "$script"; done
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import ast
from pathlib import Path
for name in ('main.py', 'demo.py', 'kms_display.py', 'fx_transition.py', 'fx_scanout.py', 'trial_input.py',
             'summarize.py', 'summarize-retest.py'):
    ast.parse(Path(name).read_text(), filename=name)

from types import SimpleNamespace
from unittest.mock import patch
import sys
try:
    import cffi
except ModuleNotFoundError:
    sys.modules['cffi'] = SimpleNamespace(FFI=lambda: SimpleNamespace(cdef=lambda declarations: None))
from fx_transition import Transition, Compositor
from fx_scanout import Scanout as DRMScanout
import struct

class Clock:
    now = 2_000_000_000
    first = now
    def tick(self):
        return self.now

class Scanout:
    period = 13_120_000
    front = 1
    pending = None
    epoch = 0xfffffff5
    last_event_wake_ns = 0

    def prepare(self):
        return 1 - self.front

    def vblank(self):
        return self.epoch, clock.first

    def queue_page(self, page):
        assert self.pending is None and page != self.front
        self.pending = page
        self.slot = (clock.now - clock.first) // self.period + 1

    def event(self, wait=0):
        due = clock.first + self.slot * self.period
        if wait:
            clock.now = max(clock.now, due)
        if clock.now >= due:
            self.last_event_wake_ns = clock.now
            self.front, self.pending = self.pending, None
            return self.front, (self.epoch + self.slot) & 0xffffffff, due

def case(width, kind, direction, interrupt=False):
    global clock
    clock = Clock()
    device = Scanout()
    ops = []
    def operation(name, *args):
        page = args[1] if name == 'blit' else args[0]
        assert device.pending is None and page != device.front
        if name == 'blit':
            _, _, source_x, dest_x, y, w, h = args
            assert w >= 2 and h == 480 and source_x + w <= 800 and dest_x + w <= 800
        ops.append((name, args))
        return 100_000

    fx = SimpleNamespace(device=device, operation=operation, worker_cpu=0, blend_trial_variant=None, request_trace=[])
    fx.compose = Compositor.compose.__get__(fx)
    with patch('fx_transition.time.monotonic_ns', clock.tick):
        animation = Transition(fx, kind, width, direction)
        for _ in range(900):
            if animation.step():
                break
            if interrupt and len(animation.frames) == 1 and animation.submitted:
                animation.finish()
                assert [frame['index'] for frame in animation.frames] == [1, 2, animation.count]
                assert animation.frames[-1]['progress'] == 1
                assert animation.frames[-1]['target_sequence'] is None and device.pending is None
                return
            clock.now += 500_000
        assert not interrupt
        assert len(animation.frames) == animation.count
        assert all(frame['sequence'] == frame['target_sequence'] for frame in animation.frames)
        assert len({frame['progress'] for frame in animation.frames}) == animation.count
        assert animation.frames[-1]['progress'] == 1
        assert sum(1 for frame in animation.frames if frame['rail_update']) == (0 if width == 800 else 2)
        if kind == 'fade':
            assert sum(name == 'blend' for name, _ in ops) == animation.count - 1
        else:
            assert sum(name == 'slide' for name, _ in ops) == animation.count - 1

for extent in (696, 800):
    for mode in ('slide', 'fade'):
        for direction in (-1, 1):
            case(extent, mode, direction)
case(696, 'slide', 1, interrupt=True)

scanout = DRMScanout.__new__(DRMScanout)
scanout.fd, scanout.pending, scanout.pipeline = 11, 1, None
other = struct.pack('=IIQ', 0x401, 16, 0)
flip = struct.pack('=IIQIIII', 2, 32, 0, 21, 123, 73, 0)
with patch('fx_scanout.select.select', return_value=([11], [], [])), patch('fx_scanout.os.read', return_value=other + flip + other):
    assert scanout.event() == (1, 73, 21_000_123_000)

class StalledChannel:
    def settimeout(self, seconds):
        assert 0 < seconds <= .12
    def sendall(self, packet):
        assert len(packet) == 32
    def recv(self, size):
        raise TimeoutError('simulated blocked RGA worker')

blocked = Compositor.__new__(Compositor)
blocked.channel, blocked.failed = StalledChannel(), False
try:
    blocked.operation('blit', 1, 0, 0, 0, 0, 16, 13)
except RuntimeError as error:
    assert blocked.failed and 'simulated blocked RGA worker' in str(error)
else:
    raise AssertionError('RGA worker timeout did not retire the compositor')

print('Eight native-paced KMS schedules, in-flight interruption, multi-event reads and the job timeout passed')
PY
