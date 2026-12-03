"""Check retained view state and label changes without touching the printer."""
import logging.handlers
import sys
import time
from types import ModuleType, SimpleNamespace


class Constants:
    def __getattr__(self, key):
        return key


class Widget:
    def __init__(self, parent=None):
        self.parent, self.children, self.flags = parent, [], set()
        self._pointer = id(self)
        lv._objects[self._pointer] = self
        if parent is not None:
            parent.children.append(self)

    def __getattr__(self, name):
        if name.startswith('set_') or name in ('add_event_cb', 'remove_style_all', 'center', 'align', 'update_layout',
                                               'invalidate'):
            return lambda *args: None
        raise AttributeError(name)

    def get_child(self, index):
        return self.children[index]

    def get_child_count(self):
        return len(self.children)

    def add_flag(self, flag):
        self.flags.add(flag)

    def remove_flag(self, flag):
        self.flags.discard(flag)

    def clean(self):
        for child in list(self.children):
            child.delete()

    def delete(self):
        self.clean()
        if self.parent is not None:
            self.parent.children.remove(self)


class Label(Widget):
    def set_text(self, value):
        assert isinstance(value, str), type(value)
        self.value = value
        lv.text_writes += 1


def visible(widget):
    if 'HIDDEN' not in widget.flags:
        if isinstance(widget, Label):
            yield widget.value
        for child in widget.children:
            yield from visible(child)


lv = ModuleType('lvgl')
lv._objects, lv.text_writes, lv.obj, lv.label = {}, 0, Widget, Label
for typ in ('DISPLAY_ROTATION', 'INDEV_TYPE', 'EVENT_CODE', 'OBJ_FLAG', 'FLEX_FLOW', 'FLEX_ALIGN',
            'LABEL_LONG_MODE', 'TEXT_ALIGN', 'ALIGN'):
    setattr(lv, typ, Constants())
lv.INDEV_STATE = SimpleNamespace(PRESSED=SimpleNamespace(value=1))
lv.ffi = SimpleNamespace(callback=lambda _, fn: fn)
lv.SIZE_CONTENT = 1
lv.init = lv.evdev_grab_device = lv.evdev_set_calibration = lv.linux_fbdev_set_file = lambda *args: None
lv.color_hex = lv.screen_load = lv.refr_now = lambda value: value
lv.tiny_ttf_create_file = lambda *args: None
lv.linux_fbdev_create = lambda: SimpleNamespace(set_rotation=lambda _: None)
lv.evdev_create = lambda *args: SimpleNamespace(set_display=lambda _: None, add_event_cb=lambda *args: None,
                                               get_state=lambda: 0)
lv.timer_create = lambda *args: SimpleNamespace(pause=lambda: None)
lv.async_call = lambda fn, arg: fn(arg)
lv.layer_top = lambda: top
top = Widget()
sys.modules['lvgl'] = lv
logging.handlers.RotatingFileHandler = lambda *args, **kwargs: __import__('logging').NullHandler()

import main


class MockMoon:
    def __init__(self):
        self.state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
                      'mmu': {'gate_color': ['FF7700'] * 4, 'gate_material': ['PLA'] * 4, 'gate_status': [1] * 4}}
        self.light = False
        self.files = [{'path': 'slot.gcode'}]
        self.history, self.net, self.busy, self.last_online = [], {}, {}, {}
        self.notice = self.offline_since = None
        self.files_ver = self.meta_ver = 0
        self.metadata = None

    def meta(self, path):
        return self.metadata

    def send(self, *args, **kwargs):
        pass

    def set_touching(self, touching):
        pass

    def refresh_files_on_open(self):
        pass


main.Moon = MockMoon
main.App.reset_touch_axes = lambda self: None
main.App.backlight = lambda self, value: None
main.App.keep_stock_paused = lambda self: None

app = main.App()
home = app.scr
for tab in ('files', 'settings', 'controls', 'filament', 'home'):
    app.nav(tab)
    assert app.view == ('browse', tab)
assert app.scr is home
app.finger = True
app.nav('files')
assert app.scr is home and app.render_pending
app.finger = False
app.after_touch(None)
assert app.view == ('browse', 'files') and not app.render_pending
app.nav('home')
app.tick()
writes = lv.text_writes
app.tick()
assert writes == lv.text_writes
app.dim()
app._down()
assert not app.dimmed and app.guard()
app._up()
assert not app.dimmed and app.guard()
app.nav('filament')
app.moon.busy['dryer'] = 'Stopping dryer'
filament = app.scr
app.tick()
assert app.scr is filament and 'Stopping…' in visible(filament)
app.moon.busy.clear()
app.tick()
assert 'Dry 4 h' in visible(filament)
app.open_start('slot.gcode')
assert 'Reading file…' in visible(app.scr)
app.moon.metadata = {'tools': [{'t': 0, 'color': 0xff7700, 'type': 'PLA'}], 'layers': 40}
app.moon.meta_ver += 1
start = app.scr
app.tick()
assert '40 layers' in visible(start)
assert 'Start print' in visible(start)
state = app.moon.state
app.moon.state = dict(state, print_stats={'state': 'printing', 'filename': 'slot.gcode'}, virtual_sdcard={'progress': .4})
app.tick()
printing = app.scr
assert '40%' in visible(printing)
app.tune()
overlay = app.overlay
app.moon.state = dict(app.moon.state, gcode_move={'speed_factor': 1.25})
app.tick()
assert app.overlay is overlay and 'Speed 125%' in visible(printing)
app.close_overlay()
app.moon.state = dict(app.moon.state, print_stats={'state': 'paused', 'filename': 'slot.gcode', 'message': 'Needs PLA'})
app.tick()
assert app.scr is printing
assert 'Paused: Needs PLA' in visible(printing)
app.finger = True
app.moon.state = dict(state, print_stats={'state': 'complete'})
app.tick()
assert app.scr is printing
app.finger = False
app.tick()
assert app.view == ('done', 'done')
app.moon.state = dict(state, webhooks={'state': 'shutdown', 'state_message': 'Synthetic failure'})
app.tick()
assert app.view == ('error', 'error') and 'Synthetic failure' in visible(app.scr)
app.moon.state = {'online': False}
app.tick()
assert app.view == ('offline', 'offline') and 'Connecting to the printer…' in visible(app.scr)
offline = app.scr
app.moon.offline_since = time.monotonic() - 46
app.tick()
assert app.scr is offline and 'Restart screen' in visible(offline)


def broken_settings():
    raise RuntimeError('synthetic builder failure')


app.scr_settings = broken_settings
app.screens.pop(main.BROWSE_VIEWS['settings'])
app.moon.state = state
app._dismiss_done()
app.nav('settings')
assert 'This screen hit a problem' in visible(app.scr)
app.nav('home')
assert app.scr is home
print('Local retained-root and state checks passed')
