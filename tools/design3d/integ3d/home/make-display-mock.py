"""Add host-only display layers to the current printer pack."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import zlib


HOME = Path(__file__).resolve().parent
ANCHORS = (
    (-8, .26, ((80, 72), (101, 89), (90, 126), (73, 109))),
    (-6, .53, ((99, 74), (133, 87), (121, 126), (87, 110))),
    (-3, .71, ((119, 77), (171, 88), (164, 128), (111, 116))),
    (-1, .83, ((139, 77), (196, 87), (192, 127), (132, 118))),
    (0, .91, ((149, 78), (208, 87), (203, 126), (141, 117))),
    (9, .95, ((229, 74), (293, 69), (295, 108), (230, 115))),
    (18, .45, ((269, 57), (299, 43), (308, 79), (279, 93))),
    (19, .31, ((273, 54), (296, 42), (305, 77), (282, 92))),
)
VARIANTS = ('light_on', 'light_off')


def projection(index, count):
    relative = index if index < count / 2 else index - count
    for (lo, facing0, corners0), (hi, facing1, corners1) in zip(ANCHORS, ANCHORS[1:]):
        if lo <= relative <= hi:
            t = (relative - lo) / (hi - lo)
            quad = [[a + (b - a) * t for a, b in zip(p, q)] for p, q in zip(corners0, corners1)]
            return facing0 + (facing1 - facing0) * t, quad
    return 0, None


def inverse_bilinear(x, y, quad):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = quad
    a, b, c = x1 - x0, x3 - x0, x2 - x1 - x3 + x0
    d, e, f = y1 - y0, y3 - y0, y2 - y1 - y3 + y0
    u = v = .5
    for _ in range(6):
        error_x, error_y = x0 + a*u + b*v + c*u*v - x, y0 + d*u + e*v + f*u*v - y
        du_x, dv_x = a + c*v, b + c*u
        du_y, dv_y = d + f*v, e + f*u
        determinant = du_x * dv_y - dv_x * du_y
        if abs(determinant) < 1e-8:
            return -1, -1
        u -= (error_x * dv_y - error_y * dv_x) / determinant
        v -= (du_x * error_y - du_y * error_x) / determinant
    return u, v


def bake(quad, width, height):
    x0, y0 = (max(0, math.floor(min(coords))) for coords in zip(*quad))
    x1 = min(width, math.ceil(max(x for x, _ in quad)))
    y1 = min(height, math.ceil(max(y for _, y in quad)))
    gain, uv = bytearray(), bytearray()
    for y in range(y0, y1):
        for x in range(x0, x1):
            u, v = inverse_bilinear(x + .5, y + .5, quad)
            inside = 0 <= u <= 1 and 0 <= v <= 1
            gain.append(200 if inside else 0)
            uv.extend((round(255 * u), round(255 * v)) if inside else (0, 0))
    return (x0, y0, x1 - x0, y1 - y0), gain, uv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    pack, out = args.pack.resolve(), args.out.resolve()
    if pack == out or pack in out.parents or out in pack.parents:
        raise ValueError('mock output must be separate from the source pack')
    manifest = json.loads((pack / 'manifest.json').read_text(encoding='utf-8'))
    if (manifest['frame_count'], manifest['width'], manifest['height']) != (72, 336, 428):
        raise ValueError('the hand-traced quads require the 72-frame v2 pack')
    manifest['display'] = {'texture': [200, 120], 'blend': 'additive', 'uv_bits': 8, 'mock': True}
    out.mkdir(parents=True, exist_ok=True)
    original = out / 'original'
    if not original.exists():
        original.symlink_to(pack, target_is_directory=True)
    if original.resolve() != pack:
        raise ValueError('mock output is linked to a different pack')
    digest = hashlib.sha256(manifest['pack_id'].encode())

    def save(name, data, level=6):
        encoded = zlib.compress(data, level)
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(encoded)
        digest.update(name.encode())
        digest.update(encoded)
        return len(encoded)

    for row in manifest['frames']:
        index = row['index']
        facing, quad = projection(index, manifest['frame_count'])
        if quad:
            rect, gain, uv = bake(quad, manifest['width'], manifest['height'])
            layers = {}
            for kind, data in (('gain', gain), ('uv', uv)):
                name = f'display/f{index:03d}.{kind}.z'
                layers[kind] = dict(file=name, bytes=save(name, data, 9), **dict(zip('xywh', rect)))
            row['display'] = dict(facing=facing, quad=quad, light_on=layers, light_off=layers)

        for light in VARIANTS:
            source = row[light]
            row[light] = f'original/{source}'
            for layer in row.get('filament', {}).get(light, {}).values():
                layer['file'] = f'original/{layer["file"]}'
            if quad:
                x0, y0, w, _ = rect
                pixels = bytearray(zlib.decompress((pack / source).read_bytes()))
                # Approximate a dark screen in the mock. The real base is rendered with emission off.
                for i, opacity in enumerate(gain):
                    if opacity:
                        offset = ((y0 + i // w) * manifest['width'] + x0 + i % w) * 4
                        pixels[offset:offset + 3] = b'\x0c\x09\x08'
                row[light] = source
                row['bytes'][light] = save(source, pixels)
    digest.update(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode())
    manifest['pack_id'] = digest.hexdigest()
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(manifest['pack_id'])


if __name__ == '__main__':
    main()
