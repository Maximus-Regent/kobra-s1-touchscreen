"""Replay buffered evdev through host LVGL with controllable flip completions.

Run with KOBRA_HOST_LVGL pointing to the host binding. An optional positional
argument selects a different app directory for comparison.
"""
import logging
import logging.handlers
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

sys.path[:0] = [os.environ['KOBRA_HOST_LVGL'],
                sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[2] / 'app')]
with patch.object(logging.handlers, 'RotatingFileHandler', return_value=logging.NullHandler()):
    import main as ui
from queued_pointer import INPUT_EVENT, QueuedPointer


lv = ui.lv
lv.init()
display = lv.display_create(ui.W, ui.H)
display.set_rotation(lv.DISPLAY_ROTATION._180)
display.set_color_format(lv.COLOR_FORMAT.XRGB8888)
pixels = lv.ffi.new('uint8_t[]', ui.W * ui.H * 4)
display.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.FULL)
offered = []
scanout = SimpleNamespace(completed_flips=0, submitted_flips=0)
scanned = []
actions = []
drag_context = {}


@lv.ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
def flush(disp, _area, framebuffer):
    offered.append(bytes(lv.ffi.buffer(framebuffer, len(pixels))))
    scanout.submitted_flips += 1
    lv._lvgl.lv_display_flush_ready(disp)


display.set_flush_cb(flush)


def flip():
    scanned.append(offered.pop(0))
    scanout.completed_flips += 1


def pixel(frame, x, y):
    i = 4 * (y * ui.W + x)
    return int.from_bytes(frame[i:i + 3], 'little')


def render():
    lv._lvgl.lv_refr_now(display._pointer)


app = ui.App.__new__(ui.App)
app.disp = display
app.display_pipeline = SimpleNamespace(scanout=scanout)
app.press_flip = None
app.press_fbdev_until = 0.0
app.rail_target = app.contact = None
app.contact_released = False
app.observes_reports = True
app.dimmed = False
app._wake_pending = False
app.view = ('browse', 'home')
app.moon = SimpleNamespace(state={'online': True})
ui.GUARD[0] = app.guard
if hasattr(app, 'note_press_paint'):
    ui.widget_event(display, app.note_press_paint, lv.EVENT_CODE.REFR_READY)
ui.MOTION = ui.Motion(lv, display, ui.widget_event)

root = lv.screen_active()
ui.set_fill(root, ui.BG)
tile = ui.tap(ui.box(root, 10, 10, 200, 80, bg=ui.S),
              lambda: actions.append(('tap', pixel(scanned[-1], 40, 40))), ui.S2)
hold = ui.hold(ui.box(root, 240, 10, 200, 80, bg=ui.S), lambda: actions.append('confirm'), 200, 80)
render()
flip()
assert pixel(scanned[-1], 40, 40) == ui.S


def observe(report):
    if report is None:
        app.contact = None
        return
    x, y, down, us = report
    x, y = ui.W - 1 - x, ui.H - 1 - y
    if down and app.contact is None:
        app.contact = ui.Contact(x, y, us, **drag_context)
    else:
        app.move_contact(x, y, us)
        if not down:
            app.contact = None if not app.contact.dragged else app.contact


def report(events):
    return b''.join(INPUT_EVENT.pack(1, 0, *event) for event in (*events, (0, 0, 0)))


def point(x, y):
    return (3, 0x35, ui.W - x), (3, 0x36, ui.H - y)


def down(x, y):
    return report(((3, 0x39, 1), *point(x, y)))


def up():
    return report(((3, 0x39, -1),))


read_fd, write_fd = os.pipe()
app.pointer = QueuedPointer(lv, display, ui.W, ui.H, lambda: False, path=f'/proc/self/fd/{read_fd}', grab=False)
app.pointer.on_report = observe
app.touch = app.pointer.indev
read_touch = getattr(app, 'read_touch', app.touch.read)
if hasattr(app, 'press_frame_pending'):
    app.pointer.defer_read = app.press_frame_pending


def replay(*reports):
    os.write(write_fd, b''.join(reports))
    read_touch()


try:
    # An existing page is in flight. This models the third KMS page already
    # painted with the press, but waiting on the older page's completion.
    root.invalidate()
    render()
    replay(down(40, 40), up())
    assert not actions, 'buffered release invoked the tap before press paint'
    assert len(offered) == 2 and pixel(offered[-1], 40, 40) == ui.S2
    read_touch()
    assert not actions
    flip()
    read_touch()
    assert not actions, 'an older flip released the newer press fence'
    flip()
    read_touch()
    assert actions == [('tap', ui.S2)], actions
    print('PASS buffered tap paints and completes its own flip before the callback')

    # Hold has a visible indicator on its very first offered frame, even with
    # its release already in the same read. The early release never confirms.
    replay(down(270, 40), up())
    assert pixel(offered[-1], 257, 81) == ui.BAD, 'missing first-frame hold indicator'
    flip()
    read_touch()
    assert hold.get_child(0).has_flag(lv.OBJ_FLAG.HIDDEN)
    assert actions == [('tap', ui.S2)]
    print('PASS hold progress appears in the down frame and early release cancels')

    for cancel in (report(point(300, 40)) + report(point(270, 40)),
                   report(((0, 3, 0),))):
        app.contact = None
        replay(down(270, 40), cancel, up())
        flip()
        read_touch()
        assert ui.CONTACT_PRESS is None and hold.get_child(0).has_flag(lv.OBJ_FLAG.HIDDEN)
        assert actions == [('tap', ui.S2)]
        # SYN_DROPPED ends a read independently of the subsequent up.
        read_touch()
    print('PASS buffered drag and kernel reset disarm the hold')

    app.contact = None
    replay(down(208, 40), report(point(211, 40)), up())
    flip()
    read_touch()
    assert ui.CONTACT_PRESS is None and tile._pointer not in ui.PRESSED_FILLS
    assert actions == [('tap', ui.S2)]
    print('PASS pressing off the hit target does not click below drag slop')

    root.invalidate()
    replay(down(40, 40), up())
    assert len(offered) == 1
    # Simulate the KMS page being lost to a fallback, with fbdev now writable.
    offered.clear()
    app.display_pipeline.scanout = None
    root.invalidate()
    read_touch()
    assert actions == [('tap', ui.S2)]
    assert len(offered) == 1 and pixel(offered[-1], 40, 40) == ui.S2
    assert app.press_fbdev_until > time.monotonic()
    flip()
    time.sleep(ui.PANEL_PERIOD_S)
    read_touch()
    assert actions == [('tap', ui.S2), ('tap', ui.S2)]
    print('PASS KMS fallback re-paints feedback and holds it for an fbdev sweep')

    scanout = SimpleNamespace(completed_flips=0, submitted_flips=0)
    app.display_pipeline.scanout = scanout
    tile.file_path = 'tile.gcode'
    drag_context['files_view'] = object()
    root.invalidate()
    render()
    flip()
    replay(down(40, 40))
    assert len(offered) == 1 and pixel(offered[-1], 40, 40) == ui.S2
    assert not app.press_frame_pending(), 'Tiles still defer input until KMS completes'
    flip()
    assert pixel(scanned[-1], 40, 40) == ui.S2, 'Stationary tile press missed its first flip'
    replay(up())
    assert actions[-1] == ('tap', ui.S2)
    count = len(actions)
    replay(down(40, 40), report(point(75, 40)), up())
    assert len(offered) == 1
    read_touch()
    assert app.contact.dragged and not app.pointer.reports.queue and len(actions) == count
    flip()
    print('PASS Files tile press shows on the first flip and buffered drag reads before it completes')

    app.contact = None
    drag_context.clear()
    scroll = SimpleNamespace(content=root, minimum=-10, drag_origin=lambda: 0)
    drag_context['scroll'] = scroll
    replay(down(40, 40), up())
    assert len(offered) == 1 and pixel(offered[-1], 40, 40) == ui.S2
    assert not app.press_frame_pending(), 'Scrollable controls still defer input'
    flip()
    read_touch()
    assert len(actions) == count + 1
    scroll.minimum = 0
    replay(down(40, 40), up())
    assert app.press_frame_pending(), 'Non-scrollable controls lost their press fence'
    flip()
    read_touch()
    assert len(actions) == count + 2
    print('PASS scrollable controls skip the fence and non-scrollable controls keep it')
finally:
    app.pointer.close()
    os.close(read_fd)
    os.close(write_fd)
