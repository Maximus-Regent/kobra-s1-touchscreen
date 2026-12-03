#!/usr/bin/env python3
"""Read back the ARM player's file-backed framebuffer through every stage."""
import hashlib
from pathlib import Path
import os
import subprocess
import tempfile
import time

from PIL import Image, ImageChops

from boot_handoff import BootFrame

HERE = Path(__file__).resolve().parent
OUT = HERE / 'preview'
ASSETS = HERE / 'assets'
SCREEN = (800, 480)
HERO = (104, 52, 440, 480)
PLATE = (440, 176, 784, 304)


def image(data):
    return Image.frombytes('RGB', SCREEN, data, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)


def publish(path, value):
    pending = path.with_suffix('.new')
    pending.write_text(value)
    pending.replace(path)


def wait_pixels(fb, box, expected, seconds=1.5):
    deadline = time.monotonic() + seconds
    target = expected.crop(box)
    while time.monotonic() < deadline:
        actual = image(fb.read_bytes())
        if not ImageChops.difference(actual.crop(box), target).getbbox():
            return actual
        time.sleep(.035)
    raise AssertionError(f'framebuffer did not reach expected pixels in {box}')


def main():
    with tempfile.TemporaryDirectory(prefix='bootscreen-') as directory:
        tmp = Path(directory)
        test = tmp / 'boot-player-test'
        subprocess.run(['arm-linux-gnueabihf-gcc', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-static', '-mcpu=cortex-a7', '-DBOOT_TEST', str(HERE / 'boot-player.c'), '-o', test],
                       check=True)
        fb, stage, receipt = (tmp / name for name in ('fb', 'stage', 'handoff'))
        command = ['qemu-arm', test, '--stage', stage, '--handoff', receipt, '--assets', ASSETS]
        fb.write_bytes(bytes(SCREEN[0] * SCREEN[1] * 4))
        wifi_ready = tmp / 'wifi-ready'
        environment = {**os.environ, 'BOOT_TEST_FB': str(fb), 'BOOT_TEST_IPV4': str(wifi_ready)}
        publish(stage, 'handoff\n')
        subprocess.run(command, env=environment, check=True)
        assert not any(fb.read_bytes()), 'late started player wrote after terminal request'
        publish(stage, 'starting\n')
        with subprocess.Popen(command, env=environment, stdout=subprocess.PIPE, text=True) as player:
            try:
                marker = player.stdout.readline().strip()
                assert marker.startswith('[startup uptime=') and marker.endswith('] boot player first frame written'), marker
                stages = (
                    ('starting', 'starting', 1), ('connecting', 'connecting\nWorkshop Network', 2),
                    ('connected', 'connected', 3), ('offline', 'offline', 4), ('loading', 'loading', 5),
                )
                new_hero = None
                for name, state, index in stages:
                    publish(stage, state + '\n')
                    time.sleep(.22)
                    frame = image(fb.read_bytes())
                    expected = Image.open(OUT / f'{index:02d}-{name}.png').convert('RGB')
                    compare = (480, 196, 784, 229)  # headings, excluding the pulsing glyph
                    assert not ImageChops.difference(frame.crop(compare), expected.crop(compare)).getbbox(), name
                    if name == 'starting':
                        new_hero = frame.crop(HERO)
                    if name == 'connected':
                        assert ImageChops.difference(frame.crop(HERO), new_hero).getbbox()
                    if name == 'connected':
                        expected_loading = Image.open(OUT / '05-loading.png').convert('RGB')
                        wait_pixels(fb, PLATE, expected_loading)
                    if name == 'connecting':
                        assert frame.crop((488, 232, 768, 256)).getbbox(), 'SSID glyphs were not painted'
                        frame.save(OUT / '02-connecting-ssid.png')
                publish(stage, 'connecting\nWorkshop Network\n')
                time.sleep(.22)
                os.environ['KOBRA_BOOT_STAGE'] = str(stage)
                os.environ['KOBRA_BOOT_HANDOFF'] = str(receipt)
                claimed = BootFrame.claim()
                assert claimed is not None, 'the app did not receive the player frame'
                player.wait(timeout=2)
                assert player.returncode == 0
                version, index, timestamp, pack, digest = receipt.read_text().split()
                frozen = fb.read_bytes()
                rendered = image(frozen)
                assert version == 'v1' and pack and 0 <= time.monotonic_ns() - int(timestamp) < 3_000_000_000
                assert (claimed.index, claimed.digest) == (int(index), digest)
                assert digest == hashlib.sha256(rendered.crop(HERO).convert('RGBA').tobytes('raw', 'BGRA')).hexdigest()
                assert digest == (ASSETS / 'hero.index').read_text().splitlines()[int(index) + 1]
                assert claimed.status is not None
                assert claimed.status.read_bytes() == rendered.crop(PLATE).convert('RGBA').tobytes('raw', 'BGRA')
                assert rendered.crop((488, 232, 768, 256)).getbbox(), 'handoff dropped the SSID'
                (OUT / '06-status.lvraw').write_bytes(claimed.status.read_bytes())
                time.sleep(.17)
                assert fb.read_bytes() == frozen
                rendered.save(OUT / '06-player-handoff.png')
                (OUT / '06-frame.txt').write_text(f'{index} {pack} {digest}\n')
            finally:
                if player.poll() is None:
                    player.terminate()
        publish(stage, 'connecting\nWorkshop Network\n')
        with subprocess.Popen(command, env=environment, stdout=subprocess.PIPE, text=True) as player:
            try:
                assert player.stdout.readline().strip().endswith('] boot player first frame written')
                wait_pixels(fb, (480, 196, 784, 229), Image.open(OUT / '02-connecting.png').convert('RGB'))
                wifi_ready.touch()
                wait_pixels(fb, PLATE, Image.open(OUT / '03-connected.png').convert('RGB'))
                wait_pixels(fb, PLATE, expected_loading)
            finally:
                player.terminate()
                player.wait(timeout=2)
                wifi_ready.unlink()
                frozen = fb.read_bytes()
        # A missing frame bundle must fail without touching the framebuffer.
        publish(stage, 'starting\n')
        failed = subprocess.run(command[:-1] + [tmp], env=environment, check=False, capture_output=True)
        assert failed.returncode == 1 and fb.read_bytes() == frozen
        with subprocess.Popen(command, env=environment, stdout=subprocess.PIPE, text=True) as player:
            try:
                assert player.stdout.readline().strip().endswith('] boot player first frame written')
                player.terminate()
                player.wait(timeout=2)
                assert player.returncode == 0
            finally:
                if player.poll() is None:
                    player.kill()
        fb.write_bytes(bytes(SCREEN[0] * SCREEN[1] * 4 * 2))
        publish(stage, 'connecting\nWorkshop Network\n')
        with subprocess.Popen(command, env=environment, stdout=subprocess.PIPE, text=True) as player:
            try:
                assert player.stdout.readline().strip().endswith('] boot player first frame written')
                time.sleep(.21)
                claimed = BootFrame.claim()
                player.wait(timeout=2)
                page = fb.read_bytes()[:SCREEN[0] * SCREEN[1] * 4]
                assert claimed.digest == hashlib.sha256(
                    image(page).crop(HERO).convert('RGBA').tobytes('raw', 'BGRA')).hexdigest()
                assert claimed.status.read_bytes() == image(page).crop(PLATE).convert('RGBA').tobytes('raw', 'BGRA')
            finally:
                if player.poll() is None:
                    player.terminate()

        publish(stage, 'starting\n')
        fb.write_bytes(bytes(SCREEN[0] * SCREEN[1] * 4))
        with subprocess.Popen(command, env={**environment, 'BOOT_TEST_NO_VSYNC': '1'},
                              stdout=subprocess.PIPE, text=True) as player:
            try:
                assert player.stdout.readline().strip().endswith('] boot player first frame written')
                time.sleep(.21)
                claimed = BootFrame.claim()
                player.wait(timeout=2)
                assert claimed.index == 0 and fb.read_bytes() == (ASSETS / 'startup.raw').read_bytes()
            finally:
                if player.poll() is None:
                    player.terminate()
        print('ARM/QEMU passed single-page, two-page, static fallback and exact status handoff checks')


if __name__ == '__main__':
    main()
