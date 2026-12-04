"""Bake the live printer-screen face masks from the app's face manifest."""
import argparse
import json
import math
from pathlib import Path
import zlib

from PIL import Image, ImageDraw, ImageFont


HOME = Path(__file__).resolve().parent
APP = HOME.parents[3] / 'app'
WIDTH, HEIGHT, SCALE = 200, 120, 4
SIZE = WIDTH, HEIGHT
WORDS = ('ready', 'paused', 'error', 'runout', 'offline')
SAMPLES = {'printing': (42, 42, 255), 'heating': (210, 88, 255), 'offline': (0, 0, 102)}
# Grids near the two perpendicular dimensions of the baked screen quads.
# The oblique quads shrink in both dimensions, even when their AABB is still tall.
FOOTPRINTS = ((4, 8), (9, 18), (14, 26), (22, 32), (32, 35), (44, 37), (60, 38))
FITTED_GRIDS = tuple((round(w * 1.5), round(h * 1.5)) for w, h in FOOTPRINTS[:-2])
# Split the widest oblique footprint at a projected width of 42 pixels.
# Narrower quads get more coverage before they reach the existing fitted grids.
TRANSITION_GRID = (128, 104)
TRANSITION_WIDTH = 42
# Static ring width, shape coverage lift, text coverage lift.
TRANSITIONS = ((9.75, 1.10, 1.62), (9, 1.04, 1.20))
GRIDS = FITTED_GRIDS + (TRANSITION_GRID,) * len(TRANSITIONS) + (SIZE,)
HERO = APP / 'hero/kobra_printer/manifest.json'
FONT_PATH = APP / 'fonts/Inter-ExtraBold.ttf'


def canvas():
    image = Image.new('L', (WIDTH * SCALE, HEIGHT * SCALE))
    return image, ImageDraw.Draw(image)


def xy(*values):
    return tuple(value * SCALE for value in values)


def pose_footprints(hero):
    indices = []
    for row in sorted(hero['frames'], key=lambda row: row['index']):
        display = row.get('display')
        if not display:
            indices.append(len(GRIDS) - 1)
            continue
        quad = display['quad']
        edges = list(zip(quad, quad[1:] + quad[:1]))
        area = abs(sum(x0 * y1 - y0 * x1 for (x0, y0), (x1, y1) in edges)) / 2
        top, right, bottom, left = (math.dist(start, end) for start, end in edges)
        width, height = 2 * area / (left + right), 2 * area / (top + bottom)
        nearest = min(range(len(FOOTPRINTS)), key=lambda index:
                      math.hypot(math.log(FOOTPRINTS[index][0] / width),
                                 math.log(FOOTPRINTS[index][1] / height)))
        if nearest == len(FITTED_GRIDS) and width >= TRANSITION_WIDTH:
            nearest += 1
        elif nearest == len(FOOTPRINTS) - 1:
            nearest = len(GRIDS) - 1
        indices.append(nearest)
    return indices


def fit_mask(image, footprint, *, gain, contrast=1):
    # The bilinear gather interpolates from the texture's first to last texel.
    # Centre those texels at the UV endpoints before averaging their footprints.
    w, h = footprint
    dx, dy = (image.width - 1) / (w - 1), (image.height - 1) / (h - 1)
    pad_x, pad_y = math.ceil(dx / 2), math.ceil(dy / 2)
    padded = Image.new('L', (image.width + 2 * pad_x, image.height + 2 * pad_y))
    padded.paste(image, (pad_x, pad_y))
    box = (pad_x - dx / 2, pad_y - dy / 2,
           pad_x + image.width - 1 + dx / 2, pad_y + image.height - 1 + dy / 2)
    # The status bar meets the bottom UV boundary, so extend its coverage there.
    padded.paste(image.crop((0, image.height - 1, image.width, image.height)).resize((image.width, pad_y)),
                 (pad_x, pad_y + image.height))
    mask = padded.resize(footprint, Image.Resampling.HAMMING, box)
    # A modest coverage lift keeps thin strokes visible after the final interpolation.
    # The denser transition grids steepen the text edges around half coverage.
    offset = (contrast - 1) * 128
    return mask.point([min(255, max(0, round(i * gain * contrast - offset))) for i in range(256)])


def symbol(state, percent=100, *, ring_width=10):
    image, draw = canvas()
    ring = xy(7, 14, 90, 97)
    pen = round(ring_width * SCALE)
    if state == 'arc':
        pen = 14 * SCALE
        if percent == 100:
            draw.ellipse(ring, outline=255, width=pen)
        elif percent:
            start, end = -90, -90 + percent * 3.6
            draw.arc(ring, start, end, fill=255, width=pen)
            x0, y0, x1, y1 = ring
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            cap = pen / 2
            radius = (x1 - x0) / 2 - cap
            for angle in (start, end):
                radians = math.radians(angle)
                x = cx + radius * math.cos(radians)
                y = cy + radius * math.sin(radians)
                draw.ellipse((x - cap, y - cap, x + cap, y + cap), fill=255)
    else:
        draw.ellipse(ring, outline=255, width=pen)
    if state != 'offline' and percent:
        draw.rectangle((0, 114 * SCALE, WIDTH * SCALE * percent // 100 - 1, HEIGHT * SCALE - 1), fill=255)
    if state == 'ready':
        draw.line((xy(31, 56), xy(44, 69), xy(68, 43)), 255, width=pen, joint='curve')
    elif state == 'paused':
        for x in (35, 53):
            draw.rounded_rectangle(xy(x, 38, x + 10, 73), 2 * SCALE, fill=255)
    elif state in ('error', 'runout'):
        draw.rounded_rectangle(xy(44, 34, 53, 60), 2 * SCALE, fill=255)
        draw.ellipse(xy(44, 66, 53, 75), fill=255)
    return image


def fitting_font(labels):
    for size in range(56, 0, -1):
        font = ImageFont.truetype(str(FONT_PATH), size * SCALE)
        if all(font.getlength(label) <= 97 * SCALE for label in labels):
            return font
    raise ValueError('status label does not fit')


def label_mask(label, font):
    image, draw = canvas()
    x0, y0, x1, y1 = font.getbbox(label)
    center_x, center_y = xy(147, 56)
    draw.text((center_x - (x1 + x0) // 2, center_y - (y1 + y0) // 2), label, font=font, fill=255)
    return image


def front_masks(manifest_path, metadata):
    """Keep the shipped front artwork as the source for the full-size bank."""
    data = manifest_path.with_name('faces.bin').read_bytes()
    bank = metadata.get('footprints', [SIZE])
    if tuple(bank[-1]) != SIZE:
        raise ValueError('source face archive lacks the full-size front bank')
    area = sum(w * h for w, h in bank)
    masks = {}
    for key, (offset, length) in metadata['masks'].items():
        decoded = zlib.decompress(data[offset:offset + length])
        if len(decoded) != area:
            raise ValueError(f'invalid source mask {key}')
        masks[key] = decoded[-WIDTH * HEIGHT:]
    return masks


def display_color(value, opacity):
    return tuple((((value >> shift) & 255) * opacity + 127) // 255 for shift in (16, 8, 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HOME / 'status_faces')
    parser.add_argument('--manifest', type=Path, default=APP / 'status_faces/manifest.json')
    parser.add_argument('--hero', type=Path, default=HERO, help='turntable manifest with screen quads')
    args = parser.parse_args()
    out = args.out
    metadata = json.loads(args.manifest.read_text(encoding='utf-8'))
    colors = metadata['colors']
    front = front_masks(args.manifest, metadata)
    if tuple(metadata['size']) != SIZE or colors['BG'] != 0:
        raise ValueError('the native additive status renderer requires 200×120 masks and a black background')
    max_temp = metadata['max_temp']
    out.mkdir(parents=True, exist_ok=True)
    masks = {}
    word_font = fitting_font([state.title() for state in WORDS])
    for state in WORDS:
        masks[f'shape/{state}'] = symbol(state)
        masks[f'word/{state}'] = label_mask(state.title(), word_font)
    percent_font = fitting_font([f'{value}%' for value in range(101)])
    temp_font = fitting_font([f'{value}°' for value in range(max_temp + 1)])
    for value in range(101):
        masks[f'arc/{value}'] = symbol('arc', value)
        masks[f'percent/{value}'] = label_mask(f'{value}%', percent_font)
    for value in range(max_temp + 1):
        masks[f'temp/{value}'] = label_mask(f'{value}°', temp_font)

    index = {}
    with (out / 'faces.bin').open('wb') as file:
        for key, mask in masks.items():
            text = key.startswith(('word/', 'percent/', 'temp/'))
            fitted = [fit_mask(mask, size, gain=1.32 if text else 1.15).tobytes() for size in FITTED_GRIDS]
            for width, shape_gain, text_gain in TRANSITIONS:
                if text:
                    transition = fit_mask(mask, TRANSITION_GRID, gain=text_gain, contrast=1.2)
                else:
                    art = symbol(key.removeprefix('shape/'), ring_width=width) if key.startswith('shape/') else mask
                    transition = fit_mask(art, TRANSITION_GRID, gain=shape_gain)
                fitted.append(transition.tobytes())
            data = zlib.compress(b''.join(fitted) + front[key], 6)
            index[key] = file.tell(), len(data)
            file.write(data)
    metadata['footprints'] = GRIDS
    metadata['pose_footprints'] = pose_footprints(json.loads(args.hero.read_text(encoding='utf-8')))
    metadata['masks'] = index
    (out / 'manifest.json').write_text(json.dumps(metadata, separators=(',', ':')) + '\n', encoding='utf-8')

    for state, token in metadata['tokens'].items():
        number, progress, opacity = SAMPLES.get(state, (0, 100, 255))
        mask, label = (f'shape/{state}', f'word/{state}') if state in WORDS else (
            f'arc/{progress}', f'{"percent" if state == "printing" else "temp"}/{number}')
        footprint = GRIDS[-1]
        face = Image.new('RGB', footprint, display_color(colors['BG'], 255))
        if state in ('printing', 'heating'):
            track = Image.frombytes('L', SIZE, front[metadata['progress_track']])
            face.paste(display_color(colors[metadata['track']], 255), mask=track)
        face.paste(display_color(colors[token], opacity), mask=Image.frombytes('L', SIZE, front[mask]))
        face.paste(display_color(colors['TX'], opacity), mask=Image.frombytes('L', SIZE, front[label]))
        face.save(out / f'{state}.png')


if __name__ == '__main__':
    main()
