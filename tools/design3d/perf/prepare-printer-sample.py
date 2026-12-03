"""Build a contiguous host fixture from the renderer's sampled angles."""
from pathlib import Path
import json
import os
import shutil
import sys


track = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(track / 'tools'))
from pack_frames import asset_path, pack


sample = track / 'look' / 'printer_sample'
out = track / 'perf' / 'printer-sample'
manifest = json.loads((sample / 'manifest.json').read_text(encoding='utf-8'))
indices = manifest.get('sample_of_frames', [row['index'] for row in manifest['frames']])
assert len(indices) >= 2 and indices[0] == 0
source = Path(os.environ.get('KOBRA_PRINTER_SAMPLE_SOURCE', sample))
if source != sample:
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
by_index = {row['index']: row for row in manifest['frames']}
frames = [by_index[index] for index in indices]
packed = manifest.get('format') == 'xrgb8888-zlib'
dest = out / ('packed' if packed else 'source')
for index, row in enumerate(frames):
    row['source_index'] = row['index']
    row['index'] = index
    for variant in ('light_on', 'light_off'):
        layers = row.get('filament', {}).get(variant, {})
        for name in (row[variant], *(rect['file'] for rect in layers.values())):
            path = asset_path(name)
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, target)
manifest.update(frames=frames, frame_count=len(frames), step_deg=360 / len(frames), sample_of_frames=indices)
(dest / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
if not packed:
    pack(dest, out / 'packed', 'xrgb8888-zlib', 'a8-zlib', None, False)
