#!/usr/bin/env python3
"""Smoke test the READY activation seam with the real hero and host LVGL."""
import hashlib
import json
import mmap
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

from PIL import Image, ImageChops

HERE = Path('/mnt/c/Users/<user>/kobra-s1/scratch/perf/bootscreen')
ROOT = HERE.parents[2]
HOST = ROOT / 'scratch/design/host'
DESIGN = ROOT / 'scratch/design3d'
OUT = Path('/mnt/c/Users/<user>/kobra-s1/scratch/design3d/integ3d/home/checks/boot-team/63aed96f/preview')
READY = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
         'extruder': {'temperature': 23}, 'heater_bed': {'temperature': 41}}


def fake_kms(path, physical_boot):
    """Use actual DisplayPipeline and Scanout, with a fixture for libdrm and /dev/fb0."""
    import fbdev_180
    import kms_display

    sysfs = path / 'fb-sysfs'
    sysfs.mkdir()
    for key, value in {'virtual_size': '800,480', 'stride': '3200', 'pan': '0,0'}.items():
        (sysfs / key).write_text(value)
    device_path = path / 'fb0'
    device_path.write_bytes(physical_boot)
    fbdev_180.Path = lambda _name: sysfs
    fbdev_180.open = lambda _device, *args, **kwargs: device_path.open(*args, **kwargs)
    kms_display.available_kib = lambda: 100_000
    kms_display.cma_released_kib = lambda: 0
    calls, pages, scanned = [], {}, []

    class Device:
        def __init__(self):
            stage = os.environ.get('KOBRA_BOOT_STAGE')
            if stage:
                assert Path(stage).read_text() == 'handoff\n', 'app took KMS before acquiring boot ownership'
            assert device_path.read_bytes() == physical_boot, 'fb0 changed before KMS initialized'
            self.fd = os.open(os.devnull, os.O_RDONLY)
            self.library = SimpleNamespace(drmModeRmFB=lambda _fd, _id: 0)
            calls.append('open')

        def create_buffer(self):
            key = len(pages) + 1
            page = mmap.mmap(-1, len(physical_boot))
            pages[key] = page
            return key, key, 3200, page

        def remember_console(self):
            assert len(pages) == 2
            assert device_path.read_bytes() == physical_boot, 'fb0 changed during KMS page allocation'
            calls.append('console saved')

        def queue(self, fb_id):
            if not scanned:
                assert device_path.read_bytes() == physical_boot, 'fb0 changed before the first KMS flip'
            self.flip_deadline = time.monotonic() + .5
            self.pending = pages[fb_id][:]

        def wait(self):
            if not scanned:
                assert device_path.read_bytes() == physical_boot, 'fb0 changed before first flip completion'
            stamp = time.monotonic_ns()
            scanned.append((stamp, self.pending))
            return stamp

        def restore(self):
            pass

    kms_display.Display = Device
    return calls, scanned, device_path


ARCHIVE = ROOT / 'scratch/integ/sprint-stack'
BASE = Path(os.environ['UX2_APP'])
ORDERED = BASE
MAIN_SHA = 'e004523d6439b5fbf0c799440416ba8415ab6dc543a064556b81bf25967346fa'
OUTPUT = Path(os.environ['UX2_BOOT_OUT'])
SCENARIOS = ('cold', 'cold-ready', 'warm-ready', 'warm-delayed', 'cancel', 'reveal-error', 'root-delete', 'missing-hero', 'bad-receipt')


def setup(path, base):
    scenario = sys.argv[1] if len(sys.argv) > 1 else None
    for item in base.iterdir():
        if item.name not in ('main.py', 'fonts') and not (scenario == 'missing-hero' and item.name == 'hero'):
            (path / item.name).symlink_to(item)
    (path / 'fonts').symlink_to('/home/z/design-host/run/fonts')
    text = (base / 'main.py').read_text()
    (path / 'main.py').write_text(text.replace("'/tmp/kobra-ui.log'", repr(str(path / 'app.log'))))


def run(path, scenario, base):
    setup(path, base)
    for key in tuple(os.environ):
        if key.startswith('KOBRA_BOOT_') or key == 'KOBRA_SPLASH_SHOWN':
            del os.environ[key]
    os.environ.update(KOBRA_HERO_TINT_WORKER='0', KOBRA_PRINTMODE='0', KOBRA_ADAPTIVE_RAM='0', KOBRA_CACHE=str(path / 'cache'))
    sys.argv = ['sim.py', '/dev/null', str(path), str(path)]
    helpers = {}
    renderer = (HOST / 'sim.py').read_text().split('\napp = M.App()\n', 1)[0]
    exec(compile(renderer, str(HOST / 'sim.py'), 'exec'), helpers)
    main, moon, lv = (helpers[name] for name in ('M', 'moon', 'lv'))
    main.HERE = str(path)
    main.ICONS = str(path / 'assets/lucide-sub.ttf')
    moon.GCODES = str(path)
    warm = scenario.startswith('warm-')

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            if scenario in ('warm-ready', 'cold-ready'):
                self.state = self.last_online = READY

        def _subscribe(self):
            pass

        _initial_status = _subscribe

        _refresh_loop = _subscribe

        def _job_loop(self, _queue):
            pass

        _meta_loop = _subscribe

    main.Moon = FixtureMoon

    def create_pointer(app):
        indev = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
        indev.set_display(app.disp)
        return SimpleNamespace(indev=indev, reports=SimpleNamespace(queue=[]))

    main.App.create_pointer = create_pointer
    nice_calls = []
    if base == ORDERED:
        update_priority = main.App.update_priority
        first_frame = main.UiPriority.first_frame

        def track_update(app, **kwargs):
            nice_calls.append('update')
            return update_priority(app, **kwargs)

        def track_first(priority):
            nice_calls.append('first_frame')
            return first_frame(priority)

        main.App.update_priority = track_update
        main.UiPriority.first_frame = track_first

    main.App.hero3d = property(lambda self: getattr(self.screens.get(main.BROWSE_VIEWS['home']), 'hero3d', None))

    reference = Image.open(OUT / '06-player-handoff.png').convert('RGB')
    physical_boot = reference.transpose(Image.Transpose.ROTATE_180).convert('RGBA').tobytes('raw', 'BGRA')
    calls, scanned, console = fake_kms(path, physical_boot)
    index, pack_id, digest = (OUT / '06-frame.txt').read_text().split()
    boot_stamp = time.monotonic_ns()
    if not warm:
        stage, receipt = path / 'stage', path / 'handoff'
        os.environ.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(receipt))
        stage.write_text('loading\n')
        shutil.copyfile(OUT / '06-status.lvraw', path / 'handoff.status')
        receipt.write_text(f'v1 {index} {boot_stamp} {pack_id} {digest if scenario != "bad-receipt" else "0" * 64}\n')

    app = main.App()
    assert calls == ['open', 'console saved'] and scanned
    assert app.first_frame_rendered
    if base == ORDERED:
        assert nice_calls.count('first_frame') == 1 and nice_calls.index('update') < nice_calls.index('first_frame'), nice_calls
    views = [app.view[1]]

    def framebuffer():
        helpers['C'].lv_refr_now(lv.ffi.NULL)
        app.display_pipeline.present(wait_all=True)
        _, physical = scanned[-1]
        return Image.frombytes('RGB', (800, 480), physical, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)

    def assert_reference(image):
        assert not ImageChops.difference(reference, image).getbbox()

    def assert_released(reveal):
        assert reveal.buffer is reveal.fade_root is reveal.fade_motion is reveal.fade_status is None
        assert not reveal.fade_widgets and reveal.bridge_status is reveal.bridge_image is None
        assert reveal.hero is None
        if getattr(app, 'hero3d', None):
            assert not app.hero3d.boot_frozen
        # Call the real capture guard with a sentinel as its downstream consumer.
        calls = []
        app.snapshots = SimpleNamespace(capture_one=lambda *args: calls.append(args))
        app.capture_idle_snapshot(time.monotonic())
        assert len(calls) == 1, 'Instant-nav capture stays gated after reveal cleanup'
        app.snapshots = None

    def pump(seconds):
        end = time.monotonic() + seconds
        last = time.monotonic()
        while time.monotonic() < end:
            now = time.monotonic()
            lv.tick_inc(max(1, round((now - last) * 1000)))
            last = now
            lv.timer_handler()
            time.sleep(.004)

    detail = {'first_kms_scanout_ns': scanned[0][0], 'views': views, 'nice_calls': nice_calls[:3]}
    if warm:
        assert app.view == main.BROWSE_VIEWS['home'] and app.boot_reveal is None
        prefix = scenario if base == ORDERED else f'{scenario}-bare'
        framebuffer().save(OUTPUT / f'{prefix}-home.png')
        if scenario == 'warm-delayed':
            app.initial_status_deadline = time.monotonic() - .001
            app.render()
            assert app.view == main.VIEWS['offline']
            views.append(app.view[1])
            app.moon.state = app.moon.last_online = READY
            app.render()
            assert app.view == main.BROWSE_VIEWS['home']
            views.append(app.view[1])
        return detail

    if scenario == 'bad-receipt':
        assert app.view == main.BROWSE_VIEWS['home'], app.view
        assert_released(app.boot_reveal)
        return detail

    initial_view = main.BROWSE_VIEWS['home'] if scenario == 'cold-ready' else main.BOOT_VIEW
    assert app.view == initial_view, app.view
    first_stamp, first_scanout = scanned[0]
    first_image = Image.frombytes('RGB', (800, 480), first_scanout, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)
    assert_reference(first_image)
    assert first_stamp > boot_stamp
    expected_marker = f'boot handoff frame={index} digest={digest} last_fb0_ns={boot_stamp} first_kms_ns={first_stamp}'
    assert expected_marker in (path / 'app.log').read_text()
    app.capture_idle_snapshot(time.monotonic())
    assert app.snapshots is None
    if scenario != 'cold-ready':
        app.moon.state = app.moon.last_online = READY
        app.render()
        views.append(app.view[1])
    assert app.view == main.BROWSE_VIEWS['home'] and main.BOOT_VIEW not in app.screens
    reveal = app.boot_reveal
    detail.update(frame=int(index), digest=digest, last_fb0_monotonic_ns=boot_stamp,
                  first_kms_equal_pixels=800 * 480)
    if scenario == 'missing-hero':
        assert_released(reveal)
        return detail
    first_home = framebuffer()
    first_home.save(OUTPUT / (scenario + '-actual-home.png'))
    assert not (difference := ImageChops.difference(first_home,reference).getbbox()), difference
    assert app.hero3d.frame == int(index) and app.hero3d.boot_frozen
    detail['first_home_equal_pixels'] = 800 * 480
    if scenario in ('cold', 'cold-ready'):
        prefix = scenario if base == ORDERED else 'cold-bare'
        first_image.save(OUTPUT / f'{prefix}-first-kms.png')
        first_home.save(OUTPUT / f'{prefix}-first-home.png')
        hero = app.hero3d
        present = hero._present
        presented = []

        def track_frame(*args, **kwargs):
            before = hero.frame
            result = present(*args, **kwargs)
            if hero.frame != before:
                presented.append(hero.frame)
            return result

        hero._present = track_frame
        pump(.95)
        assert presented == [int(index) + offset for offset in (1, 2, 3)], presented
        detail['continued_frames'] = presented
        framebuffer().save(OUTPUT / f'{prefix}-revealed-home.png')
    elif scenario == 'cancel':
        pump(.14)
        assert app.hero3d.boot_frozen and reveal.fade_status is not None
        mid_fade = framebuffer()
        changed = ImageChops.difference(reference, mid_fade)
        assert changed.getbbox() and not changed.crop((104, 52, 440, 480)).getbbox()
        prefix = 'cancel' if base == ORDERED else 'cancel-bare'
        mid_fade.save(OUTPUT / f'{prefix}-mid-reveal.png')
        app.render(main.BROWSE_VIEWS['settings'])
        views.append(app.view[1])
        assert app.view == main.BROWSE_VIEWS['settings']
        framebuffer().save(OUTPUT / f'{prefix}-settings.png')
    elif scenario == 'root-delete':
        old = app.scr
        status = reveal.fade_status
        lv.screen_load(lv.obj(None))
        main.delete_widgets(old)
        assert status._pointer not in main.MOTION.bound
    else:
        def fault(*_args):
            raise RuntimeError('injected opacity failure')

        reveal.fade_status.set_style_image_opa = fault
        pump(.10)
        assert 'injected opacity failure' in (path / 'app.log').read_text()
    assert_released(reveal)
    detail['hero_released_and_snapshot_capture_ungated'] = True
    return detail


def check_supervisor():
    with tempfile.TemporaryDirectory(prefix='boot-supervisor-') as directory:
        app_path = Path(directory)
        setup(app_path, ORDERED)
        source = (app_path / 'kobra-ui.sh').read_text()
    lookup = source[source.index('stock_paused()'):source.index('pause_stock()')]
    before_loop = source[source.index('cold_takeover=1'):source.index('while true; do')]
    launch = source[source.index('  if [ "$takeover" -eq 1 ]'):source.index("  startup 'launching main.py'")]
    stubs = """
k3() { printf '%s\n' 42; }
awk() { [ "$stock_state" = T ]; }
startup() { :; }
start_boot_screen() { printf '%s' splash; }
stock_state=$1
stage=$2
UI_NICE_START=10
"""
    cases = {'cold-ready': ('S', 'starting', True), 'cold-connecting': ('S', 'connecting', True),
             'warm-ready': ('T', 'starting', False), 'warm-connecting': ('T', 'connecting', True)}
    proof = {}
    for case, (state, stage, wanted) in cases.items():
        replay = subprocess.run(['sh', '-c', stubs + lookup + before_loop + launch, 'boot-gate', state, stage],
                                capture_output=True, text=True, check=True)
        shown = replay.stdout == 'splash'
        assert shown == wanted, (case, replay.stdout)
        proof[case] = shown
    return proof


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1:
        scenario = sys.argv[1]
        base = BASE if '--bare' in sys.argv[2:] else ORDERED
        with tempfile.TemporaryDirectory(prefix='boot-rebase-') as directory:
            result = run(Path(directory), scenario, base)
        print('REPLAY ' + json.dumps(result))
        return
    def replay(scenarios, *options):
        results = {}
        for scenario in scenarios:
            proc = subprocess.run([sys.executable, __file__, scenario, *options], text=True, stdout=subprocess.PIPE)
            if proc.returncode:
                print(proc.stdout, end='')
            proc.check_returncode()
            results[scenario] = json.loads(next(line[7:] for line in proc.stdout.splitlines()
                                                if line.startswith('REPLAY ')))
            print(scenario, results[scenario], flush=True)
        return results

    document = {'archive_main_sha256': MAIN_SHA,
                'nice_archive_main_sha256': hashlib.sha256((ORDERED / 'main.py').read_bytes()).hexdigest(),
                'supervisor_starts_boot_screen': check_supervisor(),
                'scenarios': replay(SCENARIOS),
                'bare_archive_scenarios': replay(('cold', 'warm-ready', 'cancel'), '--bare')}
    (OUTPUT / 'results.json').write_text(json.dumps(document, indent=2) + '\n')


if __name__ == '__main__':
    main()
