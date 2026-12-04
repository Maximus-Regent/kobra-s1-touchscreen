#!/usr/bin/env python3
"""Compare the loaded scalar or NEON helper to the Python thumbnail pipeline."""
import argparse
import hashlib
import os
from pathlib import Path
import random
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
import files_thumb_pixels as pixels


def randomized(count):
    rng = random.Random(0x4B4F4252)
    for index in range(count):
        limit = 310 if index % 61 == 0 else 64
        sw, sh = (rng.randint(1, limit) for _ in range(2))
        width, height = (rng.randint(1, 96) for _ in range(2))
        band = rng.randrange(height)
        colors = rng.choice((32, 64, 128, 256))
        coverage = ((0, 1, 8, 9, 127, 254, 255), (255,), (0,), (0, 60, 150, 254), tuple(range(256)))
        alphas = coverage[index % len(coverage)]
        raw = bytearray(rng.randbytes(sw * sh * 4))
        for i in range(0, len(raw), 4):
            raw[i] %= colors
            raw[i + 1] = raw[i] if index % 3 == 0 else raw[i + 1] % colors
            raw[i + 2] = raw[i] if index % 3 == 0 else raw[i + 2] % colors
            raw[i + 3] = rng.choice(alphas)
        if index % len(coverage) == 2:
            # An entirely empty tile or a lone pixel that the grid may miss.
            if index % 2 == 0:
                raw[4 * rng.randrange(sw * sh) + 3] = 9
        yield bytes(raw), sw, sh, dict(width=width, height=height, band=band, radius=rng.randrange(9),
                                      background=rng.randrange(1 << 24), outside=rng.randrange(1 << 24))


def parity(cases, scaler):
    pixels.VENDOR_LIB = scaler or ''
    assert (pixels.native_scaler().scale is not None) == bool(scaler)
    digest = hashlib.sha256()
    for index, (raw, sw, sh, geometry) in enumerate(cases):
        with patch.object(pixels, 'native_pixels', return_value=None):
            expected = pixels.convert(raw, sw, sh, visible=lambda: True, **geometry)
        result = pixels.convert(raw, sw, sh, visible=lambda: True, **geometry)
        assert result == expected, (index, sw, sh, geometry)
        digest.update(result)
    return digest.hexdigest()


def check_cancel():
    raw = bytes((16, 22, 30, 128)) * (256 * 256)
    # Allow alpha extraction and histogram sampling, then cancel during flattening.
    progress = iter([True] * 40 + [False])
    try:
        pixels.convert(raw, 256, 256, visible=lambda: True, checkpoint=lambda: next(progress))
    except pixels.FallbackPaused:
        pass
    else:
        raise AssertionError('Thumbnail work ignored cancellation')

    def cancel():
        raise pixels.FallbackPaused

    try:
        pixels.area_downscale(raw, 256, 256, 17, 17, checkpoint=cancel)
    except pixels.FallbackPaused:
        pass
    else:
        raise AssertionError('Area scaler ignored cancellation')

    # With the Python helper, cancel at each checkpoint through alpha
    # scanning, flattening and resampling, including while mmap views exist.
    sw = sh = 64
    raw = bytes((16, 22, 30, 0, 16, 22, 30, 128, 16, 22, 30, 255)) * (sw * sh // 3)
    raw += bytes((16, 22, 30, 128))
    with patch.object(pixels, 'native_pixels', return_value=None):
        for stop in range(300):
            progress = iter(range(stop + 1))
            try:
                pixels.convert(raw, sw, sh, width=40, height=32, band=0, visible=lambda: True,
                               checkpoint=lambda: next(progress) < stop)
            except pixels.FallbackPaused:
                continue
            assert stop > 32
            break
        else:
            raise AssertionError('Thumbnail did not reach the end of the cancellation sweep')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=int, default=1800)
    parser.add_argument('--fixture-bgra', type=Path,
                        help='Optional directory of WIDTHxHEIGHT-*.bgra thumbnail fixtures')
    args = parser.parse_args()
    assert pixels.native_pixels() is not None, 'Build the thumbnail helper and set KOBRA_THUMB_PIXELS_LIB'
    cases = list(randomized(args.cases))
    if args.fixture_bgra:
        for path in sorted(args.fixture_bgra.glob('*.bgra')):
            sw, sh = map(int, path.name.split('-', 1)[0].split('x'))
            cases.append((path.read_bytes(), sw, sh, {}))
        assert len(cases) > args.cases
    digest = parity(cases, os.environ.get('KOBRA_HOST_SWSCALE'))
    check_cancel()
    print(f'{len(cases)} byte-identical thumbnails; SHA-256 {digest}')
