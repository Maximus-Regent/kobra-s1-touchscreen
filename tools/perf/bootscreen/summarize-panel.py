#!/usr/bin/env python3
"""Summarize the one panel run and validate the frozen framebuffer hero."""
import csv
import hashlib
import json
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
PANEL = HERE / 'panel'
if (PANEL / 'result').read_text().strip() != '0':
    raise SystemExit('panel run failed; inspect session.log and player.log')
with (PANEL / 'measure.tsv').open() as source:
    samples = list(csv.DictReader(source, delimiter='\t'))
clock = int((PANEL / 'hz').read_text())
elapsed = float(samples[-1]['uptime_s']) - float(samples[0]['uptime_s'])
cpu = (int(samples[-1]['cpu_ticks']) - int(samples[0]['cpu_ticks'])) / clock
image = Image.open(PANEL / 'handoff.png').convert('RGB').crop((104, 52, 440, 480))
digest = hashlib.sha256(image.convert('RGBA').tobytes('raw', 'BGRA')).hexdigest()
version, index, _, _, expected = (PANEL / 'handoff.txt').read_text().split()
assert version == 'v1' and expected == digest, 'panel readback disagreed with the last player frame'
summary = {
    'samples': len(samples), 'elapsed_s': round(elapsed, 2), 'cpu_s': cpu,
    'cpu_percent_one_core': round(100 * cpu / elapsed, 2),
    'peak_rss_kib': max(int(s['hwm_kib']) for s in samples),
    'peak_anon_rss_kib': max(int(s['anon_kib']) for s in samples),
    'peak_file_rss_kib': max(int(s['file_kib']) for s in samples),
    'minimum_available_kib': min(int(s['available_kib']) for s in samples),
    'panel_frozen_frame': int(index), 'panel_hero_digest_matches': True,
}
(PANEL / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))
