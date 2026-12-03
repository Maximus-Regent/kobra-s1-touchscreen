"""Summarize matched panel sub-runs. Missing responses count against the p95."""
from collections import defaultdict
import csv
import math
from pathlib import Path
import re
from statistics import median


EVIDENCE = Path(__file__).resolve().parent / 'evidence'


def latency(samples):
    seen = [v for v in samples if math.isfinite(v)]
    if not samples or not seen:
        return 'none'
    p95 = sorted(samples)[math.ceil(.95 * len(samples)) - 1]
    return (f'n={len(samples)} miss={len(samples) - len(seen)} '
            f'p50={median(samples):.2f} p95={p95:.2f} '
            f'observed range={min(seen):.2f}–{max(seen):.2f} ms')


arms = defaultdict(list)
replays = defaultdict(list)
for label in ('base1', 'candidate1', 'base2', 'candidate2'):
    group = label[:-1]
    path = EVIDENCE / f'{label}.lat'
    if path.exists():
        rows = re.findall(r'^rep \d+ (MISS|[\d.]+) fb=\d+', path.read_text(), re.MULTILINE)
        samples = [math.inf if v == 'MISS' else float(v) for v in rows]
        arms[group].extend(samples)
        print(label, latency(samples))
    path = EVIDENCE / f'{label}.csv'
    if path.exists():
        with path.open() as f:
            replays[group].extend(csv.DictReader(f))

for group in ('base', 'candidate'):
    print(group, latency(arms[group]))
    moves = [r for r in replays[group] if r['expected_click'] == '0']
    flings = [r for r in replays[group] if 'fling' in r['trace']]
    print(group, 'accidental clicks', sum(int(r['actual_click']) for r in moves), '/', len(moves),
          'fling targets', sum(r['actual_page'] == r['requested_page'] for r in flings), '/', len(flings))
