"""Verify the adapter deadline against L8 with the idle team's actual delta."""
import ast
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import patch
import zlib

import hero3d


home = Path(__file__).resolve().parent
scratch = home.parents[2]
checks = home / 'checks'
checks.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=checks) as work:
    source = Path(work) / 'main.py'
    shutil.copyfile(scratch / 'integ/stack/L8-pre-kms/app/main.py', source)
    delta = scratch / 'perf/idle/PATCH-VIEWDEADLINE-DELTA.diff'
    subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', str(delta)], cwd=work, check=True)
    tree = ast.parse(source.read_bytes())
    app_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'App')
    names = {'next_update', 'request_update', 'refresh_labels'}
    methods = [node for node in app_class.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = dict(time=NS(time=lambda: 0), VIEWS={'offline': ('offline', 'offline')},
                     BROWSE_VIEWS={name: ('browse', name) for name in ('home', 'files', 'controls', 'filament')},
                     DIM_AFTER=180)
    exec(compile(ast.Module(body=methods, type_ignores=[]), str(source), 'exec'), namespace)

host = runpy.run_path(str(home / 'check-retained.py'))
lv, pack = host['lv'], host['pack']
root = lv.obj(None)
lv.screen_load(root)
state = NS(modal=False, dimmed=False, pressing=False, requested=False)


def eligible():
    return lv.screen_active()._pointer == root._pointer and not (state.modal or state.dimmed)


hero = hero3d.Hero3D(pack, host['display'], host['touch'], lambda: True, eligible, lambda: False,
                     widget_event=host['widget_event'], delete_widgets=host['delete_widgets'])
assert hero.attach_home(root) and hero.wake_deadline() is None
manifest = json.loads((pack / 'manifest.json').read_text())
index = 70
pixels = zlib.decompress((pack / manifest['frames'][index]['light_off']).read_bytes())
receipt = NS(index=index, pack_id=manifest['pack_id'], digest=hashlib.sha256(pixels).hexdigest())
assert not hero.adopt_boot_frame(NS(**{**vars(receipt), 'digest': '0' * 64}))
assert hero.frame == 0 and hero.adopt_boot_frame(receipt)

screen = NS(wake_deadline=hero.wake_deadline, upd=[lambda: hero.update(None, not state.pressing)])
app = NS(last_k3=100., last_touch=100., view=('browse', 'home'), current=screen, upd=screen.upd,
         touching=lambda: state.pressing, modal_open=lambda: state.modal,
         screens={('browse', 'home'): screen}, _wake_pending=False, dimmed=False, _state={'stale': True},
         pending=None, display_pipeline=None, toast_key=None, retry_at=0., frame_pending=None,
         prebuild_views=[], files_thumbs=NS(retry_deadline=lambda: float('inf')),
         update_timer=NS(ready=lambda: setattr(state, 'requested', True)))
next_update = namespace['next_update']
clock = NS(now=100.)
with patch.object(hero3d, 'time', NS(monotonic=lambda: clock.now)):
    assert hero.boot_frozen and not hero.update(0xe53935, True)
    hero._step(None)
    assert hero.frame == index
    assert not hero.variant and hero.wake_deadline() is None
    assert bytes(hero.base[hero.bank].view) == pixels
    assert next_update(app, clock.now) == 105.
    hero.release_boot_frame(resume=True)
    assert hero.phase == 'boot' and hero.wake_deadline() is None
    for frame in (71, 0, 1):
        clock.now += .13
        hero._step(None)
        assert hero.frame == frame
    due = clock.now + hero3d.BOOT_RETURN_DELAY
    assert hero.phase == 'idle' and hero.wake_deadline() == due

    clock.now = due - .3
    app.last_k3 = clock.now
    assert next_update(app, clock.now) == due
    hero.pressed = state.pressing = True
    assert hero.wake_deadline() is None and next_update(app, clock.now) != due
    hero.pressed = state.pressing = False
    app.dimmed = state.dimmed = True
    assert hero.wake_deadline() is None and next_update(app, clock.now) != due
    app.dimmed = state.dimmed = False

    clock.now = due
    namespace['refresh_labels'](app)
    assert hero.phase == 'return'
    clock.now += .6
    hero._step(None)
    assert hero.frame == 0 and hero.wake_deadline() is None

    hero.position = 8
    assert hero._present()
    hero.interaction(False)
    due = hero.wake_deadline()
    state.modal = True
    assert hero.wake_deadline() is None and next_update(app, clock.now) != due
    clock.now = due + .2
    state.modal = False
    namespace['request_update'](app)
    assert state.requested and hero.wake_deadline() == due
    namespace['refresh_labels'](app)
    assert hero.phase == 'return' and hero.wake_deadline() is None
    clock.now += .6
    hero._step(None)
    assert hero.frame == 0 and hero.phase == 'idle' and hero.wake_deadline() is None

    def boot_to(angle):
        receipt_index = (angle - 3) % hero.assets.count
        base = pack / manifest['frames'][receipt_index]['light_off']
        digest = hashlib.sha256(zlib.decompress(base.read_bytes())).hexdigest()
        assert hero.adopt_boot_frame(NS(index=receipt_index, digest=digest))
        hero.release_boot_frame(resume=True)
        for _ in range(3):
            clock.now += .13
            hero._step(None)
        assert hero.frame == angle and hero.phase == 'idle'
        return clock.now

    for angle, direction in ((5, -1), (17, -1), (40, 1), (66, 1)):
        last_boot = boot_to(angle)
        deadline = hero.wake_deadline()
        assert deadline == last_boot + .3
        clock.now = deadline - .01
        app.last_k3 = clock.now
        assert next_update(app, clock.now) == deadline
        namespace['refresh_labels'](app)
        assert hero.frame == angle and hero.phase == 'idle'
        clock.now = deadline
        namespace['refresh_labels'](app)
        distance = min(angle, hero.assets.count - angle)
        assert hero.phase == 'return' and hero.timer is not None and hero.wake_deadline() is None
        ease = hero.motion[-1]
        assert ease == max(.45, min(.85, distance / 24))
        tick = hero3d.FRAME_MS / 1000
        completion_limit = deadline + ease + tick + 1e-9
        frames = [hero.frame]
        first_front = None
        while hero.phase == 'return' and clock.now < completion_limit:
            clock.now += tick
            hero._step(None)
            if hero.frame != frames[-1]:
                frames.append(hero.frame)
                if hero.frame == 0:
                    first_front = clock.now
        travelled = [((frame - angle) * direction) % hero.assets.count for frame in frames]
        assert travelled == sorted(set(travelled)) and travelled[-1] == distance, frames
        assert first_front is not None and first_front - last_boot <= 1.15
        assert hero.frame == 0 and hero.timer is None and clock.now <= completion_limit
        print(f'f{angle:03d} {"forward" if direction > 0 else "backward"}: beat {deadline - last_boot:.3f} s, '
              f'ease {ease:.3f} s, f000 after {first_front - deadline:.3f} s of easing, '
              f'timer ends after {clock.now - deadline:.3f} s of easing')

    for during_return in (False, True):
        boot_to(17)
        if during_return:
            clock.now = hero.wake_deadline()
            namespace['refresh_labels'](app)
            clock.now += .2
            hero._step(None)
            assert hero.phase == 'return'
        angle = hero.frame
        hero.interaction(True)
        assert hero.motion is None and hero.frame == angle
        clock.now += .2
        hero.interaction(False)
        assert hero.wake_deadline() == clock.now + hero3d.RETURN_DELAY
        clock.now += .31
        namespace['refresh_labels'](app)
        assert hero.phase == 'idle' and hero.frame == angle

lv.screen_load(host['other'])
host['delete_widgets'](root)
assert hero.wake_deadline() is None
print('L8 wake scheduling passed for rest, boot hold and continuation, drag, dim, modal, and expired return on modal close.')
