"""Build opaque printer frames with the loaded filament already composited."""
import json
import os
import re
import time
import zlib
from functools import lru_cache
from pathlib import Path

import hero_codec
from turntable import pack_geometry


VARIANTS = ('light_on', 'light_off')
MIN_AVAILABLE_KIB = 68 * 1024
RUN_MIN_AVAILABLE_KIB = 66 * 1024
CHILD_MIN_AVAILABLE_KIB = 63 * 1024
PYTHON_MIN_AVAILABLE_KIB = 74 * 1024
SIGNATURE = re.compile(r'[0-9a-f]{6}\Z')
COMPRESSION_LEVEL = 3


def available_kib():
    with open('/proc/meminfo', encoding='ascii') as handle:
        for line in handle:
            if line.startswith('MemAvailable:'):
                return int(line.split()[1])
    return 0


def asset_key(manifest, stats):
    if 'pack_id' in manifest:
        pack_id = manifest['pack_id']
        if not isinstance(pack_id, str) or not re.fullmatch(r'[0-9a-f]{64}', pack_id):
            raise ValueError('invalid pack_id')
    import hashlib

    # Include codec and content metadata (including LZ4 CRCs), even with a publisher pack ID.
    identity = hashlib.sha256(b'lvgl-argb8888-additive-v2\0')
    if manifest['format'].lower() == 'xrgb8888-lz4':
        # Rebuild any HC9 tint cache while preserving the identity of existing zlib caches.
        identity.update(b'lz4-fast-v1\0')
    identity.update(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode())
    identity.update(json.dumps(sorted(stats.items()), separators=(',', ':')).encode())
    return identity.hexdigest()


def frame_name(row, variant, codec='z'):
    return row.get(variant, f"{variant}/f{row['index']:03d}.{codec}")


def frame_order(count):
    yield 0
    for i in range(1, (count + 1) // 2):
        yield i
        yield count - i
    if count % 2 == 0:
        yield count // 2


def worker_plan(assets, stream):
    """Send the validated, rest-first asset entries to the native child."""
    from struct import pack

    for index in frame_order(assets.count):
        bases, layers, checksums, _, _ = assets.frame(index)
        for light in (1, 0):
            stream.write(pack('<II', index, light))
            if assets.codec == 'lz4':
                stream.write(pack('<I', checksums[light]))
            path, size = bases[light]
            base = (path, 0, 0, assets.width, assets.height, size)
            for entry in (base, *layers[light]):
                if entry is None:
                    stream.write(pack('<I', 0))
                    continue
                path, x, y, width, height, size = entry
                name = os.fsencode(path)
                stream.write(pack('<IIIIII', len(name), size, x, y, width, height))
                stream.write(name)
    stream.seek(0)


def worker_command(binary, assets, cache, signature, parent):
    return ['nice', '-n', '19', str(binary), str(cache), signature, assets.identity,
            str(assets.width), str(assets.height), str(assets.count), str(parent),
            *(['lz4'] if assets.codec == 'lz4' else [])]


@lru_cache(maxsize=12)
def channel_table(color):
    # lv_draw_sw_blend_to_rgb888.c, argb8888_image_blend / blend_non_normal_pixel.
    # Recolor opacity 255 replaces source RGB. Effective alpha is LV_OPA_MIX2(a, 255).
    # ADDITIVE saturates before lv_color_24_24_mix, whose opaque cutoff is LV_OPA_MAX (253).
    identity = bytes(range(256))
    added = bytes(min(dst + color, 255) for dst in range(256))
    lookup = [identity, identity]
    for alpha in range(2, 254):
        mix = (alpha * 255) >> 8
        inverse = 255 - mix
        lookup.append(bytes((src * mix + dst * inverse) >> 8 for dst, src in enumerate(added)))
    lookup.extend((added, added))
    return tuple(lookup)


def composite(pixels, width, mask, alpha, tables):
    x, y, w, h = (mask[key] for key in ('x', 'y', 'w', 'h'))
    blue, green, red = tables
    for row in range(h):
        offset = ((y + row) * width + x) * 4
        alphas = alpha[row * w:(row + 1) * w]
        for pixel, opacity in zip(range(offset, offset + w * 4, 4), alphas):
            if opacity > 1:
                pixels[pixel] = blue[opacity][pixels[pixel]]
                pixels[pixel + 1] = green[opacity][pixels[pixel + 1]]
                pixels[pixel + 2] = red[opacity][pixels[pixel + 2]]


def composite_patch(pixels, width, rect, patch):
    x, y, w, h = (rect[key] for key in ('x', 'y', 'w', 'h'))
    for row in range(h):
        offset = ((y + row) * width + x) * 4
        src = row * w * 4
        for pixel in range(offset, offset + w * 4, 4):
            alpha = patch[src + 3]
            if alpha >= 253:
                pixels[pixel:pixel + 3] = patch[src:src + 3]
            elif alpha:
                inverse = 255 - alpha
                pixels[pixel] = (patch[src] * alpha + pixels[pixel] * inverse) >> 8
                pixels[pixel + 1] = (patch[src + 1] * alpha + pixels[pixel + 1] * inverse) >> 8
                pixels[pixel + 2] = (patch[src + 2] * alpha + pixels[pixel + 2] * inverse) >> 8
            src += 4


def inflate(path, expected, packed_size=None, codec='z', checksum=None):
    with path.open('rb') as handle:
        encoded = handle.read(packed_size + 1 if packed_size is not None else hero_codec.encoded_limit(expected, codec) + 1)
    if packed_size is not None and len(encoded) != packed_size:
        raise ValueError(f'asset length changed: {path}')
    if codec == 'lz4':
        import ctypes as c

        if len(encoded) > hero_codec.encoded_limit(expected, codec):
            raise ValueError(f'oversized LZ4 asset {path}')
        hero_codec.verify_crc(encoded, checksum)
        pixels = bytearray(expected)
        hero_codec.decode(c.c_char_p(encoded), len(encoded), (c.c_uint8 * expected).from_buffer(pixels), expected)
        return pixels
    inflater = zlib.decompressobj()
    pixels = inflater.decompress(encoded, expected + 1)
    if len(pixels) != expected or not inflater.eof or inflater.unused_data:
        raise ValueError(f'invalid zlib asset {path}')
    return pixels


def load_manifest(root):
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    codec = hero_codec.BASE_EXT.get(manifest['format'].lower())
    if codec not in ('z', 'lz4'):
        raise ValueError('tint worker requires compressed XRGB8888 base frames')
    width, height, count, _ = pack_geometry(manifest)
    frames = sorted(manifest['frames'], key=lambda row: row['index'])
    if [row['index'] for row in frames] != list(range(count)):
        raise ValueError('invalid frame indices')
    stats = {}
    packed = 'pack_id' in manifest

    def record(name, size, limit):
        if not name or name.startswith('/') or '\\' in name or '..' in name.split('/'):
            raise ValueError(f'invalid asset path {name}')
        if not packed:
            attrs = (root / name).stat()
            size = attrs.st_size
            stats[name] = (size, attrs.st_mtime_ns)
        if type(size) is not int or not 0 < size <= limit:
            raise ValueError(f'invalid asset size for {name}')

    for row in frames:
        if 'spool_masks' in row or 'empty_patches' in row:
            raise ValueError('Home requires the printer-only asset pack')
        for variant in VARIANTS:
            hero_codec.frame_crc(row, variant, codec)
            record(frame_name(row, variant, codec), row.get('bytes', {}).get(variant),
                   hero_codec.encoded_limit(width * height * 4, codec))
            layers = row.get('filament', {}).get(variant, {})
            for kind, bpp in (('patch', 4), ('mask', 1)):
                rect = layers.get(kind)
                if rect is None:
                    continue
                x, y, w, h = (rect[key] for key in ('x', 'y', 'w', 'h'))
                if not (0 <= x < x + w <= width and 0 <= y < y + h <= height):
                    raise ValueError(f'invalid filament {kind} rectangle')
                record(rect['file'], rect.get('bytes'), w * h * bpp + 4096)
    return manifest, frames, asset_key(manifest, stats)


def atomic_write(path, payload):
    staging = path.with_name(path.name + '.tmp')
    staging.write_bytes(payload)
    os.replace(staging, path)


def remove_generated(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        import shutil

        shutil.rmtree(path)


def generate(root, cache, sig):
    import fcntl
    import resource

    key = sig.lower()
    if key == 'none':
        return
    if not SIGNATURE.fullmatch(key):
        raise ValueError('expected one six-digit RGB color or none')
    parent = int(os.environ.get('KOBRA_TINT_PARENT', '0'))
    start, cpu = time.monotonic(), time.process_time()
    minimum_available = available_kib()
    if minimum_available < PYTHON_MIN_AVAILABLE_KIB:
        raise InterruptedError('insufficient available memory')
    manifest, frames, identity = load_manifest(root)
    width, height = manifest['width'], manifest['height']
    codec = hero_codec.BASE_EXT[manifest['format'].lower()]
    sized_pack = 'pack_id' in manifest
    color = int(key, 16)
    tables = tuple(channel_table((color >> shift) & 255) for shift in (0, 8, 16))
    cache.mkdir(parents=True, exist_ok=True)
    written = 0
    dest = cache / key
    source = dest / 'source'
    with (cache / '.lock').open('ab') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if dest.exists() and (not source.is_file() or source.read_text().strip() != identity):
            remove_generated(dest)
        dest.mkdir(exist_ok=True)
        atomic_write(source, (identity + '\n').encode())
        for variant in VARIANTS:
            (dest / variant).mkdir(exist_ok=True)
        for index in frame_order(len(frames)):
            if parent and os.getppid() != parent:
                raise InterruptedError('parent app exited')
            row = frames[index]
            pending = [(variant, dest / variant / f'f{index:03d}.{codec}') for variant in VARIANTS]
            pending = [(variant, path) for variant, path in pending if not path.is_file()]
            if not pending:
                continue
            for variant, path in pending:
                if parent and os.getppid() != parent:
                    raise InterruptedError('parent app exited')
                minimum_available = min(minimum_available, available_kib())
                if minimum_available < CHILD_MIN_AVAILABLE_KIB:
                    raise InterruptedError('insufficient available memory')
                pixels = inflate(root / frame_name(row, variant, codec), width * height * 4,
                                 row['bytes'][variant] if sized_pack else None, codec,
                                 hero_codec.frame_crc(row, variant, codec))
                if codec == 'z':
                    pixels = bytearray(pixels)
                layers = row.get('filament', {}).get(variant, {})
                patch = layers.get('patch')
                mask = layers.get('mask')
                if patch is not None:
                    data = inflate(root / patch['file'], patch['w'] * patch['h'] * 4,
                                   patch['bytes'] if sized_pack else None)
                    composite_patch(pixels, width, patch, data)
                if mask is not None:
                    alpha = inflate(root / mask['file'], mask['w'] * mask['h'],
                                    mask['bytes'] if sized_pack else None)
                    composite(pixels, width, mask, alpha, tables)
                if codec == 'lz4':
                    block = hero_codec.encode_block(pixels)
                    payload = block + zlib.crc32(block).to_bytes(4, 'little')
                else:
                    payload = zlib.compress(pixels, COMPRESSION_LEVEL)
                atomic_write(path, payload)
                written += 1
        atomic_write(dest / 'complete', (identity + '\n').encode())
        for path in cache.iterdir():
            if path != dest and SIGNATURE.fullmatch(path.name):
                remove_generated(path)
    elapsed = time.monotonic() - start
    cpu = time.process_time() - cpu
    print(json.dumps(dict(frames_written=written, wall_s=round(elapsed, 3), cpu_s=round(cpu, 3),
                          cpu_pct=round(cpu * 100 / elapsed, 1), seconds_per_frame=round(elapsed / written, 4) if written else None,
                          peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          min_available_kib=minimum_available)), flush=True)


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets_dir', type=Path)
    parser.add_argument('cache_dir', type=Path)
    parser.add_argument('sig')
    args = parser.parse_args()
    try:
        generate(args.assets_dir, args.cache_dir, args.sig)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, zlib.error) as exc:
        parser.exit(1, f'hero_tint: {exc}\n')


if __name__ == '__main__':
    main()
