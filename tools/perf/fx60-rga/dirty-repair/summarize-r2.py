"""Extract one phase breakdown per rail tap from local or panel app logs."""

from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


def timing(samples):
    samples = sorted(samples)
    if not samples:
        return None
    return {'count': len(samples), 'p50': median(samples), 'p95': samples[ceil(len(samples) * .95) - 1]}


phases = ('projection_ms', 'clip_ms', 'sync_ms', 'full_ms', 'total_ms')
press_phases = ('projection_cpu_ms', 'press_projection_ms', 'press_projection_cpu_ms',
                'press_clip_ms', 'press_sync_ms', 'press_total_ms')
taps = []
for path in sys.argv[1:]:
    with Path(path).open(encoding='utf-8') as stream:
        for line in stream:
            if 'rail prep tab=' not in line:
                continue
            fields = dict(field.split('=', 1) for field in line.split('rail prep ', 1)[1].split())
            fields.update({phase: float(fields[phase]) for phase in phases + press_phases if phase in fields})
            fields['tap_ns'] = int(fields['tap_ns'])
            taps.append(fields)

if not taps:
    raise SystemExit('Supply an app log containing rail prep records')

# Retain zeros in the per-tap data for phases that were skipped.
print(json.dumps({
    'taps': len(taps),
    'effects': Counter(tap['effect'] for tap in taps),
    'reasons': Counter(tap['reason'] for tap in taps),
    'fallbacks': Counter(tap['fallback'] for tap in taps if tap['fallback'] != 'none'),
    'timing': {phase: timing(tap[phase] for tap in taps
                             if phase in tap and (tap[phase] or phase == 'total_ms'))
               for phase in phases + press_phases if any(phase in tap for tap in taps)},
    'records': taps,
}, indent=2))
