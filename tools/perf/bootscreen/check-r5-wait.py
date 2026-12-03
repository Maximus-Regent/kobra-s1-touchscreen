#!/usr/bin/env python3
"""Capture cold and warm waiting paths with the real r5 Home and host LVGL."""
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location('retained', HERE / 'check-retained.py')
verify = module_from_spec(spec)
spec.loader.exec_module(verify)
PREVIEW = HERE / 'preview'
OUT = PREVIEW / 'r5-wait'
HERO = (104, 52, 440, 480)
STATUS = (440, 176, 784, 304)


def run(base, scenario, tmp):
    for entry in base.glob('*.py'):
        shutil.copyfile(entry, tmp / entry.name)
    if not (tmp / 'waiting_art.py').is_file():
        with (HERE / 'PATCH-R5-WAITING.diff').open() as patch:
            subprocess.run(['patch', '--batch', '--forward', '--fuzz=0', '-p1'], stdin=patch, cwd=tmp, check=True)
    for name in ('fonts', 'assets'):
        (tmp / name).symlink_to(base / name, target_is_directory=True)
    (tmp / 'boot-assets').symlink_to(HERE / 'assets', target_is_directory=True)
    (tmp / 'hero').mkdir()
    pack = Path(os.environ.get('KOBRA_R5_TEST_HERO', verify.ROOT / 'project/model3d/device/kobra_printer'))
    (tmp / 'hero/kobra_printer').symlink_to(pack, target_is_directory=True)
    manifest = json.loads((pack / 'manifest.json').read_text())
    test_display = scenario == 'cold' and any('display' in row for row in manifest['frames'])
    if test_display:
        adapter = verify.DESIGN / 'integ3d/home'
        for name in ('hero3d.py', 'hero_display.py', 'hero_tint.py'):
            shutil.copyfile(adapter / name, tmp / name)
        (tmp / 'status_faces').symlink_to(adapter / 'status_faces', target_is_directory=True)
        (tmp / 'libhero_display.so').symlink_to(adapter / 'checks/display/libhero_display.so')
    path = tmp / 'main.py'
    path.write_text(path.read_text().replace("'/tmp/kobra-ui.log'", repr(str(tmp / 'app.log'))))
    for name in tuple(os.environ):
        if name.startswith('KOBRA_BOOT_') or name == 'KOBRA_SPLASH_SHOWN':
            del os.environ[name]
    os.environ.update(KOBRA_HERO_TINT_WORKER='0', KOBRA_CACHE=str(tmp / 'cache'))
    sys.argv = ['sim.py', '/dev/null', str(tmp), str(tmp)]
    ns = {}
    renderer = verify.HOST / 'sim.py'
    exec(compile(renderer.read_text().split('\napp = M.App()\n', 1)[0], str(renderer), 'exec'), ns)
    main, moon, lv = (ns[name] for name in ('M', 'moon', 'lv'))
    main.HERE = str(tmp)
    main.ICONS = str(verify.ROOT / 'scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf')
    moon.GCODES = str(tmp)

    class Moon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            if scenario == 'warm':
                self.state = self.last_online = verify.READY

        def _subscribe(self):
            pass

        _refresh_loop = _meta_loop = _subscribe

        def _job_loop(self, _queue):
            pass

    main.Moon = Moon

    def pointer(app):
        indev = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
        indev.set_display(app.disp)
        return SimpleNamespace(indev=indev, reports=SimpleNamespace(queue=[]))

    main.App.create_pointer = pointer
    if test_display:
        from hero_display import printer_face_status

        mount = main.App.mount_home_hero

        def mount_with_face(self, view):
            mount(self, view)
            view.hero3d.set_display_status(printer_face_status(verify.READY))

        main.App.mount_home_hero = mount_with_face
    reference = Image.open(PREVIEW / '06-player-handoff.png').convert('RGB')
    physical = reference.transpose(Image.Transpose.ROTATE_180).tobytes('raw', 'BGRX')
    _, scanned, _ = verify.fake_kms(tmp, physical)
    if scenario == 'cold':
        stage, receipt = tmp / 'stage', tmp / 'handoff'
        os.environ.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(receipt))
        stage.write_text('connecting\nWorkshop Network\n')
        shutil.copyfile(PREVIEW / '06-status.lvraw', tmp / 'handoff.status')
        index, pack_id, digest = (PREVIEW / '06-frame.txt').read_text().split()
        assert json.loads((pack / 'manifest.json').read_text())['pack_id'] == pack_id
        boot_stamp = time.monotonic_ns()
        receipt.write_text(f'v1 {index} {boot_stamp} {pack_id} {digest}\n')
    app = main.App()
    views = {}

    def shot(name):
        ns['C'].lv_refr_now(lv.ffi.NULL)
        app.display_pipeline.present(wait_all=True)
        _, scan = scanned[-1]
        frame = Image.frombytes('RGB', (800, 480), scan, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)
        frame.save(OUT / f'{scenario}-{name}.png')
        views[name] = dict(view=app.view[1], hero_sha256=hashlib.sha256(frame.crop(HERO).tobytes()).hexdigest())
        return frame

    initial = shot('first')
    if scenario == 'cold':
        assert app.view == main.BOOT_VIEW
        first_stamp, first_scan = scanned[0]
        first = Image.frombytes('RGB', (800, 480), first_scan, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)
        assert first_stamp > boot_stamp
        assert not ImageChops.difference(first, reference).getbbox(), 'first flip changed boot RGB'
        assert not ImageChops.difference(initial, reference).getbbox()
        views['first'].update(pack_id=pack_id, receipt_sha256=digest, last_fb0_ns=boot_stamp,
                              first_kms_ns=first_stamp, matched_pixels=800 * 480)
        app.initial_status_deadline = time.monotonic() - .01
        app.render()
        assert app.view == main.VIEWS['offline']
    else:
        assert app.view == main.BROWSE_VIEWS['home']
        assert app.screens[app.view].hero3d.frame == 0 and app.boot_reveal is None
        app.moon.state = {'online': True, 'webhooks': {'state': 'startup'}}
        app.render()
        assert app.view == main.VIEWS['offline']
    starting = shot('starting')
    assert not ImageChops.difference(starting.crop(STATUS), Image.open(PREVIEW / '01-starting.png').convert('RGB').crop(STATUS)).getbbox()
    app.initial_status_deadline = time.monotonic() - .01
    app.moon.state = {'online': False}
    app.moon.offline_since = time.monotonic() - 4
    app.render()
    connecting = shot('printer')
    assert not ImageChops.difference(connecting.crop(STATUS), Image.open(PREVIEW / '05-loading.png').convert('RGB').crop(STATUS)).getbbox()
    if scenario != 'cold':
        app.moon.offline_since -= 46
        app.render()
        shot('offline')
        assert len({row['hero_sha256'] for row in views.values()}) == 1, views
    else:
        assert views['first']['hero_sha256'] == views['starting']['hero_sha256'] == views['printer']['hero_sha256']
    app.moon.state = app.moon.last_online = verify.READY
    app.moon.offline_since = None
    app.render()
    assert app.view == main.BROWSE_VIEWS['home']
    after = shot('home')
    if scenario == 'cold':
        hero = app.screens[app.view].hero3d
        assert hero.boot_frozen
        if test_display:
            assert not hero.shows_display_status
            assert hero.display_status[0] == 'ready'
            views['home']['ready_face_hidden_during_handoff'] = True
        diff = ImageChops.difference(after, connecting)
        assert diff.getbbox() is None, ('Home first frame differs from waiting frame', diff.getbbox())
        start = time.monotonic()
        last = start
        while time.monotonic() < start + .34:
            now = time.monotonic()
            lv.tick_inc(max(1, round(1000 * (now - last))))
            last = now
            lv.timer_handler()
            time.sleep(.004)
        revealed = shot('revealed')
        assert ImageChops.difference(after, revealed).getbbox()
        if test_display:
            deadline = time.monotonic() + 1.6
            while not hero.shows_display_status and time.monotonic() < deadline:
                now = time.monotonic()
                lv.tick_inc(max(1, round(1000 * (now - last))))
                last = now
                lv.timer_handler()
                time.sleep(.004)
            assert hero.shows_display_status, 'the Ready face did not appear after the handoff'
            shot('live-face')
    return views


def supervisor_gate(base):
    script = (base / 'kobra-ui.sh').read_text()
    helpers = script[script.index('has_ipv4()'):script.index('pause_stock()')]
    gate = script[script.index("startup 'stock UI found'"):script.index('trap ', script.index("startup 'stock UI found'"))]
    prep = script[script.index('cold_takeover=1'):script.index('while true; do')]
    takeover = script[script.index('  if [ "$takeover" -eq 1 ]'):script.index("  startup 'launching main.py'")]
    mock = """
scenario=$1
slept=$2
ps() {
  echo '2 root 0 S /sbin/wpa_supplicant wlan0'
  echo '3 root 0 S /sbin/udhcpc wlan0'
}
ifconfig() {
  [ "$scenario" = warm ] && echo 'inet addr:192.0.2.5'
}
wpa_cli() {
  case "$3" in
    status)
      if [ "$scenario" = warm ]; then echo 'wpa_state=COMPLETED'
      else echo 'wpa_state=ASSOCIATING'; fi ;;
    list_networks)
      if [ "$scenario" = cold ] || [ -f "$slept" ]; then
        printf '0\tWorkshop\tany\t[CURRENT]\n'
      fi ;;
  esac
}
k3() { echo 42; }
awk() {
  case "$*" in
    *'/proc/42/status'*) [ "$scenario" = warm ] ;;
    *) command awk "$@" ;;
  esac
}
sleep() { touch "$slept"; }
startup() { :; }
start_boot_screen() { printf '%s' shown; }
"""
    report = {}
    cases = {'cold': ('connecting', True, False), 'provisioning': ('connecting', True, True),
             'warm': ('starting', False, False)}
    with tempfile.TemporaryDirectory(prefix='r5-wifi-') as directory:
        for scenario, (stage, splash, waited) in cases.items():
            slept = Path(directory) / scenario
            run = subprocess.run(
                ['sh', '-c', mock + helpers + gate + prep + takeover + '\nprintf ":%s" "$stage"\n',
                 'wifi-gate', scenario, slept], capture_output=True, text=True, check=True, timeout=3)
            assert run.stdout == ('shown' if splash else '') + ':' + stage, (scenario, run.stdout)
            assert slept.exists() == waited, scenario
            report[scenario] = dict(stage=stage, splash=splash, polled_and_slept=waited)
    return report



def main():
    base = Path(sys.argv[1]).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 3:
        with tempfile.TemporaryDirectory(prefix='r5-wait-') as directory:
            result = run(base, sys.argv[2], Path(directory))
        print('RESULT ' + json.dumps(result))
        return
    result = {}
    for scenario in ('cold', 'warm', 'warm-delayed'):
        child = subprocess.run([sys.executable, __file__, base, scenario], text=True, stdout=subprocess.PIPE)
        print(child.stdout, end='')
        child.check_returncode()
        result[scenario] = json.loads(next(line[7:] for line in child.stdout.splitlines()
                                           if line.startswith('RESULT ')))
    strips = {
        'cold': ('01-starting.png', '02-connecting-ssid.png', '04-offline.png', '03-connected.png',
                 'r5-wait/cold-first.png', 'r5-wait/cold-starting.png', 'r5-wait/cold-printer.png',
                 'r5-wait/cold-home.png', 'r5-wait/cold-revealed.png'),
        'warm': ('r5-wait/warm-first.png', 'r5-wait/warm-starting.png', 'r5-wait/warm-printer.png',
                 'r5-wait/warm-offline.png', 'r5-wait/warm-home.png'),
    }
    for scenario, frames in strips.items():
        width, height = 400, 240
        strip = Image.new('RGB', (width * 3, height * ((len(frames) + 2) // 3)))
        for index, name in enumerate(frames):
            with Image.open(PREVIEW / name) as frame:
                strip.paste(frame.resize((width, height), Image.Resampling.LANCZOS),
                            (index % 3 * width, index // 3 * height))
        strip.save(OUT / f'{scenario}-strip.png')
    (OUT / 'results.json').write_text(json.dumps({'base_main': hashlib.sha256((base / 'main.py').read_bytes()).hexdigest(),
                                               'hero_index_sha256': hashlib.sha256((HERE / 'assets/hero.index').read_bytes()).hexdigest(),
                                               'supervisor': supervisor_gate(base),
                                               'replays': result}, indent=2) + '\n')


if __name__ == '__main__':
    main()
