#!/usr/bin/env python3
"""Exercise surface input and Stop against host LVGL and an in-process Moonraker.

Run with KOBRA_HOST_LVGL pointing at the host build's stock Python binding.
The snapshot companion is built from the sibling build/ and lvgl/ directories.
Set KOBRA_HOST_SNAPSHOT to a compatible host companion for other layouts.
"""
import os
from pathlib import Path
from runpy import run_path
import shutil
import subprocess
import tempfile
import time
from types import SimpleNamespace


def stage_snapshot(work, repo):
    supplied = os.environ.get('KOBRA_HOST_SNAPSHOT')
    host = Path(os.environ['KOBRA_HOST_LVGL']).resolve().parent
    compiler = shutil.which('clang-18')
    library = work / 'fx_snapshot.so'
    if supplied:
        library.unlink()
        library.symlink_to(Path(supplied).resolve(strict=True))
    elif compiler and (host / 'build/lv_conf.h').is_file() and (host / 'lvgl/src').is_dir():
        library.unlink()
        subprocess.run([compiler, '-shared', '-fPIC', '-O3', '-DLV_CONF_INCLUDE_SIMPLE',
                        '-I', str(host / 'build'), '-I', str(host / 'lvgl'),
                        str(repo / 'native/fx_snapshot/snapshot.c'), '-o', str(library)], check=True)


def run(work):
    support = run_path(str(Path(__file__).with_name('check-growth-deadline.py')))
    repo = Path(__file__).resolve().parents[2]
    support['stage_app'](work, repo / 'app')
    stage_snapshot(work, repo)
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_ADAPTIVE_RAM='0',
                      KOBRA_MOONRAKER='http://127.0.0.1:1', KOBRA_DIM_AFTER='900')
    ui, moon, lv = support['host_lvgl'](work)
    ready = support['READY']
    printing = {**ready, 'print_stats': {'state': 'printing', 'filename': 'fixture.gcode'}}
    contact = 0, 0, False
    commands = []

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.state = self.last_online = printing

        def quiet(self, *_):
            pass

        def send(self, kind, **kwargs):
            commands.append((kind, time.monotonic()))

        _initial_status = _subscribe = _refresh_loop = _job_loop = _meta_loop = quiet

    @lv.ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read(_, data):
        data.point.x, data.point.y, data.state = contact

    def pointer(app):
        device = lv.indev_create()
        device.set_type(lv.INDEV_TYPE.POINTER)
        device.set_display(app.disp)
        device.set_read_cb(read)
        return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

    ui.Moon = FixtureMoon
    ui.App.create_pointer = pointer
    ui.App.create_display_pipeline = lambda *_: None
    app = ui.App()
    last = time.monotonic()

    def pump(seconds):
        nonlocal last
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            now = time.monotonic()
            ticks = int((now - last) * 1000)
            lv.tick_inc(ticks)
            last += ticks / 1000
            lv.timer_handler()
            time.sleep(.001)

    def touch(x, y, down):
        nonlocal contact
        contact = x, y, down
        app.touch.read()

    def style(obj, name, default):
        prop = getattr(lv._lvgl, 'LV_STYLE_' + name, None)
        if prop is None:
            prop = getattr(lv.STYLE_PROP if hasattr(lv, 'STYLE_PROP') else lv.STYLE, name).value
        value = lv.ffi.new('lv_style_value_t *')
        return value.num if lv._lvgl.lv_obj_get_local_style_prop(obj._pointer, prop, value, 0) else default

    def drag_out(pressed, visual, kind, start, end):
        enabled = app.surfaces.allowed(kind)
        if enabled:
            assert style(visual, 'TRANSLATE_Y', 0) != 0, f'{kind} settled before the test press'
        touch(*start, True)
        assert pressed._pointer in ui.PRESSED_FILLS, f'the press missed the {kind} hit target'
        pump(.02)
        touch(*end, True)
        pump(.02)
        touch(*end, False)
        pump(.25)
        assert style(visual, 'TRANSLATE_Y', 0) == 0, f'{kind} translation stayed stuck after press loss'
        assert style(visual, 'OPA', 255) == 255, f'{kind} opacity stayed stuck after press loss'
        assert visual._pointer not in ui.MOTION.tracks

    def notice(message, error):
        now = time.monotonic()
        app.moon.notice = message, error, now
        app.toast_tick(now, None)
        lv.refr_now(app.disp)
        assert app.toast_obj is not None
        return app.toast_obj

    pump(.25)
    assert app.view == ui.VIEWS['print'], app.view
    app.tune()
    lv.refr_now(app.disp)
    overlay = app.overlay
    drag_out(overlay, overlay.get_child(0), 'sheet', (40, 40), (400, 240))
    assert app.overlay is overlay
    app.close_overlay()

    scrim = notice('Fixture error. Check the print.', True)
    drag_out(scrim, scrim.get_child(0), 'dialog', (40, 40), (400, 240))
    assert app.toast_obj is scrim
    app.dismiss_toast()

    banner = notice('Fixture info', False)
    if app.surfaces.allowed('banner'):
        deadline = time.monotonic() + .15
        while style(banner, 'TRANSLATE_Y', 0) == banner.banner_edge and time.monotonic() < deadline:
            pump(.002)
    # Press the visible part of the entering banner and drag beyond its bounds.
    target = banner.get_child(0)
    app.scr.update_layout()
    area = lv.area()
    target.get_coords(area)
    drag_out(target, banner, 'banner', (300, max(1, area._pointer[0].y2 - 4)), (300, 110))
    assert app.toast_obj is banner
    app.dismiss_toast()
    pump(.14)

    app.tune()
    sheet_enabled = app.surfaces.allowed('sheet')
    assert app.reject_transition_press(0) == sheet_enabled
    deadline = time.monotonic() + .2
    while app.surfaces.unpainted and time.monotonic() < deadline:
        pump(.002)
    assert not app.reject_transition_press(0), 'visible controls still block input'
    if sheet_enabled:
        assert app.overlay.get_child(0)._pointer in ui.MOTION.tracks
    touch(280, 224, True)
    pump(.045)
    touch(280, 224, False)
    pump(.015)
    assert [kind for kind, _ in commands] == ['gcode'], (
        'Tune did not accept a tap while opening', commands, app.view, app.overlay is not None,
        app.touch.get_state(), (work / 'app.log').read_text())
    assert app.overlay is None
    assert app.surfaces.exiting is None, 'Tune did not cut away immediately'
    touch(280, 224, True)
    touch(280, 224, False)
    assert [kind for kind, _ in commands] == ['gcode'], 'an exiting control received a second tap'

    touch(700, 425, True)
    pump(.12)
    touch(700, 425, False)
    assert not any(kind == 'cancel' for kind, _ in commands), 'short press triggered Stop'

    app.moon.state = {**printing, 'print_stats': dict(printing['print_stats'], state='paused')}
    swap_enabled = app.surfaces.allowed('swap')
    if swap_enabled:
        app.surfaces.take = app.surfaces.snapshot_function()
    app.render()
    if swap_enabled and app.surfaces.take:
        assert app.surfaces.copies, 'paused layout did not produce a real snapshot cross-fade'
    elif swap_enabled:
        print('SKIP cross-fade assertion: host LVGL has no snapshot companion')
    else:
        assert not app.surfaces.copies
    deadline = time.monotonic() + .2
    while app.surfaces.unpainted and time.monotonic() < deadline:
        pump(.002)
    if app.surfaces.take:
        assert app.surfaces.copies, 'cross-fade finished before Stop press'
    started = time.monotonic()
    touch(700, 425, True)
    pump(1.12)
    touch(700, 425, False)
    kind, stamp = commands[-1]
    assert kind == 'cancel' and .995 <= stamp - started < 1.12, (kind, stamp - started)
    assert 'Traceback' not in (work / 'app.log').read_text()
    print(f'Surface input and Stop hold passed ({(stamp - started) * 1000:.1f} ms)')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='kobra-surface-motion-') as tmp:
        run(Path(tmp))
