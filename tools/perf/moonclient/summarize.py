"""Summarize paired whole-core CPU samples without mixing incomplete arms."""

import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def pct(rows, key, hz):
    return 100 * (rows[-1]['ticks'][key] - rows[0]['ticks'][key]) / (hz * (rows[-1]['t'] - rows[0]['t']))


def rate(rows, count):
    return count / (rows[-1]['t'] - rows[0]['t'])


arms = defaultdict(list)
metadata, counts = {}, {}
restored = None
with open(sys.argv[1]) as source:
    for line in source:
        row = json.loads(line)
        if 'ticks' in row:
            arms[row['arm']].append(row)
        elif 'counts' in row:
            counts[row['arm']] = row['counts']
        elif 'arm' in row:
            metadata[row['arm']] = row
        else:
            restored = row.get('restored')

keys = ('moon', 'ui', 'gklib', 'fake', 'gkapi', 'camera', 'camera_monitor')
default_hz = int(sys.argv[2]) if len(sys.argv) > 2 else 100
print('| Arm | ' + ' | '.join(keys) + ' | Min available KiB | WebSockets |')
print('| --- | ' + ' | '.join('---' for _ in (*keys, None, None)) + ' |')
for arm, rows in arms.items():
    if arm not in counts or len(rows) < 25:
        print(f'Incomplete arm {arm} ({len(rows)} samples)')
        continue
    values = []
    hz = metadata[arm].get('tick_hz', default_hz)
    for key in keys:
        if key not in rows[0]['ticks']:
            values.append('—')
            continue
        intervals = sorted(pct(rows[i:i + 2], key, hz) for i in range(len(rows) - 1))
        med, p95 = statistics.median(intervals), intervals[math.ceil(len(intervals) * .95) - 1]
        values.append(f'{pct(rows, key, hz):.2f}% ({med:.2f}/{p95:.2f})')
    print(f'| {arm} | ' + ' | '.join(values) +
          f" | {min(r['mem'] for r in rows)} | {metadata[arm]['sockets']} |")
print()
for arm, values in counts.items():
    print(arm, values)
if restored is None:
    verification = Path(sys.argv[1]).with_name('restore-verified.log')
    if verification.is_file():
        print('Runner readiness timed out. Separate verification:')
        print(verification.read_text().strip())
    else:
        print('Deployed app restoration unverified in this log')
else:
    print('Deployed app restored:', restored)

key = 'forward /printer/objects/query'
for active in ('old-home', 'old-home-repeat'):
    if not {active, 'cached-status', 'cached-all'} <= counts.keys():
        continue
    hz = metadata[active].get('tick_hz', default_hz)
    active_cpu = pct(arms[active], 'moon', hz)
    status_cpu = pct(arms['cached-status'], 'moon', hz)
    all_cpu = pct(arms['cached-all'], 'moon', hz)
    removed = rate(arms[active], counts[active].get(key, 0)) - rate(
        arms['cached-status'], counts['cached-status'].get(key, 0))
    if removed > 0:
        print(f'{active}: {1000 * (active_cpu - status_cpu) / (100 * removed):.1f} ms CPU per broad status GET, '
              f'{active_cpu - all_cpu:.2f} Moonraker CPU points from all forwards')
