"""Make the remaining trial variants on flash from the already staged raw files."""
import json
import shutil
import zlib
from pathlib import Path


packs = Path('/useremain/tmp/design3d/packs')
for fmt in ('xrgb8888', 'rgb565'):
    origin, output = packs / fmt, packs / (fmt + '-zlib')
    manifest = json.loads((origin / 'manifest.json').read_text())
    manifest['format'] = fmt + '-zlib'
    for item in manifest['frames']:
        for variant in ('light_on', 'light_off'):
            source = Path(item[variant])
            packed = source.with_suffix('.z')
            dest = output / packed
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zlib.compress((origin / source).read_bytes(), 6))
            item[variant] = str(packed)
    shutil.copytree(origin / 'spool', output / 'spool', dirs_exist_ok=True)
    (output / 'manifest.json').write_text(json.dumps(manifest))

origin, output = packs / 'xrgb8888-zlib', packs / 'argb-masks'
output.mkdir(exist_ok=True)
for variant in ('light_on', 'light_off'):
    link = output / variant
    if not link.exists():
        link.symlink_to(origin / variant)
manifest = json.loads((origin / 'manifest.json').read_text())
manifest['mask_format'] = 'argb8888'
for item in manifest['frames']:
    for mask in item['spool_masks'].values():
        source = Path(mask['file'])
        packed = source.with_suffix('.argb8888')
        dest = output / packed
        dest.parent.mkdir(parents=True, exist_ok=True)
        alpha = (origin / source).read_bytes()
        result = bytearray(b'\xff' * (4 * len(alpha)))
        result[3::4] = alpha
        dest.write_bytes(result)
        mask['file'] = str(packed)
(output / 'manifest.json').write_text(json.dumps(manifest))
