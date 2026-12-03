"""Pack the Blender turntable for the panel. Requires Pillow and NumPy on the host."""
import argparse
import hashlib
import io
import json
import os
import zlib
from pathlib import Path

import numpy as np
from PIL import Image


FORMATS = ('png', 'xrgb8888', 'rgb888', 'rgb565', 'xrgb8888-zlib', 'rgb565-zlib')
MASK_FORMATS = ('a8-zlib', 'a8', 'argb8888')


def blue_noise(size=32):
    """Rank a toroidal void-and-cluster pattern with a Gaussian density filter."""
    rng = np.random.default_rng(17)
    n = size * size
    yy, xx = np.indices((size, size))
    kernel = np.exp(-(np.minimum(xx, size - xx)**2 + np.minimum(yy, size - yy)**2) / (2 * 1.5**2))
    influence = np.stack([np.roll(kernel, (y, x), (0, 1)).ravel() for y, x in zip(yy.flat, xx.flat)])
    dots = np.zeros(n, dtype=bool)
    dots[rng.choice(n, n // 8, replace=False)] = True
    density = influence[dots].sum(axis=0)
    for _ in range(n):
        cluster = np.argmax(np.where(dots, density, -np.inf))
        density -= influence[cluster]
        dots[cluster] = False
        void = np.argmin(np.where(dots, np.inf, density))
        dots[void] = True
        density += influence[void]
        if void == cluster:
            break
    ranks = np.empty(n, dtype=np.float32)
    seed = dots.copy()
    seed_density = density.copy()
    for rank in range(n // 8 - 1, -1, -1):
        cluster = np.argmax(np.where(dots, density, -np.inf))
        ranks[cluster] = rank
        density -= influence[cluster]
        dots[cluster] = False
    for rank in range(n // 8, n):
        void = np.argmin(np.where(seed, np.inf, seed_density))
        ranks[void] = rank
        seed_density += influence[void]
        seed[void] = True
    return (ranks.reshape(size, size) + 0.5) / n


def encode(rgb, fmt, noise):
    if fmt == 'rgb565':
        levels = np.array([31, 63, 31], dtype=np.float32)
        h, w = rgb.shape[:2]
        tile = np.tile(noise, ((h + 31) // 32, (w + 31) // 32))[:h, :w]
        q = (rgb * (levels / 255) + tile[..., None]).astype('<u2')
        return ((q[..., 0] << 11) | (q[..., 1] << 5) | q[..., 2]).tobytes()
    if fmt == 'rgb888':
        return rgb[..., ::-1].tobytes()  # LVGL uses BGR byte order on the printer.
    pixels = np.empty((*rgb.shape[:2], 4), dtype=np.uint8)
    pixels[..., :3] = rgb[..., ::-1]
    pixels[..., 3] = 255
    return pixels.tobytes()


def discover(source):
    """The 48-frame trial renders predate the manifest and have no mask offsets."""
    paths = sorted((source / 'light_on').glob('f[0-9][0-9][0-9].png'))
    if not paths:
        raise ValueError(f'no trial frames found under {source / "light_on"}')
    with Image.open(paths[0]) as first:
        w, h = first.size
    frames = []
    for i, path in enumerate(paths):
        masks = {}
        for slot in range(1, 5):
            mask = source / 'spool' / f's{slot}_{path.name}'
            if mask.is_file():
                with Image.open(mask) as im:
                    mw, mh = im.size
                masks[str(slot)] = dict(file=mask.relative_to(source).as_posix(),
                                        x=min(60 + (slot - 1) * 42, w - mw), y=min(28, h - mh), w=mw, h=mh)
        frames.append(dict(index=i, light_on=f'light_on/{path.name}', light_off=f'light_off/{path.name}',
                           spool_masks=masks))
    return dict(width=w, height=h, frame_count=len(frames), step_deg=360 / len(frames), frames=frames)


def asset_path(name):
    path = Path(name)
    if path.is_absolute() or '..' in path.parts:
        raise ValueError(f'asset path must be relative to the turntable directory: {name}')
    return path


def channel8(image):
    if image.mode == 'I' or image.mode.startswith('I;16'):
        return Image.fromarray((np.asarray(image) >> 8).astype(np.uint8))
    return image.convert('L')


def pack(source, output, fmt, mask_fmt, pad, trial, indices=None):
    source_manifest = b'' if trial else (source / 'manifest.json').read_bytes()
    manifest = discover(source) if trial else json.loads(source_manifest)
    if indices is not None:
        by_index = {row['index']: row for row in manifest['frames']}
        manifest['frames'] = [by_index[index] for index in indices]
        manifest['sample_of_frames'] = indices
    size = (manifest['width'], manifest['height'])
    width, height = pad or size
    if width < size[0] or height < size[1]:
        raise ValueError('padding size is smaller than the input frames')
    dx, dy = (width - size[0]) // 2, (height - size[1]) // 2
    manifest.update(width=width, height=height)
    ext = '.png' if fmt == 'png' else '.z' if fmt.endswith('-zlib') else '.raw'
    noise = blue_noise() if fmt.startswith('rgb565') else None
    identity = hashlib.sha256(b'kobra-hero-pack-v1\0')

    def put(dest, payload):
        rel = dest.relative_to(output).as_posix()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(payload)
        identity.update(rel.encode() + b'\0' + hashlib.sha256(payload).digest())
        return rel, len(payload)

    def put_mask(info, encoding):
        rel = asset_path(info['file'])
        with Image.open(source / rel) as im:
            if im.size != (info['w'], info['h']):
                raise ValueError(f'{rel} does not match its mask bounds')
            alpha = (im.convert('RGBA').getchannel('A') if 'A' in im.getbands() or 'transparency' in im.info
                     else channel8(im)).tobytes()
        suffix = '.' + encoding
        if encoding == 'argb8888':
            rgba = bytearray(b'\xff' * (len(alpha) * 4))
            rgba[3::4] = alpha
            alpha = rgba
        elif encoding == 'a8-zlib':
            suffix = '.a8.z'
            alpha = zlib.compress(alpha, 9)
        info['file'], info['bytes'] = put(output / rel.with_suffix(suffix), alpha)
        info.update(x=info['x'] + dx, y=info['y'] + dy)

    def put_patch(info):
        rel = asset_path(info['file'])
        with Image.open(source / rel) as im:
            if im.size != (info['w'], info['h']):
                raise ValueError(f'{rel} does not match its patch bounds')
            pixels = np.array(im.convert('RGBA'))
        pixels[..., :3][pixels[..., 3] == 0] = 0
        encoded = zlib.compress(pixels[..., [2, 1, 0, 3]].tobytes(), 9)
        info['file'], info['bytes'] = put(output / rel.with_suffix('.argb.z'), encoded)
        info.update(x=info['x'] + dx, y=info['y'] + dy)

    for index, frame in enumerate(manifest['frames']):
        frame.setdefault('index', index)
        for variant in ('light_on', 'light_off'):
            rel = asset_path(frame.get(variant, f"{variant}/f{frame['index']:03d}.png"))
            with Image.open(source / rel) as im:
                if im.size != size:
                    raise ValueError(f'{rel} has size {im.size}, expected {size}')
                if im.mode == 'I' or im.mode.startswith('I;16'):
                    rgb = channel8(im).convert('RGB')
                else:
                    # RGB16 and RGBA16 PNG are exposed by Pillow with their high bytes intact.
                    rgb = im.convert('RGB')
                if (width, height) != size:
                    padded = Image.new('RGB', (width, height))
                    padded.paste(rgb, (dx, dy))
                    rgb = padded
                dest = output / rel.with_suffix(ext)
                if fmt == 'png':
                    buffer = io.BytesIO()
                    rgb.save(buffer, format='PNG')
                    payload = buffer.getvalue()
                else:
                    payload = encode(np.asarray(rgb), fmt.removesuffix('-zlib'), noise)
                    if fmt.endswith('-zlib'):
                        payload = zlib.compress(payload, 6)
            frame[variant], frame.setdefault('bytes', {})[variant] = put(dest, payload)
        for info in frame.get('spool_masks', {}).values():
            put_mask(info, mask_fmt)
        for info in frame.get('empty_patches', {}).values():
            put_patch(info)
        for layers in frame.get('filament', {}).values():
            if 'patch' in layers:
                put_patch(layers['patch'])
            if 'mask' in layers:
                put_mask(layers['mask'], 'a8-zlib')
    manifest['format'] = fmt
    manifest['mask_format'] = mask_fmt
    manifest['patch_format'] = 'argb8888-zlib'
    formats = manifest['formats'] = {
        'xrgb8888-zlib': 'zlib(level 6) of XRGB8888 rows (B,G,R,0xFF), stride = width*4, no header',
        'a8-zlib': ('zlib(level 9) of the cropped 8-bit mask (w*h bytes); the runtime expands it into the alpha '
                    'of an ARGB8888 buffer pre-filled with 0xFF, recolour = the colour, recolor_opa 255, ADDITIVE'),
        'argb8888-zlib': ('zlib(level 9) of the cropped patch as ARGB8888 (B,G,R,A, straight alpha, RGB = 0 where '
                          'A = 0), blend NORMAL, drawn before the masks'),
    }
    tint = manifest.get('spool_tint')
    if tint is not None:
        manifest['empty_format'] = 'argb8888-zlib'
        tint['mask_format'] = (formats['a8-zlib'] if mask_fmt == 'a8-zlib'
                               else mask_fmt.upper() + ' raw, alpha = intensity')
        tint['empty_format'] = formats['argb8888-zlib']
    manifest['pack_id'] = identity.hexdigest()
    manifest['packed_from'] = os.path.relpath(source, output).replace(os.sep, '/')
    output.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(manifest, indent=1).encode('utf-8')
    if b'\r\n' in source_manifest:
        encoded = encoded.replace(b'\n', b'\r\n')
    (output / 'manifest.json').write_bytes(encoded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--format', choices=FORMATS, default='xrgb8888-zlib')
    parser.add_argument('--mask-format', choices=MASK_FORMATS, default='a8-zlib')
    parser.add_argument('--pad', nargs=2, type=int, metavar=('W', 'H'))
    parser.add_argument('--trial', action='store_true', help='infer the manifest and use approximate mask positions')
    parser.add_argument('--frames', help='comma-separated frame indices to pack')
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error('source and output must be different directories')
    indices = [int(value) for value in args.frames.split(',')] if args.frames else None
    pack(args.source, args.output, args.format, args.mask_format, args.pad, args.trial, indices)


if __name__ == '__main__':
    main()
