# ktouch.py X Y [hold_s] [X2 Y2 slide_at_s]  -- touch at LOGICAL coords on /dev/input/event0
# Writes whole frames (positions, then BTN_TOUCH, then SYN) in ONE write(), like the real fts_ts
# driver; LVGL's evdev reader acts on events as it reads them, so split frames land on stale coords.
import struct, sys, time
a = sys.argv[1:]
x, y = int(a[0]), int(a[1]); hold = float(a[2]) if len(a) > 2 else 0.1
x2, y2, at = (int(a[3]), int(a[4]), float(a[5])) if len(a) > 5 else (None, None, None)
f = open('/dev/input/event0', 'wb', buffering=0)
def e(t, c, v):
    now = time.time(); return struct.pack('llHHi', int(now), int((now % 1) * 1e6), t, c, v)
def frame(px, py, down=None, track=None):
    b = e(3, 0x2f, 0)
    if track is not None:
        b += e(3, 0x39, track)
    if px is not None:
        b += e(3, 0x35, 799 - px) + e(3, 0x36, 479 - py)
    if down is not None:
        b += e(1, 0x14a, 1 if down else 0)
    f.write(b + e(0, 0, 0))
frame(x, y, down=True, track=int(time.time()) % 60000)
t0 = time.time(); moved = False
while time.time() - t0 < hold:
    time.sleep(0.03)
    if x2 is not None and not moved and time.time() - t0 >= at:
        for i in range(1, 11):
            frame(x + (x2 - x) * i // 10, y + (y2 - y) * i // 10); time.sleep(0.01)
        moved = True
frame(None, None, down=False, track=-1)
