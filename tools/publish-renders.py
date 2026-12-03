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
                if name == 'front_right':
                    hero = stage / 'hero.jpg'
                    Image.frombytes('RGB', image.size, image.convert('RGB').tobytes()).save(
                        hero, quality=94, subsampling=0, optimize=True, progressive=True)
            (stage / f'{name}.png').write_bytes(PRIVACY['strip_png'](source.read_bytes()))
        publish(stage)


def publish(stage):
    files = sorted(stage.iterdir())
    for path in files:
        PRIVACY['audit'](path, path.read_bytes())
    for path in files:
        destination = path.replace(PUBLISHED / path.name)
        print(f'{destination.name}: {destination.stat().st_size} bytes')


def publish_loop(masters, ffmpeg):
    for number in range(LOOP_FRAMES):
        frame = masters / f'turntable-{number:03d}.png'
        with Image.open(frame) as image:
            inspect(image, frame)
            if image.size != LOOP_SIZE:
                raise ValueError(f'{frame}: expected {LOOP_SIZE}')
    with tempfile.TemporaryDirectory(dir=PUBLISHED) as directory:
        stage = Path(directory)
        pending = stage / 'turntable.webp'
        subprocess.run([
            ffmpeg, '-hide_banner', '-loglevel', 'warning', '-threads', '1',
            '-framerate', '12', '-i', str(masters / 'turntable-%03d.png'),
            '-frames:v', str(LOOP_FRAMES), '-an', '-map_metadata', '-1', '-c:v', 'libwebp_anim',
            '-quality', '92', '-compression_level', '4', '-pix_fmt', 'yuv420p', '-loop', '0', str(pending),
        ], check=True)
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
    parser.add_argument('--ffmpeg', default='ffmpeg', help='ffmpeg executable for animated WebP')
    args = parser.parse_args()
    if args.turntable:
        publish_loop(args.masters, args.ffmpeg)
    else:
        publish_stills(args.masters, args.hero_still, args.ace)


if __name__ == '__main__':
    main()
