#!/usr/bin/env python3
"""Refresh the README's host screen captures and their exact 4× copies."""

import argparse
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

from PIL import Image

from screens import ROOT, SIZE, run_render


PUBLISHED = ROOT / 'docs/media/screens'
CASES = {
    'home': 'home-ready-light-on',
    'filament': 'filament-loaded',
    'files': 'files-many-pages',
    'print': 'print-printing',
    'controls': 'controls-temperature',
    'slot-picker': 'start-slot-picker',
    'paused-runout': 'print-runout',
    'settings': 'settings',
    'offline': 'home-offline',
    'error-card': 'dialog-command-error',
}


def capture_wifi(output):
    build = output.parent
    binary, framebuffer, stage, handoff = (build / name for name in ('boot-player', 'fb', 'stage', 'handoff'))
    subprocess.run([
        'arm-linux-gnueabihf-gcc', '-O2', '-static', '-mcpu=cortex-a7', '-DBOOT_TEST',
        str(ROOT / 'native/boot_player/boot-player.c'), '-o', str(binary),
    ], check=True)
    framebuffer.write_bytes(bytes(SIZE[0] * SIZE[1] * 4))
    stage.write_text('connecting\nWorkshop Network\n')
    sample_box = (440, 176, 784, 304)
    previous = None
    with (build / 'boot.log').open('w') as log, subprocess.Popen([
        'qemu-arm', str(binary), '--stage', str(stage), '--handoff', str(handoff),
        '--assets', str(ROOT / 'app/boot-assets'),
    ], env={**os.environ, 'BOOT_TEST_FB': str(framebuffer), 'BOOT_TEST_IPV4': str(build / 'wifi-ready')},
            stdout=log, stderr=subprocess.STDOUT) as boot:
        try:
            deadline = time.monotonic() + 5
            while boot.poll() is None and time.monotonic() < deadline:
                time.sleep(.025)
                pixels = framebuffer.read_bytes()
                frame = Image.frombytes('RGB', SIZE, pixels, 'raw', 'BGRX')
                frame = frame.transpose(Image.Transpose.ROTATE_180)
                panel = frame.crop(sample_box)
                # Wait for the network line and two matching samples between animation frames.
                if panel.crop((48, 56, 328, 80)).getbbox() and pixels == previous:
                    frame.save(output)
                    return
                previous = pixels
            raise RuntimeError(f'Wi-Fi stage did not reach the framebuffer. See {log.name}')
        finally:
            if boot.poll() is None:
                boot.terminate()
                try:
                    boot.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    boot.kill()


def publish(captures):
    privacy = runpy.run_path(str(ROOT / 'tools/image-privacy.py'))
    with tempfile.TemporaryDirectory(dir=PUBLISHED) as directory:
        staged = Path(directory)
        (staged / '1x').mkdir()
        for name, capture in captures.items():
            source = staged / '1x' / f'{name}.png'
            source.write_bytes(privacy['strip_png'](capture.read_bytes()))
            with Image.open(source) as image:
                if image.size != SIZE or image.mode != 'RGB':
                    raise ValueError(f'{capture}: expected native {SIZE} RGB pixels')
                image.resize(tuple(4 * side for side in SIZE), Image.Resampling.NEAREST).save(
                    staged / source.name, compress_level=4)
        images = sorted(staged.rglob('*.png'))
        for path in images:
            privacy['audit'](path, path.read_bytes())
        for path in images:
            path.replace(PUBLISHED / path.relative_to(staged))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='new directory for capture logs and native frames')
    args = parser.parse_args()
    codec = Path(os.environ.get('KOBRA_HERO_CODEC_LIB', ROOT / 'native/hero_codec/build/libhero_codec.so')).resolve()
    os.environ['KOBRA_HERO_CODEC_LIB'] = str(codec)
    if runpy.run_path(str(ROOT / 'app/hero_codec.py'))['library']() is None:
        parser.error('build the host hero codec or set KOBRA_HERO_CODEC_LIB to its path')
    output = args.output.resolve() if args.output else Path(tempfile.mkdtemp(prefix='kobra-readme-screens-'))
    if args.output:
        output.mkdir(parents=True)
    print(f'Screen report: {output}', flush=True)
    current = output / 'current'
    audit = run_render(ROOT, current)
    if audit['tracebacks'] or audit['renderer_tracebacks'] or audit['network_attempts']:
        raise RuntimeError(f'Host capture failed its runtime audit. See {current}')
    for case in CASES.values():
        for finding in audit['cases'][case]['findings']:
            if finding['check'] == 'scenario label':
                raise RuntimeError(f"{case}: {finding['detail']}")
    boot = output / 'boot-wifi.png'
    capture_wifi(boot)
    publish({**{name: current / f'{case}.png' for name, case in CASES.items()}, 'boot-wifi': boot})
    print(f'Published {len(CASES) + 1} native and 4× nearest-neighbour screen pairs')


if __name__ == '__main__':
    main()
