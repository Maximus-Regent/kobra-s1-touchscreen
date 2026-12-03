"""Summarize completed or partial interleaved panel measurements."""

import json
from pathlib import Path
from statistics import median
import sys

out = Path(sys.argv[1] if len(sys.argv) > 1 else 'results/integ-panel')


def percentile(values, fraction):
    values = sorted(values)
    return values[min(len(values) - 1, int(fraction * len(values)))]


for path in sorted(out.glob('*.walk.jsonl')):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if not rows:
        print(path.stem, 'no observed screens')
        continue
    memory = [row['rss'] for row in rows]
    cpu = [sample for row in rows for sample in row['cpu_ms']]
    wall = [sample for row in rows for sample in row['wall_ms']]
    result = dict(arm=path.name.split('.')[0], steps=len(rows), last=rows[-1]['step'],
                  rss_home=rows[0]['rss'], rss_end=rows[-1]['rss'], rss_peak=max(memory),
                  hwm=max(row['hwm'] for row in rows), available=min(row['available'] for row in rows),
                  frames=len(cpu))
    if cpu:
        result.update(cpu_median=round(median(cpu), 2), cpu_p95=round(percentile(cpu, .95), 2),
                      wall_median=round(median(wall), 2), wall_p95=round(percentile(wall, .95), 2))
    print(json.dumps(result))
if (out / 'health.tsv').is_file():
    available = [int(line.split()[1]) for line in (out / 'health.tsv').read_text().splitlines()]
    if available:
        print('Session minimum MemAvailable:', min(available), 'KiB')
