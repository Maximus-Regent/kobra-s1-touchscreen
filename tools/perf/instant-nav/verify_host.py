"""Compare cached and partially updated tabs with ordinary LVGL refreshes."""
import ctypes as ct
from hashlib import sha256
import logging.handlers
import os
from pathlib import Path
from types import SimpleNamespace

import lvgl as lv
import instant_nav

log_handler = logging.handlers.RotatingFileHandler
logging.handlers.RotatingFileHandler = lambda _, *args, **kwargs: log_handler(
    Path(__file__).with_name('evidence') / 'host-app.log', *args, **kwargs)
import main as ui
from instant_nav import RailSnapshots, Transition, SIZE, STRIDE


ffi, native = lv.ffi, lv._lvgl
fmt = lv.COLOR_FORMAT.XRGB8888.value
rot = lv.DISPLAY_ROTATION._180.value
FULL = (0, 0, 799, 479)
scratch = ffi.new('uint8_t[]', SIZE)
frame = ffi.new('uint8_t[]', SIZE)
damage = []


@ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
def flush(d, area, pixels):
    a = area[0]
    w, h = a.x2 - a.x1 + 1, a.y2 - a.y1 + 1
    offset = (479 - a.y2) * STRIDE + (799 - a.x2) * 4
    native.lv_draw_sw_rotate(pixels, frame + offset, w, h,
                             native.lv_display_get_buf_active(d).header.stride, STRIDE, rot, fmt)
    damage.append((a.x1, a.y1, a.x2, a.y2))
    native.lv_display_flush_ready(d)


class Backend:
    busy = False

    def allocate_snapshot(self):
        return SimpleNamespace(pixels=ffi.new('uint8_t[]', SIZE), sync=lambda **_: None)

    def snapshot_writable(self, page):
        return True

    def present_snapshot(self, page):
        ffi.memmove(frame, page.pixels, SIZE)
        return True


class FakeMoon:
    state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
             'extruder': {'temperature': 25.0}, 'heater_bed': {'temperature': 24.0},
             'mmu': {'num_gates': 4, 'gate': 0, 'gate_color': ['#eeeeee', '#4466aa', '#55aa77', '#888888'],
                     'gate_material': ['PLA'] * 4, 'gate_status': [1] * 4}}
    files = [{'path': f'Plate {i}.gcode', 'modified': i} for i in range(8)]
    history = []
    light = False
    files_ready = True
    priority_busy = False
    priority_until = 0.0
    files_ver = meta_ver = 0
    notice = offline_since = None
    net = {}
    busy = {}
    cache_dir = str(Path(__file__).with_name('build') / 'host-fixture-cache')

    def __init__(self, **_):
        pass

    def meta(self, path):
        return {'time': 4200}

    def set_touching(self, value):
        pass

    def refresh_files_on_open(self):
        pass

    def prefetch_file_metadata(self, records):
        pass

    def file_metadata(self, revision):
        return None

    def start_background(self):
        pass

    def set_view(self, name):
        pass


def display_create():
    disp = lv.display_create(800, 480)
    disp.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    disp.set_buffers(scratch, None, SIZE, lv.DISPLAY_RENDER_MODE.PARTIAL)
    disp.set_flush_cb(flush)
    return disp


def fake_pointer(lv, display, *_):
    indev = lv.indev_create()
    indev.set_type(lv.INDEV_TYPE.POINTER)
    indev.set_display(display)
    indev.get_read_timer().pause()
    return SimpleNamespace(indev=indev, reports=SimpleNamespace(queue=()))


def rgb_hash():
    raw = bytes(ffi.buffer(frame))
    return sha256(raw[0::4] + raw[1::4] + raw[2::4]).hexdigest()


lv.linux_fbdev_create = display_create
lv.linux_fbdev_set_file = lambda *_: None
ui.App.reset_touch_axes = ui.App.backlight = ui.App.keep_stock_paused = lambda *_: None
boot = []


def display_pipeline(*_, **__):
    boot.append('pipeline')
    return SimpleNamespace(scanout=Backend(), snapshot_scratch=scratch,
                           retry=lambda: None, present=lambda **_: boot.append('present'),
                           service=lambda: None, retry_deadline=None, resume_flushes=lambda: None,
                           mode='KMS page flip')


ui.DisplayPipeline = display_pipeline
ui.QueuedPointer = fake_pointer
ui.Moon = FakeMoon
ui.HERE = str(Path(__file__).parents[2] / 'integ' / 'app')
ui.ICONS = str(Path(__file__).parents[2] / 'design' / 'assets' / 'src-fonts' / 'MaterialIcons-Regular.ttf')
clock = ui.clock
ui.clock = lambda _=None: clock(1764694800)
host_libraries = Path(__file__).with_name('build') / 'host'
if hasattr(ui, 'finish_boot_player'):
    os.environ['KOBRA_BOOT_STAGE'] = 'yes'

    def finish_boot_player():
        boot.append('claim')
        return None, None

    ui.finish_boot_player = finish_boot_player
    instant_nav.RailSnapshots = lambda lv, disp, pipeline, _, keys, event, *args: RailSnapshots(
        lv, disp, pipeline, host_libraries, keys, event, *args)
app = ui.App()
backend = app.display_pipeline if hasattr(app, 'display_pipeline') else app.pipeline
fresh = hasattr(app.current, 'snapshot_revision')


def refresh_capture(initial=False):
    old_state = app._state
    app._state = app.st()
    try:
        if initial:
            app.capture_idle_snapshot(ui.time.monotonic())
        else:
            callbacks = (app.prepare_snapshot, app.snapshot_stamp) if fresh else (app.prepare_snapshot,)
            app.snapshots.capture_one(app.screens, ui.time.monotonic(), *callbacks)
    finally:
        app._state = old_state


if hasattr(app, 'capture_idle_snapshot'):
    assert boot[:3] == ['claim', 'pipeline', 'present'], boot
    assert app.snapshots is None and app.first_frame_rendered
    app.snapshots_enabled = True
    refresh_capture(initial=True)
    assert app.snapshots.active is app.current
    print('Boot player releases fb0 and the first frame presents before snapshot attachment')
else:
    app.snapshots = RailSnapshots(lv, app.disp, backend, host_libraries, ui.BROWSE_TABS, ui.widget_event)
app.prebuild_at = 0

for _ in ui.BROWSE_TABS:
    if hasattr(app, 'idle_work_deadline'):
        app.last_touch -= 3
        app.last_flush_at -= 1
        app.idle_work_again = 0.0
    app.tick()
    app.last_touch -= 3
lv.refr_now(app.disp)
for _ in ui.BROWSE_TABS:
    refresh_capture()
assert app.snapshots.captures == 5, app.snapshots.captures
refresh_capture()
assert app.snapshots.captures == 5, 'Unchanged tabs should not be recaptured'

for key in (*ui.BROWSE_TABS[1:], ui.BROWSE_TABS[0]):
    app.nav(key[1], rail=True)
    app.finish_contact(None)
    assert app.view == key and app.snapshots.hits
    cached = rgb_hash()
    lv.refr_now(app.disp)
    cache_hash = rgb_hash()
    assert cached == cache_hash, (key, cached, cache_hash)
    rail = [bytes(ffi.buffer(frame + ((479 - y) * 800 + (799 - 18)) * 4, 3))
            for y in (46, 126, 206, 286, 430)]
    assert len(set(rail)) == 2 and rail.count(rail[ui.BROWSE_TABS.index(key)]) == 1, rail
    app.scr.invalidate()
    lv.refr_now(app.disp)
    assert rgb_hash() == cache_hash, (key, cache_hash, rgb_hash())
    print(key[1], cache_hash)
    # Refresh this synthetic full-screen invalidation before the next check.
    refresh_capture()

if fresh:
    app.moon.state = dict(app.moon.state, extruder={'temperature': 179.0})
else:
    app.moon.state['extruder']['temperature'] = 179.0
app.nav('controls', rail=True)
app.finish_contact(None)
stale = rgb_hash()
damage.clear()
lv.refr_now(app.disp)
corrected = rgb_hash()
assert stale != corrected and damage, damage
if fresh:
    assert FULL in damage and app.snapshots.hits == 5, (damage, app.snapshots.hits)
else:
    assert FULL not in damage and app.snapshots.hits == 6, (damage, app.snapshots.hits)
app.scr.invalidate()
lv.refr_now(app.disp)
assert corrected == rgb_hash(), (corrected, rgb_hash())
print('live correction', corrected, 'damage', damage[:-1], 'hits', app.snapshots.hits)

# Publish structural data after a valid hidden capture but before any idle
# root refresh. No cached frame should get submitted for the tap.
if fresh or os.environ.get('INSTANT_NAV_REQUIRE_FRESH') == '1':
    key = ('browse', 'filament')
    app.snapshots.cursor = ui.BROWSE_TABS.index(key)
    if fresh:
        app.snapshots.entries[key].dirty = True
    else:
        app.snapshots.entries[key].damage.add(FULL)
    refresh_capture()
    filament = app.screens[key]
    digest = bytes(ffi.buffer(app.snapshots.entries[key].page.pixels, SIZE))
    hits = app.snapshots.hits
    mmu = dict(app.moon.state['mmu'], gate_color=['#e03790', '#4466aa', '#55aa77', '#888888'])
    app.moon.state = dict(app.moon.state, mmu=mmu)
    damage.clear()
    app.nav('filament', rail=True)
    app.finish_contact(None)
    assert app.view == key and app.snapshots.hits == hits, 'Tap submitted an obsolete Filament snapshot'
    lv.refr_now(app.disp)
    assert damage == [FULL], damage
    first_live = rgb_hash()
    old_image = sha256(digest[0::4] + digest[1::4] + digest[2::4]).hexdigest()
    assert first_live != old_image
    app.scr.invalidate()
    lv.refr_now(app.disp)
    assert rgb_hash() == first_live
    print('Hidden Filament color changed before the tap; first destination frame equals live render', first_live)
    if fresh:
        app.nav('controls', rail=True)
        app.finish_contact(None)
        old_revision = filament.snapshot_revision
        app.moon.state = dict(app.moon.state, mmu=dict(mmu, gate_color=['#e6ca39', '#4466aa', '#55aa77', '#888888']))
        app.snapshots.cursor = ui.BROWSE_TABS.index(key)
        app.snapshots.entries[key].dirty = True
        refresh_capture()
        assert filament.snapshot_revision > old_revision
        hits = app.snapshots.hits
        app.nav('filament', rail=True)
        app.finish_contact(None)
        assert app.snapshots.hits == hits + 1
        first_live = rgb_hash()
        lv.refr_now(app.disp)
        app.scr.invalidate()
        lv.refr_now(app.disp)
        assert rgb_hash() == first_live
        print('Capture ahead of hidden refresh loads new structural data and the next cached tap is exact', first_live)

if os.environ.get('INSTANT_NAV_HERO_TEST') == '1':
    import sys

    workspace = Path(__file__).parents[3]
    hero_dir = workspace / 'scratch/design3d/integ3d/home'
    assets = workspace / 'project/model3d/device/kobra_printer'
    sys.path.insert(0, str(hero_dir))
    from hero3d import Hero3D, loaded_filament_color

    os.environ['KOBRA_HERO_DIR'] = str(assets)
    os.environ.pop('KOBRA_HERO_INTRO', None)
    home_key = ui.BROWSE_VIEWS['home']
    home = app.screens[home_key]
    has_hooks = hasattr(home, 'snapshot_key')
    mmu = dict(app.moon.state['mmu'], filament='loaded', gate=0, gate_color=['#d95b4a'])
    app.moon.state = dict(app.moon.state, mmu=mmu)

    def hero_color():
        return loaded_filament_color(app.st().get('mmu'), lambda raw: int(raw.lstrip('#'), 16))

    hero = Hero3D(assets, app.disp, app.touch, lambda: app.moon.light,
                  lambda: lv.screen_active()._pointer == home.root._pointer, app.guard,
                  cache_dir=Path(__file__).with_name('build') / 'host-hero-cache',
                  widget_event=ui.widget_event, delete_widgets=ui.delete_widgets)
    assert hero.attach(home.root, 104, 52)
    # The design port reserves a slot for the printer. This base still draws
    # an opaque thumbnail there, so layer the test hero above it.
    hero.image.move_foreground()
    home.snapshot_busy = lambda: hero.phase != 'idle' or hero.timer is not None
    home.snapshot_key = lambda: (hero.frame, bool(app.moon.light), hero_color(), hero.ok and hero.image is not None)
    home.parts.append(lambda: hero.update(hero_color(), allow_intro=False))
    app.snapshots.cursor = ui.BROWSE_TABS.index(home_key)
    app.snapshots.entries[home_key].dirty = True
    refresh_capture()
    entry = app.snapshots.entries[home_key]
    assert hero.frame == 0 and hero.color == hero_color() and not entry.dirty

    revision = home.snapshot_revision
    old = bytes(ffi.buffer(entry.page.pixels, SIZE))
    hero.position = 9
    assert hero._present() and hero.frame == 9
    # Leave the status object identity unchanged to isolate the view provider
    # from the ordinary structural-data freshness check.
    mmu['gate_color'][0] = '#406acc'
    assert home.snapshot_revision == revision and not entry.dirty
    hits = app.snapshots.hits
    damage.clear()
    app.nav('home', rail=True)
    app.finish_contact(None)
    assert app.view == home_key and app.snapshots.hits == hits, 'Tap submitted an obsolete Hero snapshot'
    lv.refr_now(app.disp)
    assert damage == [FULL], damage
    first = rgb_hash()
    assert first != sha256(old[0::4] + old[1::4] + old[2::4]).hexdigest()
    assert hero.frame == 9 and hero.color == hero_color()
    app.scr.invalidate()
    lv.refr_now(app.disp)
    assert rgb_hash() == first
    print('Hidden hero angle and colour changed; first Home frame matches a live redraw', first)

    if has_hooks:
        hero._start_timer()
        assert hero.phase == 'idle' and hero.timer is not None
        app.snapshots.cursor = ui.BROWSE_TABS.index(home_key)
        refresh_capture()
        assert entry.dirty, 'Snapshot captured with a queued hero frame'
        hero._stop_timer()
        hero.pressed = True
        app.snapshots.cursor = ui.BROWSE_TABS.index(home_key)
        refresh_capture()
        assert entry.dirty, 'Snapshot captured during a hero gesture'
        hero.pressed = False
        app.snapshots.cursor = ui.BROWSE_TABS.index(home_key)
        refresh_capture()
        assert not entry.dirty
        assert rgb_hash() == first
        print('Hero timer and drag block capture; the settled frame can be captured')

        app.nav('controls', rail=True)
        app.finish_contact(None)
        assert app.view != home_key and not entry.dirty
        revision = home.snapshot_revision
        mmu['gate_color'][0] = '#51a071'
        assert home.snapshot_revision == revision and hero.frame == 9 and hero.color == 0x406acc
        hits = app.snapshots.hits
        damage.clear()
        app.nav('home', rail=True)
        app.finish_contact(None)
        assert app.snapshots.hits == hits, 'Tap submitted a Hero snapshot with obsolete loaded colour'
        lv.refr_now(app.disp)
        current = rgb_hash()
        assert damage == [FULL] and current != first, (damage, current, first, hero.color, hero_color())
        assert hero.frame == 9 and hero.color == hero_color()
        app.scr.invalidate()
        lv.refr_now(app.disp)
        assert rgb_hash() == current
        print('Changing only the hidden loaded colour also rejects the cached frame', current)

if os.environ.get('INSTANT_NAV_CAPTURE_GATE_TEST') == '1':
    from verify_capture_gate import verify_capture_gate

    verify_capture_gate(app, ui, lv)

compose = ct.CDLL(str(Path(__file__).with_name('build') / 'host' / 'libinstant_fx.so')).instant_fx_frame
compose.argtypes = (ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_uint, ct.c_uint, ct.c_uint)
compose.restype = None
old_row, new_row = bytes(range(256)) * 12 + bytes(128), bytes(reversed(range(256))) * 12 + bytes(128)
old, new = old_row * 480, new_row * 480
out = ct.create_string_buffer(SIZE)
width, shift = 696 * 4, 117 * 4
compose(out, old, new, 1, 117, 0)
forward = new_row[width-shift:width] + old_row[:width-shift] + new_row[width:]
assert out.raw == forward * 480
compose(out, old, new, 1, 117, 1)
reverse = old_row[shift:width] + new_row[:shift] + new_row[width:]
assert out.raw == reverse * 480
compose(out, old, new, 0, 97, 0)
blend = bytes((a * 159 + b * 97 + 128) >> 8 for a, b in zip(old_row[:width], new_row[:width])) + new_row[width:]
assert out.raw == blend * 480
print('FX60 forward/reverse slide, fade and destination rail match pixel references')

if hasattr(app, 'start_contact'):
    transition = app.snapshots.transition = Transition(None, 'slide', False)
    app.start_contact(49, 286, 1)
    assert transition.cancelled and app.contact is not None
    assert (app.contact.x0, app.contact.y0) == (49, 286)
    print('Touch Feel contact initialization also requests nonblocking transition completion')


class UnavailableCma(Backend):
    def allocate_snapshot(self):
        raise OSError('test CMA exhaustion')


backend.scanout = UnavailableCma()
refresh_capture()
assert not app.snapshots.entries
hit_count = app.snapshots.hits
app.nav('settings', rail=True)
app.finish_contact(None)
lv.refr_now(app.disp)
assert app.view == ('browse', 'settings') and app.snapshots.hits == hit_count
print('CMA allocation failure preserves ordinary LVGL navigation')
