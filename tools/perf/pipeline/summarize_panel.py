"""Join the scanout probe and app-side phase traces on CLOCK_MONOTONIC."""
import json
import math
from pathlib import Path
import statistics
import sys


def phase_time(events, start, end):
    opening = None
    for timestamp, cpu, label, _ in events:
        if label == start:
            opening = timestamp, cpu
        elif label == end and opening is not None:
            yield (opening[0], timestamp, (cpu - opening[1]) / 1e6)
            opening = None


def describe(tap, events):
    start = tap['t_ns']
    end = start + int(tap['ms'] * 1e6)
    inside = [(timestamp, label) for timestamp, _, label, _ in events if start <= timestamp <= end]
    phases = {'latency_ms': tap['ms']}
    for target in ('pressed', 'RENDER_START', 'FLUSH_START', 'queue-start', 'queue-end'):
        timestamp = next((timestamp for timestamp, label in inside if label == target), None)
        if timestamp is not None:
            phases[target] = round((timestamp - start) / 1e6, 2)
    for label, begin, end_phase in (('GC', 'gc-start', 'gc-stop'),
                                    ('thumbnail decode', 'decode-start', 'decode-end'),
                                    ('thumbnail publish', '_publish-start', '_publish-end'),
                                    ('flush', 'FLUSH_START', 'FLUSH_FINISH'),
                                    ('DRM wait', 'wait-start', 'wait-end')):
        spans = [(round((right - left) / 1e6, 2), round(cpu, 2))
                 for left, right, cpu in phase_time(events, begin, end_phase)
                 if start <= right and left <= end]
        if spans:
            phases[label + ' spans (wall, thread CPU)'] = spans
    return phases


def main(directory):
    samples = {}
    for line in (directory / 'panel.log').read_text().splitlines():
        if not line.startswith('{'):
            continue
        run = json.loads(line)
        arm = run['arm']
        print(arm, 'scanout', run['touch_to_scanout_ms'], 'misses', run['missed'],
              'gklib CPU %', run['gklib_pct'], 'objects/query', run['moonraker_ms'])
        fit = [tap['ms'] for tap in run['samples'] if tap['ms'] is not None]
        samples.setdefault(arm.rsplit('-', 1)[0], []).extend(fit)
        trace = directory / f'{arm}.trace.json'
        if trace.is_file():
            events = json.loads(trace.read_text())
            for tap in run['samples']:
                if tap['ms'] is not None and tap['ms'] >= 43:
                    print('  ', json.dumps(describe(tap, events)))
    for arm, values in samples.items():
        if values:
            p95 = sorted(values)[math.ceil(.95 * len(values)) - 1]
            print(arm, f'pooled n={len(values)} median={statistics.median(values):.2f} ms p95={p95:.2f} ms')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
