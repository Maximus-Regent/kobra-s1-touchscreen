"""Render the integrated Home and ACE with native host LVGL and fixture states."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

from PIL import Image, ImageChops


ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
HERO = (104, 52, 440, 480)
READY = {
    'online': True, 'webhooks': {'state': 'ready'}, 'idle_timeout': {'state': 'Idle'},
    'print_stats': {'state': 'standby', 'filename': '', 'print_duration': 0},
    'virtual_sdcard': {'progress': 0}, 'extruder': {'temperature': 24, 'target': 0},
    'heater_bed': {'temperature': 21, 'target': 0},
    'mmu': {'filament': 'Loaded', 'gate': 0, 'num_gates': 4, 'gate_status': [1, 1, 1, 0],
            'gate_material': ['PLA', 'PLA', 'PETG', 'PLA'], 'ttg_map': [0, 1, 2, 3],
            'gate_color': ['e53935', '0086d6', 'f2f2ee', '000000']},
}


def check(work):
    OUT.mkdir(parents=True, exist_ok=True)
    for file in SOURCE.iterdir():
        if file.name not in ('fonts', 'main.py'):
            (work / file.name).symlink_to(file)
    code = (SOURCE / 'main.py').read_text()
    (work / 'main.py').write_text(code.replace("'/tmp/kobra-ui.log'", repr(str(OUT / 'app.log'))))
    (work / 'fonts').symlink_to('/home/z/design-host/run/fonts')
    os.environ.update(KOBRA_MOONRAKER='http://127.0.0.1:1', KOBRA_LVGL_STOCK='1',
                      KOBRA_HERO_TINT_WORKER='0', KOBRA_ADAPTIVE_RAM='0', KOBRA_CACHE=str(work / 'cache'),
                      KOBRA_CJK_FONT='/home/z/design-host/NotoSansHans-Medium.otf')
    for key in ('KOBRA_CAPTURE_DIR', 'KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_HERO_INTRO', 'KOBRA_TAB'):
        os.environ.pop(key, None)
    sys.argv[:] = ['sim.py', '/dev/null', str(OUT), str(work)]
    sim = ROOT / 'scratch/design/host/sim.py'
    scope = {}
    exec(compile(sim.read_text().split('\napp = M.App()\n', 1)[0], str(sim), 'exec'), scope)
    ui, moon, lv = (scope[name] for name in ('M', 'moon', 'lv'))
    ui.HERE = str(work)
    ui.ICONS = str(work / 'assets/lucide-sub.ttf')
    moon.GCODES = str(work)

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.light = True
            self.files_ready = True
            self.state = self.last_online = deepcopy(READY)

        def _subscribe(self):
            pass

        _refresh_loop = _meta_loop = _subscribe

        def _job_loop(self, _):
            pass

    ui.Moon = FixtureMoon
    ui.App.create_display_pipeline = lambda self: None

    def pointer(app):
        device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
        device.set_display(app.disp)
        return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

    ui.App.create_pointer = pointer
    app = ui.App()
    app.printmode.observe('idle', time.monotonic())
    app.printmode.switch(False)
    home_key = ui.BROWSE_VIEWS['home']
    home = app.screens[home_key]
    hero = home.hero3d
    assert app.first_frame_rendered and hero.ok and hero.display_status is None
    app.render(home_key)
    assert hero.display_status[0] == 'ready' and hero.shows_display_status, (hero.display_status, hero.frame, hero.variant, hero.boot_frozen, hero._display_unavailable, hero._display_image)

    def capture(name):
        scope['C'].lv_refr_now(lv.ffi.NULL)
        frame = Image.frombuffer('RGB', (800, 480), bytes(scope['ffi'].buffer(scope['FB'])), 'raw', 'BGRX', 0, 1)
        frame.save(OUT / (name + '.png'))
        return frame

    def frame(state, kind, name):
        # Keep Home active to inspect all faces, including states that normally open a separate full screen.
        app.moon.state = state
        app.render(home_key)
        assert app.view == home_key and app.screens[home_key] is home and home.hero3d is hero
        assert hero.display_status[0] == kind and hero.shows_display_status, (kind, hero.display_status)
        return capture(name)

    ready = capture('home-ready-lamp-on')
    app.moon._set_light(False)
    dark = frame(deepcopy(READY), 'ready', 'home-ready-lamp-off')
    assert not hero.variant and ImageChops.difference(ready.crop(HERO), dark.crop(HERO)).getbbox()
    app.moon._set_light(True)
    colors = []
    for gate, color in enumerate(('red', 'blue', 'white')):
        state = deepcopy(READY)
        state['mmu']['gate'] = gate
        shot = frame(state, 'ready', 'home-filament-' + color)
        assert hero.color == int(state['mmu']['gate_color'][gate], 16)
        colors.append(shot.crop(HERO).tobytes())
    assert len(set(colors)) == 3

    rear = next(index for index, variants in enumerate(hero.assets.display_layers) if not variants[True])
    hero.position = float(rear)
    assert hero._present(force=True) and not hero.shows_display_status
    caption = next(child for i in range(home.root.get_child_count())
                   if isinstance(child := home.root.get_child(i), lv.label) and child.get_x() == ui.X0 + 18
                   and child.get_text() == 'Ready')
    assert not caption.has_flag(lv.OBJ_FLAG.HIDDEN)
    capture('home-rear-compact-ready')
    app.dim()
    assert app.dimmed and hero.wake_deadline() is None
    assert app.wake_on_press() and app.view == home_key and hero.frame == rear
    app._wake_pending = False
    app.show_bright_frame()
    assert not app.dimmed and hero.frame == rear and not hero.shows_display_status
    hero.position = 0.0
    assert hero._present(force=True) and hero.shows_display_status
    assert caption.has_flag(lv.OBJ_FLAG.HIDDEN)

    app.moon.state = deepcopy(READY)
    app.render(ui.BROWSE_VIEWS['filament'])
    assert not app.current.snapshot_busy()
    capture('filament-ace')
    app.render(home_key)
    assert app.current is home and home.hero3d is hero

    printing = deepcopy(READY)
    printing['print_stats'].update(state='printing', filename='Calibration plate.gcode', print_duration=180)
    printing['virtual_sdcard']['progress'] = .41
    printing['extruder'].update(temperature=211, target=210)
    app.printmode.observe('printing', time.monotonic())
    app.printmode.switch(True)
    frozen = (hero.frame, hero.bank, hero.position, hero.variant, hero.color)
    first = frame(printing, 'printing', 'home-printing-41')
    printing = deepcopy(printing)
    printing['virtual_sdcard']['progress'] = .42
    second = frame(printing, 'printing', 'home-printing-42')
    assert frozen == (hero.frame, hero.bank, hero.position, hero.variant, hero.color)
    assert hero.timer is None and hero.cache_worker is None
    delta = ImageChops.difference(first.crop(HERO), second.crop(HERO)).getbbox()
    rect = hero.assets.display_layers[hero.frame][hero.variant][0]
    x, y, w, h = rect
    assert delta and x <= delta[0] < delta[2] <= x + w and y <= delta[1] < delta[3] <= y + h, (delta, rect)

    for kind in ('paused', 'error', 'runout', 'heating', 'offline'):
        state = deepcopy(READY)
        if kind in ('paused', 'error', 'runout'):
            state['print_stats']['state'] = 'paused' if kind == 'runout' else kind
        if kind == 'runout':
            state['mmu']['reason_for_pause'] = 'Filament runout at slot 1'
        if kind == 'heating':
            state['extruder']['target'] = 210
        if kind == 'offline':
            state['online'] = False
        frame(state, kind, 'home-' + kind)
    proof = dict(states=['ready', 'printing', 'paused', 'error', 'runout', 'heating', 'offline'],
                 lean_change=delta, display_rect=rect, retained_home=True, lamp_variants=True, wake=True,
                 tints=['red', 'blue', 'white'])
    (OUT / 'results.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(proof, flush=True)


with tempfile.TemporaryDirectory(prefix='kobra-art-host-') as directory:
    check(Path(directory))
