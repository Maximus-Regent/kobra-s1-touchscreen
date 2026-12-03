"""Summarize the offline host replay and bracket the panel measurements."""
from collections import Counter, defaultdict
import json
from math import ceil
from pathlib import Path
import re
from statistics import median


HERE = Path(__file__).resolve().parent
RESULTS = HERE / 'results'
PANEL = HERE.parents[2] / 'integ' / 'evidence' / 'panel-design-live-tabs-l176' / 'production-samples.jsonl'


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.startswith('{')]


def quantiles(values):
    values = sorted(values)
    return [median(values), values[ceil(len(values) * .95) - 1]]


def timed(name):
    return [row for row in rows(RESULTS / f'live-{name}.log') if row.get('event') == 'live-tap']


panel = rows(PANEL)
panel_full = quantiles([row['prep'] for row in panel if row['reason'] == 'render-budget'])
base = timed('base')
candidate = timed('candidate')
host_full = quantiles([row['prep_ms'] for row in base if row['reason'] == 'rendered'])
host_dirty = [row for row in candidate if row['reason'] == 'repaired']
typical = [row for row in host_dirty if row['tab'] != 'controls']
median_scale, tail_scale = [physical / host for physical, host in zip(panel_full, host_full)]
host_estimates = {}
for scope, samples in (('all_repaired', host_dirty), ('non_controls', typical),
                       ('controls', [row for row in host_dirty if row['tab'] == 'controls'])):
    p50, p95 = quantiles([row['prep_ms'] for row in samples])
    host_estimates[scope] = {'n': len(samples), 'host_ms': (p50, p95),
                             'arm_median_scaled_p95_ms': p95 * median_scale,
                             'arm_tail_scaled_p95_ms': p95 * tail_scale}

pattern = r'QEMU (full|clipped), (2|4) labels:.*p50=([0-9.]+) ms p95=([0-9.]+)'
qemu = {}
for path in sorted(RESULTS.glob('arm*.log')):
    cases = {}
    for match in re.finditer(pattern, path.read_text()):
        effect, labels, p50, p95 = match.groups()
        cases.setdefault(labels, {})[effect] = (float(p50), float(p95))
    qemu[path.stem] = {
        labels: {**value, 'panel_estimate': [
            arm * dirty / full for arm, dirty, full in zip(panel_full, value['clipped'], value['full'])
        ]}
        for labels, value in cases.items() if value.keys() == {'full', 'clipped'}
    }

idle = {}
for arm in ('base', 'candidate'):
    samples = sorted(RESULTS.glob(f'idle-{arm}-*.log'))
    if not samples:
        continue
    summaries = [next(row for row in rows(path) if row.get('event') == 'cache-key-idle') for path in samples]
    mirrors = [next(row for row in rows(path) if row.get('event') == 'fb0-mirror') for path in samples]
    idle[arm] = dict(
        cpu_pct=median(row['cpu_pct'] for row in summaries),
        ui_cpu_pct=median(row['ui_cpu_pct'] for row in summaries),
        mirror_cpu_pct=median(m['cpu_ns'] / 1e7 / s['span_s'] for m, s in zip(mirrors, summaries)),
        mirror_bytes_per_flip=median(m['bytes'] / m['count'] for m in mirrors),
        mirrors_per_second=median(m['count'] / s['span_s'] for m, s in zip(mirrors, summaries)),
    )
if len(idle) == 2:
    saved = idle['base']['mirror_cpu_pct'] - idle['candidate']['mirror_cpu_pct']
    idle['panel_projected_pct'] = (3.07 - saved * median_scale, 3.07 - saved * tail_scale)

by_tab = defaultdict(list)
for row in candidate:
    by_tab[row['tab']].append(row)

print(json.dumps(dict(
    panel_full_ms=panel_full, host_full_ms=host_full, scale=(median_scale, tail_scale),
    base=Counter(row['reason'] for row in base), candidate=Counter(row['reason'] for row in candidate),
    by_tab={tab: dict(taps=len(samples), slides=sum(row['animated'] for row in samples),
                     settled_median_ms=median((row['endpoint'] - row['down']) / 1e6 for row in samples))
            for tab, samples in by_tab.items()},
    host_estimates=host_estimates, qemu_ms=qemu, idle=idle,
), indent=2))
