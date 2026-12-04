#!/usr/bin/env python3
"""Compare the native player's last framebuffer with the first host LVGL scanout."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

from screens import Clock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECKS = runpy.run_path(str(HERE / 'check-growth-deadline.py'))


def freeze_player(binary, assets, work, case):
    from boot_handoff import BootFrame
    from waiting_art import STATUS_BYTES, STATUS_H, STATUS_W, STATUS_X, STATUS_Y, TITLE_BASELINE

    stage, receipt, fb = (work / name for name in ('stage', 'handoff', 'player-fb'))
    trace = work / 'trace'
    trace.touch()
    fb.write_bytes(bytes(800 * 480 * 4))
    stage.write_text('connecting\nWorkshop 147\n' if case == 'ready' else 'loading\n')
    os.environ.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(receipt))
    env = {**os.environ, 'BOOT_TEST_FB': str(fb), 'BOOT_TEST_IPV4': str(work / 'no-ipv4'),
           'KOBRA_BOOT_TRACE': str(trace)}
    env.pop('BOOT_TEST_NO_VSYNC', None)
    command = [binary, '--stage', stage, '--handoff', receipt, '--assets', assets]
    with subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL) as player:
        try:
            # Match a title row to ensure the player has left its starting plate.
            slot = 1 if case == 'ready' else 4  # connecting or loading in status.raw
            stride = STATUS_W * 4
            y = STATUS_H - TITLE_BASELINE + 4
            plate_row = slot * STATUS_BYTES + y * stride
            title = (assets / 'status.raw').read_bytes()[plate_row:plate_row + stride]
            assert any(title[::4]), 'selected title row is blank'
            scanout_row = ((480 - STATUS_Y - STATUS_H + y) * 800 + 800 - STATUS_X - STATUS_W) * 4
            deadline = time.monotonic() + 3
            while not trace.stat().st_size or fb.read_bytes()[scanout_row:scanout_row + stride] != title:
                assert player.poll() is None and time.monotonic() < deadline, 'native plate did not appear'
                time.sleep(.01)
            frame = BootFrame.claim()
            assert frame is not None and frame.status is not None, 'missing native handoff receipt'
            assert frame.index > 0, 'player did not advance before handoff'
            if case == 'ready':
                status = frame.status.read_bytes()
                assert any(status[56 * stride::4]), 'handoff plate did not include the Wi-Fi SSID'
            assert player.wait(timeout=3) == 0
        finally:
            if player.poll() is None:
                player.terminate()
    return frame, fb.read_bytes()


def check(base, work, binary, case):
    for key in tuple(os.environ):
        if key.startswith('KOBRA_BOOT_') or key == 'KOBRA_SPLASH_SHOWN':
            del os.environ[key]
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                      KOBRA_ADAPTIVE_RAM='0', KOBRA_PRINTMODE='0', KOBRA_ICON_FMT='A8',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1')
    app_dir = work / 'app'
    app_dir.mkdir()
    CHECKS['stage_app'](app_dir, base)
    sys.path.insert(0, str(app_dir))
    receipt, native = freeze_player(binary, base / 'boot-assets', work, case)
    clock = Clock()
    time.time, time.monotonic = clock.wall, clock.monotonic
    time.monotonic_ns = lambda: receipt.monotonic_ns + 1 + clock.ms * 1_000_000
    main, moon, lv = CHECKS['host_lvgl'](app_dir)
    from ui_priority import Foreground
    main.ICONS = str(app_dir / 'assets/lucide-sub.ttf')
    Foreground.set_nice = lambda *_: None

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.state = (CHECKS['READY'] if case == 'ready' else
                          {'online': True, 'webhooks': {'state': 'startup'}})

        def quiet(self, *_):
            pass

        _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

    def pointer(app):
        device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
        device.set_display(app.disp)
        return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

    main.Moon = FixtureMoon
    main.App.create_pointer = pointer
    CHECKS['fake_kms'](work, native)
    import kms_display
    frames = []
    queue = kms_display.Display.queue

    def record_queue(self, fb_id):
        queue(self, fb_id)
        frames.append(self.pending)

    kms_display.Display.queue = record_queue
    app = main.App()
    assert app.view == (main.BROWSE_VIEWS['home'] if case == 'ready' else main.BOOT_VIEW)
    assert app.first_frame_rendered and frames, 'no first LVGL scanout'
    assert frames[0] == native, f'{case}: first LVGL frame differs from the native framebuffer'
    log = (app_dir / 'app.log').read_text()
    assert 'Traceback' not in log and f'boot handoff frame={receipt.index} digest={receipt.digest}' in log
    app.display_pipeline.close()
    print(f'{case}: {len(native):,} framebuffer bytes match at hero frame {receipt.index}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=ROOT / 'app')
    parser.add_argument('--case', choices=('waiting', 'ready'))
    parser.add_argument('--player', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='kobra-boot-handoff-') as directory:
        work = Path(directory)
        if args.case:
            check(args.app.resolve(), work, args.player, args.case)
        else:
            binary = work / 'boot-player'
            subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-DBOOT_TEST',
                            ROOT / 'native/boot_player/boot-player.c', '-o', binary], check=True)
            for case in ('waiting', 'ready'):
                subprocess.run([sys.executable, '-B', __file__, '--app', args.app,
                                '--case', case, '--player', binary], check=True)
