"""Summarize page-flip traces. Input is one results directory."""
from collections import defaultdict
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


def rows(path):
    decoded = [json.loads(line) for line in path.read_text(errors='replace').splitlines() if line.startswith('{')]
    return [row for row in decoded if 'event' in row]


def series(values):
    values = sorted(values)
    if not values:
        return '—'
    return f'{median(values):.2f}/{values[ceil(.95 * len(values)) - 1]:.2f}/{values[-1]:.2f}'


def delta(new, old):
    return (new - old) & 0xffffffff


def describe(run):
    frames = run['frames']
    if not frames:
        return 'zero presented frames'
    anchor = run['anchor_ns']
    ts = [anchor] + [frame['presented_ns'] for frame in frames]
    gaps = [(b - a) / 1e6 for a, b in zip(ts, ts[1:])]
    fps = len(frames) * 1e9 / (ts[-1] - anchor)
    ideal = {(run['anchor_sequence'] + i) & 0xffffffff
             for i in range(1, run['planned'] + 1)}
    actual = {frame['sequence'] for frame in frames}
    holds = delta(frames[-1]['sequence'], run['anchor_sequence']) - len(frames)
    ops = [sum(frame['rga_ns']) / 1e6 for frame in frames]
    cpu = [(frame['compose_cpu_ns'] + frame['queue_cpu_ns'] + frame['event_cpu_ns'] + frame.get('worker_cpu_ns', 0)) / 1e6
           for frame in frames]
    late = len(ideal - actual)
    main = f'{len(frames)}/{run["planned"]} | {fps:.2f} | {series(gaps)} | {holds} | {late} | {series(ops)} | {series(cpu)}'
    if 'cpu_ns' in run:
        main += f' | loop CPU {run["cpu_ns"] / 1e6 / len(frames):.2f} ms/frame'
    return main


def summarize(root):
    print('Kind/width | Presented/planned | FPS | Intervals med/p95/max ms | Held vblanks | Missed scheduled vblanks'
          ' | RGA wall med/p95/max ms | Compositor CPU med/p95/max ms')
    prep = defaultdict(lambda: defaultdict(list))
    jobs = defaultdict(lambda: defaultdict(list))
    for log in [root / 'session.log', *sorted((root / 'printer').glob('app-*.log'))]:
        if not log.exists():
            continue
        pending = None
        for row in rows(log):
            event = row['event']
            if event == 'transition':
                print(f'{log.name} {row["mode"]}/{row["width"]} {row["reason"]} | {describe(row)}')
                if pending and row['frames']:
                    prep[row['mode']]['nav-to-first-flip'].append((row['frames'][0]['presented_ns'] - pending['ns']) / 1e6)
                if row['reason'] == 'completed':
                    bucket = jobs[('demo' if log.name == 'session.log' else 'app', row['mode'], row['width'])]
                    for frame in row['frames']:
                        elapsed = [value / 1e6 for value in frame['rga_ns']]
                        if frame['index'] == row['planned']:
                            bucket['endpoint copy'].extend(elapsed)
                        else:
                            bucket['slide rectangles' if row['mode'] == 'slide' else 'blend'].extend(elapsed)
            elif event == 'prepare':
                for key in ('build_ns', 'prepare_ns', 'offscreen_ns', 'rotate_ns', 'capture_ns', 'prepare_cpu_ns'):
                    value = row[key]
                    prep[row['mode']][key].append((sum(value) if isinstance(value, list) else value) / 1e6)
            elif event == 'nav':
                pending = row
            elif (event == 'paint' and pending and row.get('presented_ns') and
                  row['view'] == ['browse', pending['target']]):
                mode = log.stem.rsplit('-', 1)[-1]
                prep[mode]['nav-to-normal-flip'].append((row['presented_ns'] - pending['ns']) / 1e6)
                pending = None
    print('\nPreparation and navigation latency, median/p95/max milliseconds')
    for mode, values in prep.items():
        for label, samples in values.items():
            print(mode, label, series(samples), f'(n={len(samples)})')
    print('\nRGA operation wall time, median/p95/max milliseconds')
    for (source, mode, width), values in jobs.items():
        for label, samples in values.items():
            print(source, mode, width, label, series(samples), f'(n={len(samples)})')


if __name__ == '__main__':
    summarize(Path(sys.argv[1]))
