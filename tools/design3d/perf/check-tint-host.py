"""Compare live and baked printer pixels using the shared host LVGL build."""
import importlib.util
import json
import logging.handlers
import os
import sys
import time
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageChops


track = Path(__file__).resolve().parent.parent
host = Path('/home/z/design-host')
out = Path(os.environ.get('KOBRA_HOST_OUT', track / 'perf' / 'printer-host'))
app_file = Path(os.environ.get('KOBRA_HOST_APP', track / 'proto' / 'main.py'))
app_assets = Path(os.environ.get('KOBRA_HOST_APP_ASSETS', track / 'proto' / 'assets'))
apprun = out / 'app'
apprun.mkdir(parents=True, exist_ok=True)
for link, source in (('assets', app_assets.resolve()), ('fonts', track.parent / 'design' / 'assets' / 'src-fonts')):
    if not (apprun / link).exists():
        (apprun / link).symlink_to(source, target_is_directory=True)
assets = Path(os.environ['KOBRA_HOST_ASSETS'])
index_labels = {row['index']: row.get('source_index', row['index'])
                for row in json.loads((assets / 'manifest.json').read_text())['frames']}
source = os.environ.get('KOBRA_HOST_HERO_SOURCE', str(track))
os.environ.update(KOBRA_HERO_DIR=str(assets), KOBRA_HERO_TINT_WORKER='0', KOBRA_CACHE=str(out / 'cache'),
                  KOBRA_DIM_AFTER='900', TZ='EST5EDT,M3.2.0,M11.1.0')
sys.path[:0] = [str(host / 'pylv'), source, str(track / 'proto')]
import lvgl as lv
import hero3d
from hero_tint import generate


color_hex = os.environ.get('KOBRA_HOST_FILAMENT', 'F2F2EE')
color = int(color_hex, 16)
native = os.environ.get('KOBRA_HOST_TINT_BIN')
if not native:
    generate(assets, out / 'cache' / 'hero', color_hex)
ffi, C = lv.ffi, lv._lvgl
framebuffer = ffi.new('uint8_t[]', 800 * 480 * 4)


@ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
def flush(display, area, pixels):
    C.lv_display_flush_ready(display)


def display_create():
    display = lv.display_create(800, 480)
    C.lv_display_set_color_format(display._pointer, 0x11)
    display.set_buffers(framebuffer, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)
    display.set_flush_cb(flush)
    return display


def pointer_create(*args):
    pointer = lv.indev_create()
    pointer.set_type(lv.INDEV_TYPE.POINTER)
    return pointer


class FakeMoon:
    def __init__(self):
        self.state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
                      'mmu': {'num_gates': 4, 'gate_status': [1, 1, 1, 0],
                              'gate_color': [color_hex, '9EA6B4', '212721', '0086D6'],
                              'gate_material': ['PETG', 'PLA', 'PLA', 'PLA'], 'gate': 0, 'filament': 'Loaded'}}
        self.light = True
        self.files, self.history = [], []
        self.files_ver, self.meta_ver = 0, 0
        self.net, self.busy = {}, {}
        self.notice = self.offline_since = None

    def meta(self, path):
        return None


sys.modules['moon'] = SimpleNamespace(Moon=FakeMoon, parse_hex=lambda rgb: int(rgb.lstrip('#')[:6], 16))
lv.linux_fbdev_create = display_create
lv.linux_fbdev_set_file = lambda *args: None
lv.display.set_rotation = lambda *args: None
lv.evdev_create = pointer_create
lv.evdev_grab_device = lambda *args: None
lv.evdev_set_calibration = lambda *args: None
handler = logging.handlers.RotatingFileHandler
logging.handlers.RotatingFileHandler = lambda _, *a, **kw: handler(out / 'host-app.log', *a, **kw)
spec = importlib.util.spec_from_file_location('proto_app', app_file)
app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)
logging.handlers.RotatingFileHandler = handler
app_module.HERE = str(apprun)
app_module.App.reset_touch_axes = staticmethod(lambda: None)
app_module.App.backlight = lambda *args: None
app_module.App.keep_stock_paused = lambda *args: None
app = app_module.App()
hero = app.hero3d
assert hero.ok and hero.image is not None
assert hero.color == color and app.hero_color() == color
assert hero.frame == 0 and hero.waiting_intro
if native:
    with patch.object(hero3d, 'NATIVE_TINT', Path(native)), patch.dict(os.environ, KOBRA_HERO_TINT_WORKER='1'):
        hero.poll_tint(color)
        child = hero.cache_worker
        if child is not None:
            assert child.wait(timeout=60) == 0
            hero.poll_tint(color)
        assert hero.cache_path is not None and (hero.cache_path / 'complete').is_file()
lv.refr_now(app.disp)


class IntroStarted(Exception):
    pass


sleep = time.sleep
deadline = time.monotonic() + 2


def wait_for_intro(delay):
    if hero.phase == 'intro':
        raise IntroStarted
    assert time.monotonic() < deadline, 'the app loop did not start the deferred intro'
    sleep(delay)


with patch.object(app_module.time, 'sleep', wait_for_intro):
    try:
        app.run()
    except IntroStarted:
        pass
hero.suspend()
cache_dir = hero.cache_dir


def paint(index, light, allow_cache, loaded=True):
    app.moon.light = light
    app.moon.state['mmu']['filament'] = 'Loaded' if loaded else 'Unloaded'
    hero.cache_dir = cache_dir if allow_cache else out / 'empty-cache'
    hero.set_color(app.hero_color())
    hero._locate_cache()
    hero.position = index
    assert hero._present(force=True)
    assert hero.from_cache == (allow_cache and loaded)
    lv.refr_now(app.disp)
    return Image.frombytes('RGB', (800, 480), bytes(ffi.buffer(framebuffer)), 'raw', 'BGRX')


maximum = 0
expected_dir = os.environ.get('KOBRA_HOST_EXPECTED')
for light in (False, True):
    variant = 'on' if light else 'off'
    for frame in range(hero.assets.count):
        live, cached = (paint(frame, light, flag) for flag in (False, True))
        diff = max(endpoint[1] for endpoint in ImageChops.difference(live, cached).getextrema())
        maximum = max(diff, maximum)
        none = paint(frame, light, True, False)
        w, h = hero.assets.width, hero.assets.height
        path = hero.assets.frames[frame][0][light][0]
        base = Image.frombytes('RGB', (w, h), zlib.decompress(Path(path).read_bytes()), 'raw', 'BGRX')
        rect = (104, 52, 104 + w, 52 + h)
        assert none.crop(rect).tobytes() == base.tobytes()
        index = index_labels[frame]
        if expected_dir:
            expected = Path(expected_dir)
            for sig, screenshot in ((color_hex.upper(), live), ('none', none)):
                ref = Image.open(expected / f'f{index:03d}_light_{variant}_{sig}.png').convert('RGB')
                delta = max(channel[1] for channel in ImageChops.difference(screenshot.crop(rect), ref).getextrema())
                assert delta == 0, (index, variant, sig, delta)
        if expected_dir or index in (0, 1, 36):
            live.save(out / f'live-{variant}-f{index:03d}.png')
            cached.save(out / f'cached-{variant}-f{index:03d}.png')
            none.save(out / f'none-{variant}-f{index:03d}.png')
        if diff:
            raise AssertionError(f'{variant} frame {frame}, max RGB difference {diff}')
print(f'prototype, {2 * hero.assets.count} loaded frame pairs, max RGB difference {maximum}; bare tube matches base', flush=True)

if os.environ.get('KOBRA_HOST_CHECK_FILAMENT') == '1':
    app.nav('filament')
    assert app.view == ('browse', 'filament')
    ace = app.filament_ace
    assert ace is not None and ace.image is not None and not ace.image.has_flag(lv.OBJ_FLAG.HIDDEN)
    assert hero.image is None
    lv.refr_now(app.disp)
    Image.frombytes('RGB', (800, 480), bytes(ffi.buffer(framebuffer)), 'raw', 'BGRX').save(out / 'filament.png')
    app.nav('home')
    assert app.view == ('browse', 'home') and hero.image is not None
    assert ace.image is None
    paint(0, True, True).save(out / 'home.png')
    assert 'Traceback' not in (out / 'host-app.log').read_text()
    print('combined app rendered Home, Filament with ACE, and Home again')
