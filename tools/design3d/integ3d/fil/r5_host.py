"""Render a staged r5 Filament view with the mock's synthetic states, at 1:1."""
from pathlib import Path
import sys
from types import SimpleNamespace

from PIL import Image

sys.path.insert(0, str(Path.cwd()))  # Load staged main.py ahead of the measured copy next to this script.
from host_view import FakeMoon, lv, ui


track = Path(__file__).resolve().parent
mock = track.parents[1] / 'filament_mock'
sys.path.insert(0, str(mock))
from scenarios import EMPTY, LOADING, OWNER, PRINTING


def render(out):
    out.mkdir(parents=True, exist_ok=True)
    assert Path(ui.__file__).resolve() == Path.cwd() / 'main.py'
    ui.Moon = FakeMoon
    ignored = lambda *args, **kwargs: None
    ui.App.reset_touch_axes = ui.App.keep_stock_paused = ui.App.backlight = ignored
    ui.App.create_display_pipeline = ignored
    lv.display.set_rotation = lv.linux_fbdev_set_file = ignored
    C, ffi = lv._lvgl, lv.ffi
    pixels = ffi.new('uint8_t[]', 800 * 480 * 4)

    @ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
    def flush(disp, _area, _pixels):
        C.lv_display_flush_ready(disp)

    def create_display():
        disp = lv.display_create(800, 480)
        disp.set_color_format(lv.COLOR_FORMAT.XRGB8888)
        disp.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.DIRECT)
        disp.set_flush_cb(flush)
        return disp

    def create_pointer(app):
        indev = lv.indev_create()
        indev.set_type(lv.INDEV_TYPE.POINTER)
        indev.set_display(app.disp)
        indev.get_read_timer().pause()
        return SimpleNamespace(indev=indev, reports=SimpleNamespace(queue=[]))

    lv.linux_fbdev_create = create_display
    ui.App.create_pointer = create_pointer
    app = ui.App()
    app.update_timer.pause()
    app.moon.light = True
    original = dict(app.moon.state, extruder={'temperature': 23}, heater_bed={'temperature': 41})
    cases = (
        ('01-owner', OWNER, 0, 0, None),
        ('05-loading-slot-2', LOADING, 0, 1, 'Loading slot 2'),
        ('07-empty-slot-selected', OWNER, 3, 3, None),
        ('04-all-empty', EMPTY, 0, 0, None),
        ('06-printing', PRINTING, 0, 1, None),
    )
    view = None
    for name, state, requested, selected, busy in cases:
        app.moon.state = {**original, **state['status']}
        app.moon.busy = {'filament': busy} if busy else {}
        app.mode()  # Let the app recognize a new print before explicitly browsing it.
        app.sel_slot, app.browse = requested, True
        app.nav('filament')
        for _ in range(8):
            lv.tick_inc(8)
            lv.timer_handler()
        ui.settle_presses()
        lv.refr_now(app.disp)
        assert app.view == ('browse', 'filament') and app.failed_view is None, (name, app.view, app.failed_view)
        assert app.sel_slot == selected, (name, app.sel_slot)
        if view is None:
            view = app.current
        assert app.current is view and not view.snapshot_busy(), name
        image = Image.frombytes('RGB', (800, 480), bytes(ffi.buffer(pixels)), 'raw', 'BGRX')
        image.save(out / (name + '.png'))
        labels = (name, '06-printing') if name != '06-printing' else (name,)
        comparison = Image.new('RGB', (800 * (len(labels) + 1), 480))
        comparison.paste(image, (800, 0))
        for ref, x in zip(labels, (0, 1600)):
            with Image.open(mock / 'host' / (ref + '.png')) as reference:
                comparison.paste(reference.convert('RGB'), (x, 0))
        comparison.save(out / (name + '-with-mock.png'))
        print(name, 'selected', selected + 1, 'retained view settled')


if __name__ == '__main__':
    render(Path(sys.argv[1]))
