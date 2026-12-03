#!/usr/bin/env python3
"""Exercise the real host LVGL app from boot player readback into Home."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = Path('/mnt/c/Users/<user>/kobra-s1')
HOST = ROOT / 'scratch/design/host'
DESIGN = ROOT / 'scratch/design3d'
OUT = HERE / 'preview'
HERO = (104, 52, 440, 480)
RAIL = (0, 0, 104, 480)
READY = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
         'extruder': {'temperature': 23}, 'heater_bed': {'temperature': 41}}


def checked_patch(app, name):
    with (HERE / name).open() as source:
        subprocess.run(['patch', '--batch', '--forward', '--fuzz=0', '-p1'], stdin=source, cwd=app, check=True)


def setup(path, frozen_assets=False):
    for name in ('main.py', 'moon.py', 'hero3d.py', 'hero_tint.py', 'thumbs_lv.py', 'thumbs.py'):
        source = DESIGN / ('integrated' if name in ('main.py', 'moon.py') else 'proto') / name
        shutil.copyfile(source, path / name)
    shutil.copyfile(ROOT / 'scratch/integ/app/ui_motion.py', path / 'ui_motion.py')
    (path / 'assets').symlink_to(ROOT / 'scratch/design/app/assets', target_is_directory=True)
    (path / 'fonts').symlink_to(ROOT / 'project/app/fonts', target_is_directory=True)
    (path / 'boot-assets').symlink_to(HERE / 'assets', target_is_directory=True)
    checked_patch(path, 'PATCH-HOST-PROTO.diff')
    for module in ('hero3d.py', 'hero_tint.py', 'hero_layout.py'):
        shutil.copyfile(Path('/mnt/c/Users/<user>/kobra-s1/scratch/design3d/integ3d/home') / module, path / module)
    shutil.copyfile(HERE / 'widget_lifecycle.py', path / 'widget_lifecycle.py')
    shutil.copyfile(DESIGN / 'integrated' / 'ace_widget.py', path / 'ace_widget.py')
    entry = path / 'main.py'
    source = entry.read_text().replace(
        'self.hero_can_animate, self.guard, is_printing=self.printing)',
        'self.hero_can_animate, self.guard, is_printing=self.printing, '
        'widget_event=widget_event, delete_widgets=delete_widgets)')
    source += '\nfrom widget_lifecycle import widget_event, delete_widgets\n'
    entry.write_text(source.replace("'/tmp/kobra-ui.log'", repr(str(path / 'app.log'))))
    _, frame_count, _, pack_id = (HERE / 'assets/hero.index').read_text().splitlines()[0].split()
    count = int(frame_count)
    published = ROOT / 'project/model3d/device/kobra_printer'
    published_manifest = published / 'manifest.json'
    published_id = (json.loads(published_manifest.read_text()).get('pack_id')
                    if published_manifest.is_file() else None)
    pack = path / 'hero' / 'kobra_printer'
    if pack_id == published_id:
        pack.parent.mkdir()
        pack.symlink_to(published, target_is_directory=True)
    elif frozen_assets:
        # Keep this fixture tied to the exact assets under test while source renders are rebuilt.
        images = []
        with (HERE / 'assets/hero.raw').open('rb') as handle:
            for index in range(count):
                raw = handle.read(336 * 428 * 4)
                image = Image.frombytes('RGBA', (336, 428), raw, 'raw', 'BGRA')
                logical = image.transpose(Image.Transpose.ROTATE_180).tobytes('raw', 'BGRA')
                frame = zlib.compress(logical)
                name = f'f{index:03d}.z'
                row = {'index': index, 'bytes': {}}
                for variant in ('light_off', 'light_on'):
                    dest = pack / variant / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(frame)
                    row[variant] = f'{variant}/{name}'
                    row['bytes'][variant] = len(frame)
                images.append(row)
        manifest = dict(width=336, height=428, frame_count=count, step_deg=360 / count,
                        format='xrgb8888-zlib', frames=images)
    else:
        source = ROOT / 'project/model3d/device/kobra_printer_master'
        subprocess.run(['/usr/bin/python3', DESIGN / 'tools/pack_frames.py', source, pack,
                        '--frames', ','.join(map(str, range(count)))], check=True)
        manifest = json.loads((pack / 'manifest.json').read_text())
        # The withheld angles are outside this host fixture.
        manifest.update(frame_count=count, step_deg=360 / count)
    if not pack.is_symlink():
        (pack / 'manifest.json').write_text(json.dumps(manifest))
    index, pack_id, digest = (OUT / '06-frame.txt').read_text().split()
    handoff = path / 'handoff'
    shutil.copyfile(OUT / '06-status.lvraw', path / 'handoff.status')
    handoff.write_text(f'v1 {index} {time.monotonic_ns()} {pack_id} {digest}\n')
    os.environ.update(KOBRA_BOOT_STAGE=str(path / 'stage'), KOBRA_BOOT_HANDOFF=str(handoff),
                      KOBRA_HERO_TINT_WORKER='0', KOBRA_CACHE=str(path / 'cache'))


def capture(path):
    sys.argv = ['sim.py', '/dev/null', str(OUT), str(path)]
    helpers = {}
    renderer = (HOST / 'sim.py').read_text().split('\napp = M.App()\n', 1)[0]
    exec(compile(renderer, str(HOST / 'sim.py'), 'exec'), helpers)
    main, moon, lv = (helpers[name] for name in ('M', 'moon', 'lv'))
    main.HERE = str(path)
    moon.GCODES = str(path)

    class FixtureMoon(moon.Moon):
        def _poll_loop(self):
            pass

        def _job_loop(self, _queue):
            pass

        def _meta_loop(self):
            pass

    main.Moon = FixtureMoon
    received = (OUT / '06-player-handoff.png')
    reference = Image.open(received).convert('RGB')
    mode = os.environ.get('BOOT_CAPTURE_MODE', 'normal')
    if mode == 'direct':
        class ReadyMoon(FixtureMoon):
            def __init__(self):
                super().__init__()
                self.state = READY
        main.Moon = ReadyMoon
    app = main.App()
    last = time.monotonic()

    def frame(name):
        helpers['C'].lv_refr_now(lv.ffi.NULL)
        fb = bytes(lv.ffi.buffer(helpers['FB']))
        rendered = Image.frombytes('RGB', (800, 480), fb, 'raw', 'BGRX')
        rendered.save(OUT / (name + '.png'))
        return rendered

    def advance(seconds):
        nonlocal last
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            now = time.monotonic()
            milliseconds = int((now - last) * 1000)
            lv.tick_inc(milliseconds)
            last += milliseconds / 1000
            lv.timer_handler()
            time.sleep(.009)

    if mode != 'direct':
        bridge = frame('07-app-loading')
        assert app.view == ('boot_handoff', 'boot_handoff'), app.view
        assert not ImageChops.difference(reference, bridge).getbbox(), 'boot to LVGL bridge changed pixels'
        app.moon.state = READY
        app.render()
    first = frame('08-home-first-' + mode)
    assert app.view == ('browse', 'home'), app.view
    assert not ImageChops.difference(reference, first).getbbox(), 'first Home frame changed boot pixels'
    advance(.06)
    fading = frame('08b-status-fading-' + mode)
    assert not ImageChops.difference(reference.crop(HERO), fading.crop(HERO)).getbbox()
    advance(.10)
    middle = frame('09-home-fading-' + mode)
    assert not ImageChops.difference(reference.crop(HERO), middle.crop(HERO)).getbbox(), 'hero shifted during fade'
    assert middle.crop(RAIL).getbbox(), 'rail did not fade in'
    advance(.16)
    home = frame('10-home-ready-' + mode)
    assert not ImageChops.difference(reference.crop(HERO), home.crop(HERO)).getbbox(), 'hero shifted at fade end'
    assert home.crop(RAIL).getbbox()
    original = int((OUT / '06-frame.txt').read_text().split()[0])
    seen = []
    for _ in range(50):
        advance(.012)
        index = app.hero3d.frame
        if index != original and (not seen or index != seen[-1]):
            seen.append(index)
    assert seen == [(original + offset) % app.hero3d.assets.count for offset in (1, 2, 3)], seen
    assert not app.hero3d.boot_frozen
    print('LVGL handoff matched all 384,000 RGB pixels. Home faded in and rotation resumed.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='boot-lvgl-', dir=HERE) as directory:
        path = Path(directory)
        setup(path)
        capture(path)
