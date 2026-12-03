"""Build and verify a synthetic printer-only pack before the renderer sample arrives."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
import json
import os
import shutil
import sys
import tempfile
import zlib

from PIL import Image


track = Path(__file__).resolve().parents[1]
fixture = track / 'perf' / 'printer-fixture'
source, packed, cache = (fixture / name for name in ('source', 'packed', 'cache'))
sys.path[:0] = [str(track), str(track / 'tools')]
sys.modules['lvgl'] = SimpleNamespace(COLOR_FORMAT=SimpleNamespace(XRGB8888=17))
from hero3d import _Assets, _read_into, loaded_filament_color
from hero_tint import generate, inflate, load_manifest
from pack_frames import pack


WIDTH, HEIGHT = 336, 428
VARIANTS = ('light_on', 'light_off')
RGB = (0x52, 0x5b, 0xde)
ALPHAS = (0, 1, 127, 128, 252, 253, 254, 255)


def write_image(name, image):
    target = source / name
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target)


frames = []
for i in range(2):
    row = dict(index=i, filament={})
    for v, variant in enumerate(VARIANTS):
        row[variant] = f'{variant}/f{i:03}.png'
        write_image(row[variant], Image.new('RGB', (WIDTH, HEIGHT), (39 + v * 15, 55 + i * 21, 183)))
        layers = row['filament'][variant] = {}
        if i == 0 and v == 1:
            del row['filament'][variant]
            continue
        if i == 0 or v == 1:
            name = f'filament/{variant}-p{i}.png'
            pixels = bytes(c for a in ALPHAS for c in (15, 24, 35, a))
            write_image(name, Image.frombytes('RGBA', (8, 1), pixels))
            layers['patch'] = dict(file=name, x=96, y=125, w=8, h=1)
        if i == 0 or v == 0:
            name = f'filament/{variant}-m{i}.png'
            write_image(name, Image.frombytes('L', (8, 1), bytes(reversed(ALPHAS))))
            layers['mask'] = dict(file=name, x=98, y=125, w=8, h=1)
    frames.append(row)
(source / 'manifest.json').write_text(json.dumps(dict(version=2, width=WIDTH, height=HEIGHT,
                                                      frame_count=2, step_deg=180, frames=frames)))
pack(source, packed, 'xrgb8888-zlib', 'a8-zlib', None, False)

original_stat = os.stat


def stat(path, *args, **kwargs):
    if str(path).startswith(str(packed)):
        raise AssertionError(f'unexpected startup stat: {path}')
    return original_stat(path, *args, **kwargs)


with patch('os.stat', stat):
    assets = _Assets(packed)
    manifest, frames, identity = load_manifest(packed)
assert assets.identity == identity
assert identity != manifest['pack_id']

digest = hashlib.sha256(b'kobra-hero-pack-v1\0')
for row in frames:
    encoded = [(row[v], row['bytes'][v]) for v in VARIANTS]
    for v in VARIANTS:
        encoded.extend((r['file'], r['bytes']) for r in row['filament'].get(v, {}).values())
    for name, size in encoded:
        payload = (packed / name).read_bytes()
        assert len(payload) == size
        digest.update(name.encode() + b'\0' + hashlib.sha256(payload).digest())
assert digest.hexdigest() == manifest['pack_id']

with tempfile.TemporaryDirectory(dir=fixture) as directory:
    legacy = Path(directory)
    shutil.copytree(packed, legacy, dirs_exist_ok=True)
    older = {key: value for key, value in manifest.items() if key != 'pack_id'}
    (legacy / 'manifest.json').write_text(json.dumps(older))
    assert _Assets(legacy).identity == load_manifest(legacy)[2]
    rect = frames[0]['filament']['light_on']['patch']
    file = legacy / rect['file']
    file.write_bytes(file.read_bytes()[:-1])
    for read in (lambda: _read_into(file, memoryview(bytearray(rect['bytes'])), rect['bytes']),
                 lambda: inflate(file, rect['w'] * rect['h'] * 4, rect['bytes'])):
        try:
            read()
        except ValueError:
            pass
        else:
            raise AssertionError('truncated strand patch accepted')

parse = lambda s: int(s.lstrip('#')[:6], 16)
mmu = dict(filament='Loaded', gate=0, gate_status=[1, 0, 1], gate_color=['525BDEFF', 'F2F2EE', ''])
assert loaded_filament_color(mmu, parse) == 0x525bde
for state in (dict(mmu, filament='Unloaded'), dict(mmu, filament='Unknown'), dict(mmu, gate=-1),
              dict(mmu, gate=1), dict(mmu, gate=2)):
    assert loaded_filament_color(state, parse) is None

generate(packed, cache, '525bde')


def mix(source, dest, alpha):
    if alpha == 0:
        return dest
    if alpha >= 253:
        return source
    return (source * alpha + dest * (255 - alpha)) >> 8


def reference(row, variant):
    pixels = bytearray(zlib.decompress((packed / row[variant]).read_bytes()))
    for kind, rect in row['filament'].get(variant, {}).items():
        raw = zlib.decompress((packed / rect['file']).read_bytes())
        for j in range(rect['w']):
            start = ((rect['y'] * WIDTH) + rect['x'] + j) * 4
            for channel, tint in enumerate(reversed(RGB)):
                dest = pixels[start + channel]
                if kind == 'patch':
                    output = mix(raw[4 * j + channel], dest, raw[4 * j + 3])
                else:
                    output = mix(min(255, dest + tint), dest, (raw[j] * 255) >> 8)
                pixels[start + channel] = output
    return pixels


for i, row in enumerate(frames):
    for variant in VARIANTS:
        actual = zlib.decompress((cache / '525bde' / variant / f'f{i:03}.z').read_bytes())
        assert actual == reference(row, variant), (i, variant)
print('no startup asset stats, legacy and truncation checks passed, cached pixels match normal + additive reference')
