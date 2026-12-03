"""Exercise the adapter with LVGL and the actual retained widget helpers."""
import ast
import json
import os
from pathlib import Path
import time
from types import SimpleNamespace
from unittest.mock import patch

import lvgl as lv

import hero3d


def lifecycle_from(path):
    tree = ast.parse(path.read_bytes())
    names = {'widget_event', 'delete_widgets', 'release_widget_refs'}
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    scope = dict(lv=lv, _retired_widgets=[])
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), 'exec'), scope)
    return scope['widget_event'], scope['delete_widgets']


track = Path(__file__).resolve().parents[2]
pack = track.parents[1] / 'project/model3d/device/kobra_printer'
stack = track.parent / 'integ/stack/L8-pre-kms/app'
widget_event, delete_widgets = lifecycle_from(stack / 'main.py')
os.environ['KOBRA_HERO_DIR'] = str(pack)
os.environ.pop('KOBRA_HERO_INTRO', None)
lv.init()
ffi, native = lv.ffi, lv._lvgl
display = lv.display_create(800, 480)
native.lv_display_set_color_format(display._pointer, lv.COLOR_FORMAT.XRGB8888.value)
framebuffer = ffi.new('uint8_t[]', 800 * 480 * 4)
display.set_buffers(framebuffer, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)


@ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
def flush(raw, _area, _pixels):
    native.lv_display_flush_ready(raw)


display.set_flush_cb(flush)
home, other = lv.obj(None), lv.obj(None)
lv.screen_load(other)
state = SimpleNamespace(light=True, dim=False, modal=False, x=150, pressed=False)
touch = SimpleNamespace(get_point=lambda point: setattr(point._pointer[0], 'x', state.x),
                        get_state=lambda: int(state.pressed))
active = lambda: (native.lv_screen_active() == home._pointer and not state.dim and not state.modal)


def hero_instance():
    return hero3d.Hero3D(pack, display, touch, lambda: state.light, active, lambda: False,
                         widget_event=widget_event, delete_widgets=delete_widgets)


with patch.object(hero3d, '_read_into', wraps=hero3d._read_into) as read:
    start = time.perf_counter()
    hero = hero_instance()
    init_ms = (time.perf_counter() - start) * 1000
    assert hero.ok and not read.called
    start = time.perf_counter()
    assert hero.attach(home, 104, 52)
    attach_ms = (time.perf_counter() - start) * 1000
    first_reads = [str(Path(call.args[0]).relative_to(pack)) for call in read.call_args_list]
    assert first_reads == ['light_on/f000.z'], first_reads

image = hero.image
assert hero.attach(home, 104, 52) and hero.image is image
assert not hero.attach(other, 104, 52)
assert not hero.waiting_intro and hero.frame == 0 and hero.motion is None
assert not hero.update(None, True)
hero.wake()
assert hero.intro_pending is None
assert set(image._callbacks) and hero.phase == 'idle'
lv.screen_load(home)
lv.refr_now(display)

clock = SimpleNamespace(now=10.)
with patch.object(hero3d, 'time', SimpleNamespace(monotonic=lambda: clock.now)):
    def event(code, x, pressed=True):
        state.x, state.pressed = x, pressed
        native.lv_obj_send_event(image._pointer, code.value, ffi.NULL)

    events = lv.EVENT_CODE
    event(events.PRESSED, 150)
    event(events.PRESSING, 157)
    event(events.RELEASED, 157, False)
    assert hero.frame == 0 and hero.phase == 'idle'
    event(events.PRESSED, 150)
    event(events.PRESSING, 158)
    clock.now += .02
    event(events.PRESSING, 179)
    hero._step(None)
    assert hero.frame == 3 and hero.phase == 'drag'
    clock.now += .03
    event(events.RELEASED, 200, False)
    assert hero.phase == 'flick' and hero.motion[-1] == hero3d.FLICK_SECONDS
    clock.now += .35
    hero._step(None)
    clock.now += .25
    hero._step(None)
    assert hero.phase == 'idle' and hero.frame > 3

    for block in ('modal', 'dim'):
        setattr(state, block, True)
        event(events.PRESSED, 150)
        assert not hero.pressed and hero.timer is None
        setattr(state, block, False)
    lv.screen_load(other)
    event(events.PRESSED, 150)
    assert not hero.pressed and hero.timer is None
    frame = hero.frame
    assert hero.update(0xffffff, True)
    assert not hero.update(0xffffff, True) and hero.frame == frame and hero.motion is None
    state.light = False
    assert hero.update(0xffffff, True) and hero.variant is False
    assert hero.frame == frame and hero.motion is None
    lv.screen_load(home)
    assert hero.image is image and hero.frame == frame
    event(events.PRESSED, 150)
    event(events.PRESSING, 158)
    event(events.PRESSING, 186)
    assert hero.timer is not None and hero.pressed
    lv.screen_load(other)
    delete_widgets(home)
    assert hero.image is None and hero.timer is None and hero.motion is None and not hero.pressed

retired_root, replacement_root = lv.obj(None), lv.obj(None)
assert hero.attach(retired_root, 104, 52)
hero.detach()
assert hero.attach(replacement_root, 104, 52)
replacement = hero.image
delete_widgets(retired_root)
assert hero.image is replacement
delete_widgets(replacement_root)
assert hero.image is None

with patch.object(hero3d, '_read_into', side_effect=ValueError('corrupt selected frame')):
    failed = hero_instance()
    assert not failed.attach(other, 104, 52)
    assert not failed.ok and failed.image is None and not failed.overlays

with patch.dict(os.environ, {'KOBRA_HERO_INTRO': 'reveal'}):
    opted_in = hero_instance()
    assert opted_in.intro_mode == 'reveal' and opted_in.intro_pending == 'intro'

print(json.dumps(dict(host_init_ms=round(init_ms, 3), host_attach_ms=round(attach_ms, 3),
                      first_selected_reads=first_reads, settled_frame=frame)))
print('Verified retained attach, no entrance cue, drag, flick, hidden tint, gating, DELETE and corrupt-frame cleanup.')
