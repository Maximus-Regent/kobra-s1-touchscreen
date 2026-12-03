"""Exercise turntable motion with a deterministic clock and a pointer stub."""
import sys
from collections import deque
from enum import IntEnum
from pathlib import Path
from types import SimpleNamespace as NS


class Events(IntEnum):
    PRESSED = 1
    PRESSING = 2
    PRESS_LOST = 3
    RELEASED = 11


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.modules['lvgl'] = NS(EVENT_CODE=Events, refr_now=lambda display: None,
                         timer_create=lambda *args: NS(ready=lambda: None, delete=lambda: None))
import hero3d


clock = NS(now=10.0)
hero3d.time = NS(monotonic=lambda: clock.now)
h = hero3d.Hero3D.__new__(hero3d.Hero3D)
h.assets = NS(count=72)
h.image = object()
h.display = None
h.ok, h.variant = True, True
h.timer = h.motion = None
h.position, h.frame = 0.0, 0
h.pressed = h.scrubbing = False
h.can_animate = lambda: True
h.guard = lambda: False
h.point = NS(_pointer=[NS(x=0)])
h.touch = NS(get_point=lambda point: None)
h.color = None
h.boot_frozen = False
h._boot_return = False
h._boot_needs_live_frame = False
h.samples = deque(maxlen=12)
h.intro_pending, h.return_due = 'intro', 0
h.intro_mode = 'spin'
h.intro_deadline = clock.now + 1.5


def display(force=False):
    h.frame = round(h.position) % 72
    return True


def touch(code, x):
    h.point._pointer[0].x = x
    h._touch_event(NS(get_code=lambda: code.value))


h._present = display
h.update(None, True)
assert h.frame == 0 and h.motion is None
h.home_loaded(True)
clock.now += .04
h.after_refresh(.003, True)
assert h.motion is None
clock.now += .04
h.after_refresh(.050, True)
assert h.motion is None
clock.now += .04
h.after_refresh(.003, True)
assert h.motion is None
clock.now += .04
h.after_refresh(.003, True)
assert h.motion == ('intro', 0.0, 72, clock.now, 4.2)
clock.now += 2.1
h._step(None)
assert h.frame == 36
touch(Events.PRESSED, 100)
touch(Events.PRESSING, 107)
touch(Events.RELEASED, 107)
assert h.frame == 36 and h.motion is None and not h.pressed

touch(Events.PRESSED, 100)
touch(Events.PRESSING, 108)
assert h.position == 36 and h.press_x == 108
clock.now += .02
touch(Events.PRESSING, 115)
assert h.position == 37
clock.now += .04
touch(Events.RELEASED, 143)
assert h.motion[0] == 'flick' and h.motion[-1] == .28

h.suspend()
h.wake()
h.update(None, True)
assert h.frame == 63 and h.motion[0] == 'wake' and h.motion[-1] == 1.1
clock.now += .55
h._step(None)
assert h.frame == 71
clock.now += .6
h._step(None)
assert h.frame == 0 and h.timer is None

h.position, h.frame = 60, 60
h.return_due = clock.now + 6
h.update(None, True)
assert h.motion is None
clock.now += 6.01
h.update(None, True)
assert h.motion[0] == 'return' and h.motion[2] == 72 and h.motion[-1] == .75
clock.now += .8
h._step(None)
assert h.frame == 0 and h.timer is None

h.intro_mode, h.intro_pending = 'reveal', 'intro'
h.intro_deadline = clock.now + 1.5
h.home_loaded(False)
clock.now += 1.5
h.after_refresh(.050, True)
assert h.frame == 48 and h.motion == ('intro', 48, 72, clock.now, 2.)
clock.now += 1.
h._step(None)
assert h.frame == 69
clock.now += 1.01
h._step(None)
assert h.frame == 0 and h.timer is None

h.intro_pending = 'intro'
h.interaction(True)
assert h.intro_pending is None and h.motion is None
print('verified quiet boot, capped reveal, touch cancellation, drag, flick, wake and shortest-path return')
