"""Bake the r5 printer-screen face masks. Pillow is only needed at build time."""
import argparse
import json
import math
from pathlib import Path
import re
import zlib

from PIL import Image, ImageDraw, ImageFont


HOME = Path(__file__).resolve().parent
DESIGN = HOME.parents[2] / 'design'
WIDTH, HEIGHT, SCALE = 200, 120, 4
SIZE = WIDTH, HEIGHT
MAX_TEMP = 350
# Faces-local heating amber, in the hue band reserved by the r5 SPEC.
HEAT = 0xFF9038
TRACK = 'S'
TOKENS = dict(ready='OK', printing='SILVER', paused='WARN', error='BAD', runout='WARN',
              heating='HEAT', offline='TX3')
WORDS = ('ready', 'paused', 'error', 'runout', 'offline')
SAMPLES = {'printing': (42, 42, 255), 'heating': (210, 88, 255), 'offline': (0, 0, 102)}
FONT_PATH = DESIGN / 'assets/src-fonts/Inter-ExtraBold.ttf'


def palette():
    spec = (DESIGN / 'SPEC.md').read_text(encoding='utf-8')
    values = dict(re.findall(r'^([A-Z0-9_]+)\s*=\s*0x([0-9a-fA-F]{6})\b', spec, re.M))
    tokens = {'BG', 'TX', TRACK, *TOKENS.values()} - {'HEAT'}
    return {**{key: int(values[key], 16) for key in sorted(tokens)}, 'HEAT': HEAT}


def canvas():
    image = Image.new('L', (WIDTH * SCALE, HEIGHT * SCALE))
    return image, ImageDraw.Draw(image)


def xy(*values):
    return tuple(value * SCALE for value in values)


def downsample(image):
    return image.resize(SIZE, Image.Resampling.LANCZOS)


def symbol(state, percent=100):
    image, draw = canvas()
    ring = xy(7, 14, 90, 97)
    pen = 8 * SCALE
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
    return downsample(image)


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
    return downsample(image)


def display_color(value, opacity):
    return tuple((((value >> shift) & 255) * opacity + 127) // 255 for shift in (16, 8, 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HOME / 'status_faces')
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    colors = palette()
    if colors['BG'] != 0:
        raise ValueError('the additive status renderer requires the r5 black BG')
    masks = {}
    word_font = fitting_font([state.title() for state in WORDS])
    for state in WORDS:
        masks[f'shape/{state}'] = symbol(state)
        masks[f'word/{state}'] = label_mask(state.title(), word_font)
    percent_font = fitting_font([f'{value}%' for value in range(101)])
    temp_font = fitting_font([f'{value}°' for value in range(MAX_TEMP + 1)])
    for value in range(101):
        masks[f'arc/{value}'] = symbol('arc', value)
        masks[f'percent/{value}'] = label_mask(f'{value}%', percent_font)
    for value in range(MAX_TEMP + 1):
        masks[f'temp/{value}'] = label_mask(f'{value}°', temp_font)

    index = {}
    with (out / 'faces.bin').open('wb') as file:
        for key, mask in masks.items():
            data = zlib.compress(mask.tobytes(), 6)
            index[key] = file.tell(), len(data)
            file.write(data)
    metadata = {'size': SIZE, 'max_temp': MAX_TEMP, 'tokens': TOKENS, 'colors': colors,
                'progress_track': 'arc/100', 'track': TRACK, 'masks': index}
    (out / 'manifest.json').write_text(json.dumps(metadata, separators=(',', ':')) + '\n', encoding='utf-8')

    for state, token in TOKENS.items():
        number, progress, opacity = SAMPLES.get(state, (0, 100, 255))
        mask, label = (f'shape/{state}', f'word/{state}') if state in WORDS else (
            f'arc/{progress}', f'{"percent" if state == "printing" else "temp"}/{number}')
        face = Image.new('RGB', SIZE, display_color(colors['BG'], 255))
        if state in ('printing', 'heating'):
            face.paste(display_color(colors[TRACK], 255), mask=masks[metadata['progress_track']])
        face.paste(display_color(colors[token], opacity), mask=masks[mask])
        face.paste(display_color(colors['TX'], opacity), mask=masks[label])
        face.save(out / f'{state}.png')


if __name__ == '__main__':
    main()
