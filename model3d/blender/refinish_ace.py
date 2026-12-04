"""Refinish the shipped Bayer-dithered 384x296 ACE pack using only its 2D layers."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from dither6 import bayer_threshold, noise_threshold, quantize6


BAYER_METHOD = 'bayer4x4, frame-anchored'
NOISE_METHOD = 'ranked high-pass noise, frame-anchored'
# Five native rows keep vertical stems and counters on the panel pixel grid.
GLYPHS = {
    'A': ('.##.', '#..#', '####', '#..#', '#..#'),
    'B': ('###.', '#..#', '###.', '#..#', '###.'),
    'C': ('.###', '#...', '#...', '#...', '.###'),
    'E': ('####', '#...', '###.', '#...', '####'),
    'I': ('#', '#', '#', '#', '#'),
    'N': ('#..#', '##.#', '#.##', '#..#', '#..#'),
    'O': ('.##.', '#..#', '#..#', '#..#', '.##.'),
    'P': ('###.', '#..#', '###.', '#...', '#...'),
    'R': ('###.', '#..#', '###.', '#.#.', '#..#'),
    'U': ('#..#', '#..#', '#..#', '#..#', '.##.'),
    'Y': ('#.#', '#.#', '.#.', '.#.', '.#.'),
}


def recover_levels(pixels, x, y):
    # Each Bayer phase gives an interval for the original RGB666 input.
    # Average nearby interval midpoints within the same surface, then constrain
    # the estimate to its own interval to preserve the silhouette and highlights.
    h, w = pixels.shape[:2]
    active = pixels[..., 3] > 0
    q = (pixels[..., :3] >> 2).astype(np.float64)
    lower = q - bayer_threshold(w, h, x, y)[..., None]
    middle = np.clip(lower + 0.5, 0, 63)
    pad = np.pad(middle, ((1, 1), (1, 1), (0, 0)), mode='edge')
    alpha = np.pad(active, 1, mode='edge')
    total, weight = middle.copy(), np.ones((h, w))
    for dy, dx in ((0, 0), (0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1), (2, 2)):
        neighbor = pad[dy:dy + h, dx:dx + w]
        distance = np.max(np.abs(neighbor - middle), axis=2)
        similar = np.clip((2.5 - distance) / 1.5, 0, 1) * alpha[dy:dy + h, dx:dx + w]
        total += neighbor * similar[..., None]
        weight += similar
    recovered = np.clip(np.clip(total / weight[..., None], lower, lower + 1), 0, 63)
    recovered[~active | (q == 0).all(axis=2)] = 0
    return recovered


def paint_word(image, label, x, y, bgr):
    for letter in label:
        if letter == ' ':
            x += 2
            continue
        glyph = GLYPHS[letter]
        ink = np.array([[pixel == '#' for pixel in row] for row in glyph])
        w = ink.shape[1]
        image[y:y + 5, x:x + w][ink] = np.array(bgr) * (63 / 255)
        x += w + 1


def fit_badge(levels):
    # Repaint only the face of the existing tray badge. Sample its grey
    # surround on both sides of the old type and its orange at the top edge.
    y, x0, x1 = slice(210, 219), 272, 328
    left = np.median(levels[y, 267:x0], axis=1)[:, None]
    # The orange badge starts immediately to the right, so use the tray above
    # the two wordmarks to carry its slight horizontal shading through the repair.
    above = levels[204:208, x0:x1].mean(axis=0)
    shading = above.mean(axis=0) - above[:4].mean(axis=0)
    t = np.linspace(0, 1, x1 - x0)[None, :, None]
    levels[y, x0:x1] = left + 2 * t * shading
    paint_word(levels, 'ANYCUBIC ACE', 274, 212, (187, 183, 178))

    orange = np.median(levels[209:211, 330:345], axis=(0, 1))
    levels[211:218, 330:345] = orange
    paint_word(levels, 'PRO', 330, 212, (31, 30, 31))


def refinish(source, dest):
    if source.resolve() == dest.resolve():
        raise ValueError('use separate source and destination packs')
    meta = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    w, h = meta['width'], meta['height']
    if ((w, h) != (384, 296) or meta['format'] != 'xrgb8888-zlib'
            or meta['dither6']['method'] != BAYER_METHOD):
        raise ValueError('expected the Bayer-dithered 384×296 ACE pack')
    dest.mkdir(parents=True, exist_ok=False)
    threshold = noise_threshold(w, h)
    identity = hashlib.sha256(b'kobra-hero-pack-v1\0')

    def put(rel, blob):
        path = dest / rel
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(blob)
        identity.update(rel.encode() + b'\0' + hashlib.sha256(blob).digest())
        return len(blob)

    def finish(rel, x, y, w, h, base=False):
        pixels = np.frombuffer(zlib.decompress((source / rel).read_bytes()), np.uint8).reshape(h, w, 4).copy()
        levels = recover_levels(pixels, x, y)
        if base:
            fit_badge(levels)
        pixels[..., :3] = quantize6(levels, threshold[y:y + h, x:x + w])
        return put(rel, zlib.compress(pixels.tobytes(), 6 if base else 9))

    meta['base_bytes'] = finish(meta['base'], 0, 0, w, h, base=True)
    for entry in meta['spool_masks'].values():
        put(entry['file'], (source / entry['file']).read_bytes())
    for entry in meta['empty_patches'].values():
        entry['bytes'] = finish(*(entry[key] for key in ('file', 'x', 'y', 'w', 'h')))
    for entry in meta['leds'].values():
        put(entry['file'], (source / entry['file']).read_bytes())
    meta['dither6'] = {
        'method': NOISE_METHOD,
        'encode': '(q<<2)|(q>>4)',
        'layers': 'bases + NORMAL patch RGB (masks / LEDs / alpha linear)',
        'source_pack_id': meta['pack_id'],
    }
    meta['pack_id'] = identity.hexdigest()
    manifest = json.dumps(meta, indent=1, ensure_ascii=False)
    (dest / 'manifest.json').write_text(manifest, encoding='utf-8', newline='\r\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    refinish(args.source, args.dest)
