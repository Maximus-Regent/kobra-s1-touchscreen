"""Test report-driven cancellation against the native host LVGL event dispatcher."""

import ast
import errno
import inspect
from io import StringIO
import logging
import logging.handlers
import os
from pathlib import Path
import sys
from textwrap import dedent
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
with patch.object(logging.handlers, "RotatingFileHandler", return_value=logging.NullHandler()):
    import main as ui

import lvgl as lv
import queued_pointer
import ui_motion

lv.init()
display = lv.display_create(ui.W, ui.H)
ui.MOTION = ui_motion.Motion(lv, display, ui.widget_event)
clock = SimpleNamespace(now=10.0)
app = ui.App.__new__(ui.App)
app.moon = SimpleNamespace(state={"online": True})
app.view = ("browse", "home")
app.dimmed = False
app.ui_priority = SimpleNamespace(extend=lambda: None)
app.contact_timer = SimpleNamespace(ready=lambda: None)
ui.GUARD[0] = app.guard

actions, hints, taps = [], [], []
root = lv.screen_active()
kwargs = {"hint": lambda: hints.append("hint")} if "hint" in inspect.signature(ui.hold).parameters else {}
button = ui.hold(ui.box(root, 0, 0, 200, 100), lambda: actions.append("stop"),
                 200, 100, secs=.05, **kwargs)
tap = ui.box(root, 220, 0, 200, 100)
ui.tap(tap, lambda: taps.append("tap"), pressed=ui.S2)


def start(obj):
    app.observes_reports = True
    app.contact_released = False
    app.contact = ui.Contact(45, 42, 10_000, None)
    obj.send_event(lv.EVENT_CODE.PRESSED, None)
    assert obj._pointer in ui.PRESSED_FILLS
    ui.MOTION.painted(None)


def move(x, y):
    app.observe_report((ui.W - 1 - x, ui.H - 1 - y, True, 30_000))


def finish_motion():
    clock.now += .25
    ui.MOTION.step(None)


with patch.object(ui_motion, "time", SimpleNamespace(monotonic=lambda: clock.now)):
    # A small movement does not cancel the hold. Only the first excursion past slop disarms it.
    start(button)
    move(48, 44)
    assert button._pointer in ui.PRESSED_FILLS and not app.contact.dragged
    move(62, 42)
    assert app.contact.dragged and button._pointer not in ui.PRESSED_FILLS
    assert list(ui.MOTION.tracks) == [button._pointer]
    move(45, 42)
    finish_motion()
    button.send_event(lv.EVENT_CODE.RELEASED, None)
    assert not actions and not hints

    # The sampled fallback shares the same cancellation path.
    start(tap)
    app.observes_reports = False
    app.point = lambda: (62, 42)
    app.sample_contact()
    assert app.contact.dragged and tap._pointer not in ui.PRESSED_FILLS
    tap.send_event(lv.EVENT_CODE.CLICKED, None)
    assert not taps
    finish_motion()

    start(button)
    button.send_event(lv.EVENT_CODE.PRESS_LOST, None)
    finish_motion()
    assert not actions and ui.CONTACT_PRESS is None

    start(button)
    button.send_event(lv.EVENT_CODE.INDEV_RESET, None)
    finish_motion()
    assert not actions and ui.CONTACT_PRESS is None

    start(button)
    button.send_event(lv.EVENT_CODE.RELEASED, None)
    finish_motion()
    assert not actions and hints == (["hint"] if kwargs else [])

    start(button)
    finish_motion()
    button.send_event(lv.EVENT_CODE.RELEASED, None)
    finish_motion()
    assert actions == ["stop"]

    start(tap)
    tap.send_event(lv.EVENT_CODE.RELEASED, None)
    tap.send_event(lv.EVENT_CODE.CLICKED, None)
    finish_motion()
    assert taps == ["tap"]

    start(tap)
    ui.delete_widgets(tap)
    assert ui.CONTACT_PRESS is None
    move(62, 42)
print("PASS report and fallback cancellation, release guard, native loss/reset, hold/hint and deletion")

# Bind the shipping Stop, Delete and Reboot actions to harmless recording callbacks.
# Delete is a local renderer inside scr_start. Use that exact function with a fake
# file path without instantiating the unrelated Start widgets and workers.
requested = []
app.act = lambda kind, **_: requested.append(kind)
app.delete_file = lambda name: requested.append(name)
app.to_stock = lambda: requested.append("stock")
app.reboot = lambda: requested.append("reboot")
start_method = ast.parse(dedent(inspect.getsource(ui.App.scr_start))).body[0]
delete_draw = next(stmt for stmt in start_method.body
                   if isinstance(stmt, ast.FunctionDef) and stmt.name == "draw_delete")
namespace = dict(vars(ui), self=app)
exec(compile(ast.Module(body=[delete_draw], type_ignores=[]), ui.__file__, "exec"), namespace)
controls = {}
original_button = ui.button


def collect_control(parent, x, y, w, h, label, *args, **kwargs):
    obj = original_button(parent, x, y, w, h, label, *args, **kwargs)
    if kwargs.get("on_hold") is not None:
        controls[label] = obj
    return obj


namespace["button"] = collect_control
with (patch.object(ui, "font", lambda *_: lv.font_get_default()),
      patch.object(ui, "icon", lambda *_: None),
      patch.object(ui, "button", collect_control)):
    app.print_stop(root, False)
    namespace["draw_delete"](root, "fixture.gcode", False)
    app.settings_actions(root, 250, False)

with patch.object(ui_motion, "time", SimpleNamespace(monotonic=lambda: clock.now)):
    for label, expected in (("Stop", "cancel"), ("Delete", "fixture.gcode"), ("Reboot", "reboot")):
        widget = controls[label]
        start(widget)
        move(62, 42)
        move(45, 42)
        clock.now += ui.HOLD_SECONDS + .25
        ui.MOTION.step(None)
        widget.send_event(lv.EVENT_CODE.RELEASED, None)
        assert not requested, (label, requested)
        start(widget)
        clock.now += ui.HOLD_SECONDS + .25
        ui.MOTION.step(None)
        widget.send_event(lv.EVENT_CODE.RELEASED, None)
        finish_motion()
        assert requested == [expected], (label, requested)
        requested.clear()
print("PASS drag cannot fire Stop, Delete or Reboot after the full hold duration")


def check_grab_record():
    records = StringIO()
    handler = logging.StreamHandler(records)
    expected = f"touch grabbed pid={os.getpid()}"
    grab_attempts = successful_grabs = 0
    busy = OSError(errno.EBUSY, "test grab refused")

    def ioctl(fd, command, argument):
        nonlocal grab_attempts, successful_grabs
        assert os.readlink(f"/proc/self/fd/{fd}") == os.devnull
        if command == queued_pointer.EVIOCSCLOCKID:
            return
        assert command == queued_pointer.EVIOCGRAB and argument == 1
        assert records.getvalue().splitlines() == [expected] * successful_grabs
        grab_attempts += 1
        if grab_attempts == 2:
            raise busy
        successful_grabs += 1

    def open_pointer():
        return queued_pointer.QueuedPointer(lv, display, ui.W, ui.H, lambda: False, path=os.devnull)

    queued_pointer.log.addHandler(handler)
    try:
        with patch.object(queued_pointer.fcntl, "ioctl", side_effect=ioctl):
            pointer = open_pointer()
            pointer.indev.delete()
            pointer.close()
            try:
                open_pointer()
            except OSError as error:
                assert error is busy
            else:
                raise AssertionError("A refused EVIOCGRAB should fail pointer setup")
            assert records.getvalue().splitlines() == [expected]
            pointer = open_pointer()
            pointer.indev.delete()
            pointer.close()
    finally:
        queued_pointer.log.removeHandler(handler)

    assert grab_attempts == 3
    assert records.getvalue().splitlines() == [expected, expected]


check_grab_record()
print("PASS successful initial grab and reopen each log the current PID; refused grab produces no record")
