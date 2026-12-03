"""Exercise the motion patch using the Rinkhals binding and host LVGL, without printer access."""
import logging
import logging.handlers
import sys
import time

import lvgl as lv
import ui_motion

handler = logging.handlers.RotatingFileHandler
logging.handlers.RotatingFileHandler = lambda *args, **kwargs: logging.StreamHandler()
try:
    import main as ui
finally:
    logging.handlers.RotatingFileHandler = handler


class Clock:
    now = 100.0

    def monotonic(self):
        return self.now

    def __getattr__(self, key):
        return getattr(time, key)


class FakeMoon:
    def __init__(self):
        self.state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'}}
        self.files = [{'path': f'Motion sample {i}.gcode', 'modified': i} for i in range(8)]
        self.history = []
        self.light = False
        self.files_ver = self.meta_ver = 0
        self.notice = self.offline_since = None
        self.net = {}
        self.busy = {}
        self.commands = []

    def send(self, kind, **fields):
        self.commands.append((kind, fields))

    def meta(self, path):
        return {'time': 4200}


clock = Clock()
ui.time = ui_motion.time = clock
ui.Moon = FakeMoon
ui.font = lambda *_: lv.font_get_default()


def ignore(*args):
    pass


ui.App.backlight = ui.App.keep_stock_paused = ui.App.reset_touch_axes = ignore
lv.display.set_rotation = lv.linux_fbdev_set_file = ignore
lv.evdev_grab_device = lv.evdev_set_calibration = ignore
pixels = lv.ffi.new('uint8_t[]', 800 * 480 * 4)


@lv.ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
def flush(disp, _area, _pixels):
    lv._lvgl.lv_display_flush_ready(disp)


def create_display():
    disp = lv.display_create(800, 480)
    disp.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    disp.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.DIRECT)
    disp.set_flush_cb(flush)
    disp.get_refr_timer().set_period(ui_motion.FRAME_MS)
    return disp


pointer = [0, 0, False]


@lv.ffi.callback('void(lv_indev_t *, lv_indev_data_t *)')
def read_pointer(_indev, data):
    data.point.x, data.point.y, data.state = pointer


def create_touch(kind, _path):
    indev = lv.indev_create()
    indev.set_type(kind)
    indev.set_read_cb(read_pointer)
    indev.get_read_timer().set_period(ui_motion.TOUCH_MS)
    return indev


lv.linux_fbdev_create = create_display
lv.evdev_create = create_touch
callback_errors = []
sys.unraisablehook = lambda error: callback_errors.append(error.exc_value)


def advance(ms):
    while ms:
        step = min(ms, 8)
        clock.now += step / 1000
        lv.tick_inc(step)
        lv.timer_handler()
        ms -= step


def touch(x, y, pressed):
    pointer[:] = [x, y, int(pressed)]
    advance(16)


def tap(x, y):
    touch(x, y, True)
    touch(x, y, False)


def pixel(x, y):
    start = (y * 800 + x) * 4
    return int.from_bytes(bytes(lv.ffi.buffer(pixels + start, 3)), 'little')


app = ui.App()
advance(40)
assert app.view == ('browse', 'home'), app.view
rail_rest = pixel(90, 199)
touch(45, 201, True)
assert app.view == ('browse', 'home') and ui.PRESSED_FILLS
assert rail_rest != ui.S2 and pixel(90, 199) == ui.S2
touch(45, 201, False)
assert app.view == ('browse', 'files') and app.files_page == 0

acknowledgements = []
refresh_now = lv.refr_now


def check_acknowledgement(display):
    refresh_now(display)
    x = 730 if app.files_page == 0 else 658
    acknowledgements.append((app.files_page, pixel(x, 68)))


lv.refr_now = check_acknowledgement
touch(737, 188, True)
for x in (712, 660, 580, 420, 244):
    touch(x, 188, True)
    assert app.view == ('browse', 'files') and app.files_page == 0
touch(244, 188, False)
assert app.view == ('browse', 'files') and app.files_page == 1
assert acknowledgements == [(0, ui.S2)], acknowledgements
assert pixel(730, 68) == ui.DIM
touch(244, 188, True)
touch(480, 188, True)
touch(737, 188, False)
assert app.files_page == 0 and acknowledgements == [(0, ui.S2), (1, ui.S2)], acknowledgements
assert pixel(658, 68) == ui.DIM
touch(244, 188, True)
touch(480, 188, True)
touch(737, 188, False)
assert app.files_page == 0 and len(acknowledgements) == 2
catalog = app.moon.files
app.moon.files = catalog[:6]
app.files_turn(1, swipe=True)
assert app.files_page == 0 and len(acknowledgements) == 2
app.moon.files = catalog
lv.refr_now = refresh_now
app.files_turn(1)
touch(210, 192, True)
touch(238, 192, True)
touch(210, 192, True)
touch(210, 192, False)
assert app.view == ('browse', 'files') and app.files_page == 1
tap(210, 192)
assert app.view == ('browse', 'start')

app.nav('home')
app.dim()
touch(45, 201, True)
assert not app.dimmed and not ui.PRESSED_FILLS
assert pixel(90, 199) == rail_rest
touch(45, 201, False)
assert app.view == ('browse', 'home')
advance(150)
touch(45, 201, True)
assert pixel(90, 199) == ui.S2, '150 ms post-wake tap did not paint the pressed fill'
touch(45, 201, False)
assert app.view == ('browse', 'files')

app.moon.state['print_stats'] = {'state': 'printing', 'filename': 'Motion sample 0.gcode'}
app.moon.state['virtual_sdcard'] = {'progress': .38}
advance(440)
assert app.view == ('print', 'print')
backdrop = pixel(648, 403)
tap(513, 425)
assert app.overlay
advance(24)
dimmed = pixel(648, 403)
assert all(abs(a - b * (255 - ui.SCRIM_OPA) / 255) <= 1
           for a, b in zip(ui.rgb(dimmed), ui.rgb(backdrop))), (hex(dimmed), hex(backdrop))
assert not ui.PRESS_RELEASES
app.moon.state['virtual_sdcard'] = {'progress': .51}
before = app.scr
app.render()
app.tick()
advance(440)
assert app.scr is before and app.render_queued and app.overlay
assert app.cache['pct'] == '38%'
advance(64)
tap(405, 307)
assert app.overlay is None and app.scr is not before and app.cache['pct'] == '51%'
tap(513, 425)
assert app.overlay
tap(775, 88)
assert app.overlay is None

def cancels():
    return [kind for kind, _ in app.moon.commands if kind == 'cancel']


touch(699, 431, True)
advance(440)
assert pixel(648, 403) == pixel(751, 403) == ui.S2
assert pixel(648, 453) == ui.BAD and pixel(751, 453) == ui.S2
assert pixel(641, 453) == pixel(648, 451) == pixel(648, 456) == ui.S2
stale_completion = next(track[4] for track in ui.MOTION.tracks.values())
touch(699, 431, False)
stale_completion()
assert not cancels()
assert pixel(648, 453) != ui.BAD
advance(140)
assert pixel(648, 403) == ui.S
touch(699, 431, True)
advance(360)
touch(699, 310, True)
advance(720)
touch(699, 310, False)
assert not cancels()

app.dim()
touch(699, 431, True)
advance(1100)
touch(699, 431, False)
assert not cancels()
advance(440)
before = app.scr
touch(699, 431, True)
advance(1100)
assert cancels() == ['cancel'] and app.scr is before and app.render_queued
touch(699, 431, False)
assert app.scr is not before and not app.render_queued

app.moon.notice = ('Synthetic modal notice', True, clock.monotonic())
advance(440)
assert app.toast_modal and app.toast_obj
assert app.toast_obj._base_fill == (ui.BG, ui.SCRIM_OPA)
app.moon.state['virtual_sdcard'] = {'progress': .64}
app.tick()
assert app.cache['pct'] == '51%'
tap(411, 299)
assert not app.toast_modal and app.toast_obj is None


def marker():
    return next(x for x in range(20, 780) if pixel(x, 328) == 0xffffff)


old_marker = marker()
app.moon.state['virtual_sdcard'] = {'progress': .512}
app.tick()
advance(24)
assert marker() == old_marker
app.moon.state['virtual_sdcard'] = {'progress': .64}
app.tick()
advance(24)
assert old_marker < marker() == 20 + int(760 * .64) - 2
app.moon.state['virtual_sdcard'] = {'progress': .002}
app.tick()
advance(24)
app.moon.state['virtual_sdcard'] = {'progress': 0}
app.tick()
advance(24)
assert pixel(30, 340) == ui.S2

app.moon.notice = ('Synthetic info notice', False, clock.monotonic())
app.toast_tick(clock.monotonic())
advance(440)
assert app.toast_obj and not app.toast_modal
assert (app.toast_obj.get_x(), app.toast_obj.get_y(), app.toast_obj.get_width(), app.toast_obj.get_height()) == (152, 8, 504, 48)
tap(513, 425)
assert app.overlay
tap(412, 27)
assert app.overlay is None and app.toast_obj  # the scrim owns the contact over the banner
touch(412, 27, True)
assert pixel(410, 16) == ui.mix(ui.S3, ui.TX, .12)
touch(412, 27, False)
advance(24)
assert app.toast_obj is None and lv.layer_top().get_child_count() == 0

control = ui.box(app.scr, 30, 80, 80, 60, bg=ui.S)
ui.tap(control, ignore, ui.S2)
advance(24)
touch(60, 106, True)
assert pixel(60, 106) == ui.S2
touch(60, 106, False)
ui.set_fill(control, ui.PRI)
advance(72)
assert all(channel > 160 for channel in ui.rgb(pixel(60, 106)))
advance(80)
assert pixel(60, 106) == ui.PRI
assert not callback_errors, callback_errors

print('Native LVGL checks passed for press pixels, Files acknowledgement, 150 ms wake follow-up, '
      'modal freeze, hold underline and cancellation, deferred rebuild, and progress endpoints')
