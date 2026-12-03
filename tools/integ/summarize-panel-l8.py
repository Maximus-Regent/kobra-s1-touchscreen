"""Summarize paired scanout latency and device resource samples."""
from collections import defaultdict
import json
import math
from pathlib import Path
import statistics
import sys


out = Path(sys.argv[1])
rows = [json.loads(line) for line in (out / 'metrics.jsonl').read_text().splitlines()]
arms = defaultdict(list)
for row in rows:
    if row.get('run', '')[:1] in {'A', 'B', 'C'}:
        arms[row['run'][0]].append(row)


def stats(rows, kind, col):
    samples = [row['result'].get(col) if row['result'] else None
               for row in rows if row['kind'] == kind]
    valid = sorted(x for x in samples if x is not None)
    n = len(samples)
    p95_index = math.ceil(.95 * n) - 1
    if not samples:
        return '— (no attempts)'
    if not valid:
        return f'— ({n} misses)'
    pct = f'{valid[p95_index]:.1f}' if p95_index < len(valid) else 'censored'
    return f'{statistics.median(valid):.1f} / {pct} ({len(valid)}/{n})'


print('| Arm | Samples across | Press ms median / p95 | Tab ms median / p95 | Files cards ms median / p95 | Files complete ms median / p95 | Home idle CPU | Peak RSS KiB | Min MemAvailable KiB |')
print('| --- | --- | --- | --- | --- | --- | --- | --- | --- |')
for name, sample in sorted(arms.items()):
    init = next((row for row in sample if row['kind'] == 'started'), None)
    label = f"{name} {init['source']} at {init['nice']}" if init else name
    run_count = sum(row['kind'] == 'started' for row in sample)
    idle = next((row for row in sample if row['kind'] == 'idle'), None)
    idle_text = f"{idle['cpu_pct']:.2f}% over {idle['seconds']:.1f} s" if idle else '—'
    rss = max((row['rss_kib'] for row in sample if row.get('rss_kib') is not None), default='—')
    free = min((row['mem_available_kib'] for row in sample if row.get('mem_available_kib') is not None), default='—')
    print(f"| {label} | {run_count} runs | {stats(sample, 'tab', 'first_ms')} | "
          f"{stats(sample, 'tab', 'destination_ms')} | {stats(sample, 'files', 'cards_ms')} | "
          f"{stats(sample, 'files', 'destination_ms')} | {idle_text} | {rss} | {free} |")

print('\nPress is from down. Tab and Files completion are from release. Counts are valid observations per attempt.')
print('Medians use valid observations. P95 includes misses as censored observations.')

print('\n| Run | Press ms median / p95 | Tab ms median / p95 | Files first cards ms median / p95 | Files complete ms median / p95 |')
print('| --- | --- | --- | --- | --- |')
for init in (row for row in rows if row.get('run', '')[:1] in arms and row['kind'] == 'started'):
    name = init['run']
    sample = [row for row in arms[name[0]] if row['run'] == name]
    print(f"| {name} | {stats(sample, 'tab', 'first_ms')} | {stats(sample, 'tab', 'destination_ms')} | "
          f"{stats(sample, 'files', 'cards_ms')} | {stats(sample, 'files', 'destination_ms')} |")
