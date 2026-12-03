#!/usr/bin/env python3
"""Summarize one interleaved startup hold. Keep timeouts visible."""
import json
import math
from pathlib import Path
from statistics import median
import sys


log = Path(sys.argv[1])
samples = [json.loads(line) for line in log.read_text().splitlines() if line.startswith('{')]
for arm in ('base', 'candidate'):
    trials = [row for row in samples if row['arm'] == arm and not row['profile']]
    times = sorted(row['home_ms'] for row in trials if not row.get('timeout'))
    if not times:
        print('%s no measured Home scanouts (%d trials)' % (arm, len(trials)))
        continue
    p95_rank = math.ceil(.95 * len(trials)) - 1
    p95 = '%.1f ms' % times[p95_rank] if p95_rank < len(times) else 'greater than timeout'
    floor = min(row['lowest_kib'] for row in trials if 'lowest_kib' in row)
    print('%s n=%d/%d median=%.1f ms p95=%s range=%.1f–%.1f ms MemAvailable=%.1f MiB' %
          (arm, len(times), len(trials), median(times), p95, times[0], times[-1], floor / 1024))
    placed = [row for row in trials if 'ui_nice_at_home' in row]
    if placed:
        def rate(name):
            return median(row[name] * 1000 / row['home_ms'] for row in placed)

        nices = sorted({row['ui_nice_at_home'] for row in placed})
        print(f'  UI niceness at Home {nices}, gklib voluntary {rate("gklib_voluntary_switches"):.1f}/s,'
              f' involuntary {rate("gklib_involuntary_switches"):.1f}/s,'
              f' timer warnings {sum(row["gklib_timer_warnings"] for row in placed)}')
        lags = [row for row in placed if 'timer_probe_p95_ms' in row]
        if lags:
            print(f'  Timer proxy per-launch p95 median {median(row["timer_probe_p95_ms"] for row in lags):.3f} ms,'
                  f' max observed {max(row["timer_probe_max_ms"] for row in lags):.3f} ms')
        elif 'timer_probe_error' in placed[0]:
            print('  Timer proxy unavailable:', placed[0]['timer_probe_error'])

for row in samples:
    if row['profile']:
        print('%s profiled %.1f ms, first tap %s' % (row['arm'], row.get('home_ms', float('nan')),
                                                  row.get('first_tap_navigated', 'unmeasured')))
