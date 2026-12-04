#!/usr/bin/env python3
"""Publish already-rendered 4K Cycles masters to docs/media/renders."""
import argparse
from pathlib import Path
import runpy
import subprocess
import tempfile

from PIL import Image

HERE = Path(__file__).resolve().parent
PUBLISHED = HERE.parent / 'docs' / 'media' / 'renders'
PRIVACY = runpy.run_path(str(HERE / 'image-privacy.py'))
SHOTS = ('front_right', 'front_left', 'rear_right', 'front_right_light_off', 'front_right_red')
LOOP_FRAMES = 36
LOOP_SIZE = (3840, 2160)
LOOP_FPS = 12


def inspect(image, path, frames=1):
    if image.width < 3840 or getattr(image, 'n_frames', 1) != frames:
        raise ValueError(f'{path}: expected native 4K width and {frames} frame(s)')
    image.load()
    if not image.getbbox():
        raise ValueError(f'{path}: blank image')


def publish_stills(masters, hero_still, ace_still):
    sources = {name: masters / f'{name}.png' for name in SHOTS}
    sources['front_right'] = hero_still or sources['front_right']
    sources['ace'] = ace_still or PUBLISHED / 'ace.png'
    with tempfile.TemporaryDirectory(dir=PUBLISHED) as directory:
        stage = Path(directory)
        for name, source in sources.items():
            with Image.open(source) as image:
                inspect(image, source)
                if name == 'ace':
                    Image.frombytes('RGB', image.size, image.convert('RGB').tobytes()).save(
                        stage / 'ace.jpg', quality=96, subsampling=0, optimize=True, progressive=True)
                else:
                    mode = 'RGBA' if 'A' in image.getbands() or 'transparency' in image.info else 'RGB'
                    image.convert(mode).save(stage / f'{name}.webp', quality=98, method=4, exact=True)
            (stage / f'{name}.png').write_bytes(PRIVACY['strip_png'](source.read_bytes()))
        publish(stage)


def publish(stage):
    files = sorted(stage.iterdir())
    for path in files:
        PRIVACY['audit'](path, path.read_bytes())
    for path in files:
        destination = path.replace(PUBLISHED / path.name)
        print(f'{destination.name}: {destination.stat().st_size} bytes')


def publish_loop(masters, cwebp, webpmux):
    with tempfile.TemporaryDirectory(dir=PUBLISHED) as directory:
        stage = Path(directory)
        pending = stage / 'turntable.webp'
        # Keep intermediate frames outside the directory passed to publish().
        with tempfile.TemporaryDirectory() as frame_directory:
            command = [webpmux]
            end = 0
            for number in range(LOOP_FRAMES):
                frame = masters / f'turntable-{number:03d}.png'
                with Image.open(frame) as image:
                    inspect(image, frame)
                    if image.size != LOOP_SIZE:
                        raise ValueError(f'{frame}: expected {LOOP_SIZE}')
                encoded = Path(frame_directory) / f'{number:03d}.webp'
                subprocess.run([
                    cwebp, '-quiet', '-q', '100', '-sharp_yuv', '-m', '4', '-metadata', 'none',
                    str(frame), '-o', str(encoded),
                ], check=True)
                next_end = round((number + 1) * 1000 / LOOP_FPS)
                command.extend(['-frame', str(encoded), f'+{next_end - end}+0+0+0-b'])
                end = next_end
            subprocess.run([*command, '-loop', '0', '-o', str(pending)], check=True)
        with Image.open(pending) as image:
            inspect(image, pending, frames=LOOP_FRAMES)
            if image.size != LOOP_SIZE or image.info.get('loop') != 0 or pending.stat().st_size > 25_000_000:
                raise ValueError('expected a 3840×2160 infinite WebP loop within 25 MB')
        publish(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--masters', type=Path, required=True)
    parser.add_argument('--ace', type=Path)
    parser.add_argument('--hero-still', type=Path)
    parser.add_argument('--turntable', action='store_true')
    parser.add_argument('--cwebp', default='cwebp', help='cwebp executable for loop frames')
    parser.add_argument('--webpmux', default='webpmux', help='webpmux executable for the loop')
    args = parser.parse_args()
    if args.turntable:
        publish_loop(args.masters, args.cwebp, args.webpmux)
    else:
        publish_stills(args.masters, args.hero_still, args.ace)


if __name__ == '__main__':
    main()
