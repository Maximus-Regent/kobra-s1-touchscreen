"""Summarize paired panel samples without dropping timeouts from the denominator."""
import json
import math
from pathlib import Path
import statistics
import sys

samples = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
print('| Arm | Condition | Metric | Complete/attempts | Median / p95 (ms) | Min–max (ms) |')
print('| --- | --- | --- | ---: | ---: | ---: |')
for arm in ('A', 'B', 'A1', 'B1', 'B2', 'A2'):
    for phase in ('first', 'cold', 'warm'):
        rows = [row for row in samples if row.get('arm', '').startswith(arm) and row.get('phase') == phase]
        if not rows:
            continue
        names = [('complete_from_release_ms', 'Release → complete'), ('complete_from_down_ms', 'Down → complete')]
        if phase == 'first':
            names.insert(0, ('cards_from_release_ms', 'Release → cards'))
        for key, name in names:
            good = sorted(row[key] for row in rows if row[key] is not None)
            if not good:
                summary = spread = '—'
            else:
                rank = math.ceil(.95 * len(rows))
                tail = f'{good[rank - 1]:.2f}' if rank <= len(good) else 'censored'
                summary = f'{statistics.median(good):.2f} / {tail}'
                spread = f'{good[0]:.2f}–{good[-1]:.2f}'
            print(f'| {arm} | {phase} | {name} | {len(good)}/{len(rows)} | {summary} | {spread} |')

health = [row['mem_available_kib'] for row in samples if 'mem_available_kib' in row]
if health:
    print(f'\nLowest sampled MemAvailable {min(health)} KiB.')
