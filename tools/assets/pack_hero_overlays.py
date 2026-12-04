"""Build overlays.pack from a sized Home manifest and its original overlay files."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zlib import crc32

from pack_turntable import asset_path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
from hero_layers import PACK_NAME, ROW, pack_header
from turntable import pack_geometry


def build(root):
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    _, _, count, _ = pack_geometry(manifest)
    frames = sorted(manifest['frames'], key=lambda row: row['index'])
    if [row['index'] for row in frames] != list(range(count)):
        raise ValueError('invalid hero frame indices')
    header = bytearray(pack_header(manifest['pack_id']))
    data_start = len(header) + count * 2 * ROW.size
    data = bytearray()
    for row in frames:
        for light in ('light_off', 'light_on'):
            start = len(data)
            filament = (row.get('filament') or {}).get(light) or {}
            display = (row.get('display') or {}).get(light) or {}
            for group, name in ((filament, 'patch'), (filament, 'mask'),
                                (display, 'gain'), (display, 'uv')):
                entry = group.get(name)
                if entry is not None:
                    path = asset_path(root, entry['file'])
                    payload = path.read_bytes()
                    if not payload or len(payload) != entry['bytes']:
                        raise ValueError(f'invalid hero overlay length: {path}')
                    data.extend(payload)
            checksum = crc32(memoryview(data)[start:])
            header.extend(ROW.pack(data_start + start, len(data) - start, checksum))
    return header + data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='directory containing the layered Home pack')
    args = parser.parse_args()
    payload = build(args.root)
    with TemporaryDirectory(dir=args.root) as temporary:
        staged = Path(temporary) / PACK_NAME
        staged.write_bytes(payload)
        staged.replace(args.root / PACK_NAME)
