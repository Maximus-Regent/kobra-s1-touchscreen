"""Summarize the raw files from one paired panel hold."""
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


def rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.startswith(('{', '['))]


def spread(values, digits=2):
    values = sorted(values)
    if not values:
        return 'unmeasured'
    p95 = values[ceil(.95 * len(values)) - 1]
    return (f'n={len(values)} p50={median(values):.{digits}f} p95={p95:.{digits}f} '
            f'range={values[0]:.{digits}f}–{values[-1]:.{digits}f}')


def arm(root, label, touches, slides):
    writes = next(iter(rows(root / f'{label}.flush')), [])
    cpu_by_touch = []
    if writes:
        for event in touches:
            total = sum(cpu for ts, cpu in writes if event['start_ns'] <= ts <= event['end_ns'])
            cpu_by_touch.append(total / 1e6)
    values = [event['touch_ms'] for event in touches if event['touch_ms'] is not None]
    if touches:
        print(label, 'press ms', spread(values), 'misses', len(touches) - len(values),
              'nav failures', sum(not event['moved'] for event in touches))
    if cpu_by_touch:
        print(label, 'flush callback CPU ms/tap (press and nav)', spread(cpu_by_touch))
    if slides:
        misses = [slide['missed'] for slide in slides]
        print(label, 'missed vblanks per slide', sum(misses), 'total', spread(misses, 0))
        print(label, 'slide CPU ms/frame', spread([s['cpu_ms_per_frame'] for s in slides]))
        print(label, 'request to first DRM flip ms', spread([s['wall_first_ms'] for s in slides]))
        queue_cpu = [cpu / 1e6 for s in slides for _, cpu in s['queue']]
        gaps = [(row[0] - ts) / 1e6 for s in slides
                for ts, row in zip(s['event_ns'], s['queue'][1:])]
        print(label, 'queue CPU ms', spread(queue_cpu), 'present to queue ms', spread(gaps))
    for key in ('MemAvailable', 'CmaReleased'):
        for sample, kind in ((touches, 'app'), (slides, 'slide')):
            values = [s[key] for s in sample if key in s]
            if values:
                print(label, kind, key, spread(values, 0))


def windows(root):
    times = {}
    if not (root / 'session.log').exists():
        return
    for line in (root / 'session.log').read_text().splitlines():
        fields = line.split()
        if len(fields) == 4 and fields[1] == 'WINDOW':
            timestamp, _, label, end = fields
            times.setdefault(label, {})[end] = float(timestamp)
    network, cameras = (rows(root / f'{name}.jsonl') for name in ('rtt', 'camera'))
    for label, window in times.items():
        if len(window) != 2:
            print(label, 'incomplete network window')
            continue
        start, end = window['begin'], window['end']
        net = [item for item in network if start + 1 <= item['ts'] <= end - 1]
        valid_camera = [item for item in cameras if 'seconds' in item and
                        start + 1 <= item['ts'] - item['seconds'] and item['ts'] <= end - 1]
        print(label, 'RTT ms', spread([item['rtt_ms'] for item in net if 'rtt_ms' in item]),
              'errors', sum('error' in item for item in net))
        print(label, 'camera Mbit/s', spread([8e-6 * item['bytes'] / item['seconds'] for item in valid_camera]),
              'FPS', spread([item['frames'] / item['seconds'] for item in valid_camera]))


def main(root):
    arms = ('A1', 'B1', 'B2', 'A2', 'control1', 'compaction', 'vblank', 'budget_usecs', 'budget', 'control2')
    touch = {label: rows(root / f'{label}.touch') for label in arms}
    slide = {label: rows(root / f'{label}.slide') for label in arms}
    for label in arms:
        entries = slide[label]
        slide[label] = [s for s in entries if 'slots' in s]
        arm(root, label, touch[label], slide[label])
        for sample in entries:
            if 'idle_irq' in sample:
                print(label, 'idle VOP IRQ', sample['idle_irq'], 'over', f"{sample['idle_s']:.2f}s")
    for labels, legend in ((('A1', 'A2'), 'Base pooled'), (('B1', 'B2'), 'Candidate pooled')):
        arm(root, legend, sum((touch[k] for k in labels), []), sum((slide[k] for k in labels), []))
    windows(root)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
