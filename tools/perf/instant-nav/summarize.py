"""Summarize paired scanout measurements without discarding missing taps."""
import json
from pathlib import Path
from statistics import median
import sys


root = Path(sys.argv[1])
groups = {
    'Integration baseline': ('A1', 'A2'),
    'Instant cuts': ('B1', 'B2'),
    'KMS control': ('KMS-control',),
    'FX60 slide': ('FX-slide',),
}


def summary(records, field):
    values = sorted(row[field] for row in records if row[field] is not None)
    if not values:
        return 'unmeasured'
    p95 = values[(len(values) * 95 + 99) // 100 - 1]
    return f'{median(values):.2f} / {p95:.2f} ms ({len(values)}/{len(records)})'


for name, arms in groups.items():
    total = []
    for arm in arms:
        path = root / (arm + '.probe')
        if not path.exists():
            continue
        rows = path.read_text().splitlines()
        records = [json.loads(line) for line in rows if line.startswith('{')]
        total.extend(records)
        print(arm, 'first:', summary(records, 'first'), 'complete:', summary(records, 'done'))
        if arm.startswith('FX') and (root / (arm + '.flips')).exists():
            flips = [json.loads(line)[0] for line in (root / (arm + '.flips')).read_text().splitlines()
                     if line.startswith('[')]
            intervals = []
            for record in records:
                if record['first'] is None or record['done'] is None or 'release_ns' not in record:
                    continue
                start = record['release_ns'] + int(record['first'] * 1e6)
                end = record['release_ns'] + int(record['done'] * 1e6)
                window = [ts for ts in flips if start - 1000 <= ts <= end + 1000]
                intervals.extend((later - earlier) / 1e6 for earlier, later in zip(window, window[1:]))
            if intervals:
                print('  FX flip spacing', round(median(intervals), 2), 'ms median;',
                      sum(value > 19.68 for value in intervals), '/', len(intervals), 'spacings > 1.5 vblanks')
        for line in rows:
            if line.startswith(('idle ', 'STALE_MS ', 'HASH ')):
                print(' ', line)
    print(name, 'first:', summary(total, 'first'), 'complete:', summary(total, 'done'))
