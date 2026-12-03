"""Exercise the retained Files view with native host LVGL and real worker threads."""
import hashlib
import logging.handlers
import os
from pathlib import Path
from statistics import median
from select import select
import sys
import time
from types import SimpleNamespace

track = Path(__file__).resolve().parent
appdir, output = map(lambda p: Path(p).resolve(), sys.argv[1:3])
host = Path.home() / 'design-host'
fixture = track.parent / 'perf-lab'
sys.path[:0] = [str(host / 'pylv'), str(appdir), str(fixture)]
output.mkdir(parents=True, exist_ok=True)
from fixture import Replay, prepare
from PIL import Image
import lvgl as lv
import moon

if not (output / 'gcodes').exists():
    prepare(output)
moon.GCODES = str(output / 'gcodes')
moon.CACHE = str(output / 'cache')
replay = Replay()
probe_names = '--probe-names' in sys.argv
if probe_names:
    replay.files = [{'path': f'Calibration bracket {i + 1:02d}.gcode',
                     'modified': 1790000000 - i * 3600, 'size': 1220000} for i in range(78)]

    def request(path, *args, **kwargs):
        if path.startswith('/server/files/metadata'):
            return {'result': {'filament_type': 'PLA', 'estimated_time': 1200}}
        return replay.request(path, *args, **kwargs)
else:
    request = replay.request
moon._req = request
ffi, native = lv.ffi, lv._lvgl
frame = ffi.new('uint8_t[]', 800 * 480 * 4)


@ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
def flush(display, area, pixels):
    native.lv_display_flush_ready(display)


@ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
def read(indev, data):
    data.point.x, data.point.y = point
    data.state = down


def display():
    d = lv.display_create(800, 480)
    native.lv_display_set_color_format(d._pointer, 0x11)
    d.set_buffers(frame, None, len(frame), lv.DISPLAY_RENDER_MODE.FULL)
    d.set_flush_cb(flush)
    return d


def pointer(*args):
    i = lv.indev_create()
    i.set_type(lv.INDEV_TYPE.POINTER)
    i.set_read_cb(read)
    return i


def noop(*args):
    pass


point, down = (0, 0), False
lv.linux_fbdev_create = display
lv.linux_fbdev_set_file = lv.display.set_rotation = noop
lv.evdev_create = pointer
lv.evdev_grab_device = lv.evdev_set_calibration = noop
handler = logging.handlers.RotatingFileHandler
logging.handlers.RotatingFileHandler = lambda path, *a, **kw: handler(output / 'app.log', *a, **kw)
import main
logging.handlers.RotatingFileHandler = handler


def queued_pointer(_, display, width, height, wake):
    indev = pointer()
    indev.set_display(display)
    return SimpleNamespace(indev=indev)


main.QueuedPointer = queued_pointer
if hasattr(main.App, 'create_display_pipeline'):
    main.App.create_display_pipeline = lambda self: None
main.ICONS = str(track.parent.parent / 'design/assets/src-fonts/MaterialIcons-Regular.ttf')
main.CJK = str(host / 'NotoSansHans-Medium.otf')
for name in ('reset_touch_axes', 'backlight', 'keep_stock_paused'):
    setattr(main.App, name, noop)
pin_cold = '--pin-cold' in sys.argv
if pin_cold:
    import thumb_cache
    available = thumb_cache.available_kib
    thumb_cache.available_kib = lambda: 70000
app = main.App()
candidate = hasattr(app, 'files_thumbs')
open_prebuilt = '--prebuilt' in sys.argv
last = time.monotonic()


def drive():
    global last
    now = time.monotonic()
    ms = int((now - last) * 1000)
    if ms:
        lv.tick_inc(ms)
        last += ms / 1000
    if hasattr(app, 'ui_wake') and select([app.ui_wake.fd], [], [], 0)[0]:
        app.ui_wake.drain()
        app.request_update()
    lv.timer_handler()
    time.sleep(.002)


def wait_for(predicate, timeout=4):
    deadline = time.monotonic() + timeout
    while not predicate():
        assert time.monotonic() < deadline, 'timed out'
        drive()


def shot(name):
    lv.refr_now(app.disp)
    pixels = bytes(ffi.buffer(frame))
    image = Image.frombuffer('RGB', (800, 480), pixels, 'raw', 'BGRX', 0, 1)
    image.save(output / f'{name}.png')
    return hashlib.sha256(pixels).hexdigest()


def object_count(o):
    return 1 + sum(object_count(o.get_child(i)) for i in range(o.get_child_count()))


wait_for(lambda: app.view[1] == 'home' and len(app.moon.files) == len(replay.files))
if open_prebuilt:
    wait_for(lambda: ('browse', 'files') in app.screens)
entered = time.monotonic()
app.nav('files')
lv.refr_now(app.disp)
assert app.view[1] == 'files'
if probe_names:
    import runpy
    sys.path.insert(0, str(track.parent / 'bench'))
    sys.modules['rp'] = SimpleNamespace()
    probe = runpy.run_path(str(track / 'panel-measure.py'))
    misses = []
    full_names = []
    previous = None
    for page in range(13):
        lv.refr_now(app.disp)
        pixels = Image.frombuffer('RGB', (800, 480), bytes(ffi.buffer(frame)), 'raw', 'BGRX', 0, 1)
        raw = pixels.transpose(Image.Transpose.ROTATE_180).convert('RGBA').tobytes('raw', 'BGRA')
        strip = probe['pixel_strip']
        names = tuple(strip(raw, x - 95, y + dy, 180) for x in (227, 450, 673)
                      for y in (197, 371) for dy in range(0, 26, 2))
        index = probe['pager_signature'](raw, False)
        full, _ = probe['signatures'](raw, False)
        if previous is not None:
            if names == previous[0]:
                misses.append(f'{page}→{page + 1}')
            assert index != previous[1], f'page indicator did not change at {page + 1}'
            if full != previous[2]:
                full_names.append(page + 1)
        previous = names, index, full
        app.files_turn(1)
    print('Old title ROI identical across known page changes:', ', '.join(misses) or 'none')
    print('Pager ROI distinguished all 12 transitions on the 13-page fixture')
    assert len(full_names) == 12, full_names
    print('Expanded title ROI distinguished all 12 transitions')
    sys.exit(0)
print(f'cold cards host wall milliseconds {(time.monotonic() - entered) * 1000:.2f}')
shot('first-files')
if candidate:
    if pin_cold:
        assert not app.files_thumbs.ready
        thumbnail_started = time.monotonic()
        thumb_cache.available_kib = available
        app.files_thumbs._retry_at = 0
    else:
        thumbnail_started = entered
    visible = {moon.file_revision(record) for record in app.moon.files[:6]}
    wait_for(lambda: visible <= app.files_thumbs.ready.keys())
    wait_for(lambda: app.current.files_ready is app.files_thumbs.ready)
    print(f'first six available in the view within host wall milliseconds '
          f'{(time.monotonic() - thumbnail_started) * 1000:.2f}')
    wait_for(lambda: len(app.files_thumbs.ready) == 12)
else:
    for item in app.moon.files:
        app.moon.meta(item['path'])
    wait_for(lambda: len(app.moon._meta) >= 12)
    app.render()
first = shot('warm-first-page')
counts = [object_count(app.scr)]
samples = []
for flip in range(50):
    now = time.perf_counter()
    app.files_turn(1 if flip % 2 == 0 else -1)
    lv.refr_now(app.disp)
    samples.append((time.perf_counter() - now) * 1000)
    counts.append(object_count(app.scr))
    assert app.files_page == (1 if flip % 2 == 0 else 0)
    if flip == 0:
        assert shot('warm-second-page') != first
assert (min(counts), max(counts)) == (counts[0], counts[0]) or not candidate, counts
print(f'50 flips LVGL tree objects min/max {min(counts)}/{max(counts)}')
print(f'50 flips host call/render wall milliseconds median/p95 {median(samples):.2f}/{sorted(samples)[47]:.2f}')
if candidate:
    assert len(list((output / 'cache/files-xrgb-v1').glob('*.xrgb'))) == 12
    previous = dict(app.files_thumbs.ready)
    replay.files[0]['size'] += 4
    app.moon.refresh_files()
    key = moon.file_revision(app.moon.files[0])
    wait_for(lambda: key in app.files_thumbs.ready)
    assert len(set(previous) - set(app.files_thumbs.ready)) == 1
    assert len(app.files_thumbs.ready) == 12
    calls = []
    request = replay.request
    moon._req = lambda *a, **kw: (calls.append(a[0]), request(*a, **kw))[1]
    original = app.moon.files[0]
    changed = dict(original, root='gcodes', size=original['size'] + 8)
    assert app.moon.apply_file_change({'action': 'modify_file', 'item': changed})
    assert not any(path.startswith('/server/files/list') for path in calls), calls
    assert app.moon._by_path[original['path']]['size'] == changed['size']
    assert not app.moon.apply_file_change({'action': 'move_dir', 'item': changed})
    assert app.moon.apply_file_change({'action': 'delete_file', 'item': changed})
    assert original['path'] not in app.moon._by_path
    assert not replay.posts
    print('size-only revision invalidated its old thumbnail, file events changed the catalog without a list request')
assert 'Traceback' not in (output / 'app.log').read_text()
