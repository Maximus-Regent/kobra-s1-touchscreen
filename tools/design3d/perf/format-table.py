"""Tabulate the standalone benchmark's JSON lines, including flash projections."""
import json
import sys
from pathlib import Path


def pair(values):
    return ' / '.join(f'{value:.2f}' for value in values) if values else '—'


print('| Format | Load and set (ms) | Decode (ms) | Draw and flush (ms) | FPS | CPU | RSS start / end / peak (KiB) | Two variants + masks (MB) |')
print('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
for line in Path(sys.argv[1]).read_text().splitlines():
    if not line.startswith('{'):
        continue
    row = json.loads(line)
    label = row['format']
    if row['cache_frames']:
        label += ' cache hot' if row['hot'] else ' cache sweep'
    if row['mask']:
        label += ' + ' + row['mask']
    rss = row['rss_kib']
    assets = (sum(row['bytes_72'].values()) + row['mask_bytes_72']) / 1_000_000
    print(f"| {label} | {pair(row['ms']['load_show'])} | {pair(row['png_decode_ms'] or row['ms']['inflate'])} | "
          f"{pair(row['ms']['refr_now'])} | {row['fps']:.2f} | {row['cpu_pct']:.1f}% | "
          f"{rss[0]:,} / {rss[1]:,} / {rss[3]:,} | {assets:.2f} |")
