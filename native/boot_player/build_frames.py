#!/usr/bin/env python3
"""Bake panel-native boot pixels from the printer-only Home turntable."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import zlib

from PIL import Image, ImageChops, ImageDraw, ImageFont, features

TRACK = Path(__file__).resolve().parent
ROOT = TRACK.parents[1]
sys.path.insert(0, str(ROOT / 'app'))
sys.path.insert(0, str(ROOT / 'tools/assets'))

from hero_layout import HOME_HERO_RECT  # noqa: E402
from lz4_block import LZ4Blocks  # noqa: E402
from waiting_art import BODY_BASELINE, COPY, PHASES as WAIT_PHASES, STATUS_H, STATUS_W, STATUS_X, STATUS_Y  # noqa: E402
from waiting_art import TITLE_BASELINE, TITLE_X  # noqa: E402

HERO = HOME_HERO_RECT
STATUS = (STATUS_X, STATUS_Y, STATUS_W, STATUS_H)
ICON = (16, 24)
ICON_SIZE = (24, 24)
SSID = (48, 56)
STAGES = ('starting', 'connecting', 'connected', 'offline', 'loading')
TX, TX2, TX3, OK = '#ffffff', '#b9bec6', '#8a9099', '#4fd88a'
PHASES = 16
CELL = (24, 24)
GLYPHS = ''.join(map(chr, range(32, 127))) + '…'


def bgrx(image):
    return image.convert('RGBA').tobytes('raw', 'BGRA')


def scanout(image):
    return bgrx(image.transpose(Image.Transpose.ROTATE_180))


def load_frames(source, partial):
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    size = HERO[2:]
    if manifest.get('layout') != 'printer' or (manifest['width'], manifest['height']) != size:
        raise ValueError(f'Boot and Home require a native {size[0]}×{size[1]} printer-only turntable')
    count = manifest['frame_count']
    if not 2 <= count <= 360:
        raise ValueError('Expected 2–360 Home frames')
    if not math.isclose(count * manifest['step_deg'], 360, abs_tol=.5):
        raise ValueError('Expected a full turntable manifest with regular angle spacing')
    rows = sorted(manifest['frames'], key=lambda row: row['index'])
    if ([row['index'] for row in rows] != list(range(len(rows)))
            or len(rows) > count or not partial and len(rows) != count):
        raise ValueError('Home frame indices must be contiguous and zero-based')
    fmt = manifest.get('format')
    lz4 = LZ4Blocks() if fmt == 'xrgb8888-lz4' else None
    decoded_size = math.prod(size) * 4
    images, digests = [], []
    for row in rows:
        path = source / row['light_off']
        if partial and not path.is_file():
            break
        if path.suffix.lower() == '.png':
            with Image.open(path) as png:
                if png.size != size:
                    raise ValueError(f'{path} is {png.size}, expected {size}')
                rgba = png.convert('RGBA')
            image = Image.new('RGB', size)
            image.paste(rgba, mask=rgba.getchannel('A'))
        else:
            data = path.read_bytes()
            if lz4 is not None:
                checksum = row.get('crc32', {}).get('light_off')
                if (len(data) != row.get('bytes', {}).get('light_off')
                        or type(checksum) is not int or zlib.crc32(data) != checksum):
                    raise ValueError(f'{path} has the wrong LZ4 length or checksum')
                data = lz4.decompress(data, decoded_size)
            elif fmt == 'xrgb8888-zlib':
                data = zlib.decompress(data)
            elif fmt != 'xrgb8888':
                raise ValueError('Expected an XRGB8888 pack or native lossless PNG assets')
            if len(data) != decoded_size:
                raise ValueError(f'{path} has the wrong decoded length')
            image = Image.frombytes('RGB', size, data, 'raw', 'BGRX')
        images.append(image)
        digests.append(hashlib.sha256(bgrx(image)).hexdigest())
    if len(images) < 2:
        raise ValueError('At least two consecutive light-off frames are needed')
    return images, digests, manifest.get('pack_id', '-'), len(images) == count


def icon_masks(icon_dir):
    """Use the same packed A8 coverage that the app loads for Lucide icons."""
    refs = json.loads((icon_dir / 'icons.json').read_text(encoding='utf-8'))
    pack = (icon_dir / 'icons.pack').read_bytes()
    masks = {}
    for name in ('wifi', 'unplug', 'check'):
        key = f'{name}_24'
        ref = refs[key]
        offset, width, height, stride = (ref[k] for k in ('off', 'w', 'h', 'stride'))
        end = offset + height * stride
        if (width, height) != ICON_SIZE or stride < width or not 0 <= offset < end <= len(pack):
            raise ValueError(f'Invalid 24 px A8 icon: {key}')
        masks[name] = Image.frombytes('L', ICON_SIZE, pack[offset:end], 'raw', 'L', stride)
    return masks


def icon_tile(mask, shade, crest=None):
    tile = Image.new('RGB', mask.size)
    tile.paste(shade, mask=mask)
    if crest is not None:
        # The upper three Lucide paths pulse together. The bottom dot stays still.
        for y in range(19):
            for x in range(mask.width):
                coverage = mask.getpixel((x, y))
                tile.putpixel((x, y), tuple(round(channel * coverage / 255) for channel in crest))
    return tile


def plate(stage, title_font, body_font, tiles):
    image = Image.new('RGB', STATUS[2:])
    draw = ImageDraw.Draw(image)
    title, body = COPY[stage]
    if draw.textlength(title, font=title_font) > STATUS_W - TITLE_X - 16:
        raise ValueError(f'The {stage} title exceeds the waiting column')
    draw.text((TITLE_X, TITLE_BASELINE), title, font=title_font, fill=TX, anchor='ls')
    for index, line in enumerate(body.splitlines()):
        draw.text((TITLE_X, BODY_BASELINE + 24 * index), line, font=body_font, fill=TX2, anchor='ls')
    image.paste(tiles[stage], ICON)
    return image


def glyphs(font):
    for char in GLYPHS:
        image = Image.new('RGB', CELL)
        left, _, right, _ = font.getbbox(char, anchor='ls')
        width = max(right - min(left, 0), math.ceil(font.getlength(char)))
        if width > CELL[0]:
            raise ValueError(f'Wi-Fi caption glyph is too wide: {char!r}')
        ImageDraw.Draw(image).text((-min(left, 0), 20), char, font=font, fill=TX2, anchor='ls')
        yield bytes([width]) + scanout(image)


def full_frame(hero, status):
    frame = Image.new('RGB', (800, 480))
    frame.paste(hero, HERO[:2])
    frame.paste(status, STATUS[:2])
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', type=Path)
    parser.add_argument('--allow-partial', action='store_true',
                        help='Use consecutive rendered frames as a temporary reverse sweep')
    parser.add_argument('--fonts', type=Path, default=ROOT / 'app/fonts')
    parser.add_argument('--icons', type=Path, default=ROOT / 'app/assets/icons',
                        help='Directory containing the app A8 icon pack and index')
    parser.add_argument('--output', type=Path, default=TRACK / 'out')
    parser.add_argument('--preview', type=Path, default=TRACK / 'out/preview')
    args = parser.parse_args()
    source = args.pack
    if source is None:
        source = ROOT / 'app/hero/kobra_printer'
    images, digests, pack_id, full = load_frames(source, args.allow_partial)
    if not features.check_feature('raqm'):
        parser.error('Pillow with Raqm is required to reproduce the boot text pixels')
    title = ImageFont.truetype(args.fonts / 'Inter-Bold.ttf', 24, layout_engine=ImageFont.Layout.RAQM)
    body = ImageFont.truetype(args.fonts / 'Inter-Medium.ttf', 20, layout_engine=ImageFont.Layout.RAQM)
    masks = icon_masks(args.icons)
    # The loader is boot-only. Preserve the fitted 24 px coverage of loader-circle.svg.
    loader = icon_tile(Image.frombytes('L', ICON_SIZE, (TRACK / 'loader-circle.a8').read_bytes()), TX3)
    unplug = icon_tile(masks['unplug'], TX3)
    check = icon_tile(masks['check'], OK)
    pulses = []
    for phase in range(PHASES):
        t = 1 - abs(2 * phase / PHASES - 1)
        # Cubic ease-out, the flick token. The amplitude stays between TX3 and TX2.
        strength = 1 - (1 - t) ** 3
        crest = tuple(round(lo + (hi - lo) * strength)
                      for lo, hi in zip((138, 144, 153), (185, 190, 198)))
        pulses.append(icon_tile(masks['wifi'], TX3, crest))
    tiles = dict(starting=loader, connecting=pulses[0], connected=check,
                 offline=pulses[0], loading=loader, printer_offline=unplug)
    plates = {stage: plate(stage, title, body, tiles) for stage in COPY}
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    args.preview.mkdir(parents=True, exist_ok=True)
    damage = Image.new('RGB', HERO[2:])
    with (out / 'hero.raw').open('wb') as handle:
        for image in images:
            physical = image.transpose(Image.Transpose.ROTATE_180)
            damage = ImageChops.lighter(damage, physical)
            handle.write(bgrx(physical))
    left, top, right, bottom = damage.getbbox()
    (out / 'hero.damage').write_text(
        f'v1 {left} {top} {right - left} {bottom - top}\n', encoding='ascii', newline='\n')
    (out / 'loading.lvraw').write_bytes(bgrx(plates['loading']))
    (out / 'waiting.lvraw').write_bytes(b''.join(bgrx(plates[stage]) for stage in WAIT_PHASES))
    (out / 'status.raw').write_bytes(b''.join(scanout(plates[stage]) for stage in STAGES))
    (out / 'pulse.raw').write_bytes(b''.join(map(scanout, pulses)))
    (out / 'ssid.raw').write_bytes(b''.join(glyphs(body)))
    (out / 'hero.index').write_text(
        f'v1 {len(images)} {int(full)} {pack_id}\n' + '\n'.join(digests) + '\n',
        encoding='ascii', newline='\n')
    (out / 'startup.raw').write_bytes(scanout(full_frame(images[0], plates['starting'])))
    for index, stage in enumerate(STAGES):
        image = full_frame(images[min(index * 3, len(images) - 1)], plates[stage])
        image.save(args.preview / f'{index + 1:02d}-{stage}.png')
    print(f'{len(images)} hero frames ({"full turn" if full else "partial sweep"}) from {source}')


if __name__ == '__main__':
    main()
