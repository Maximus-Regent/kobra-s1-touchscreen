"""Summarize the physical framebuffer refreshes driven by each measured effect."""
from bisect import bisect_left
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys


def p95(values):
    values = sorted(values)
    return values[max(0, (95 * len(values) + 99) // 100 - 1)] if values else None


def metric(value):
    return '—' if value is None else f'{value:.1f}'


def pixels(frame):
    return frame[4] if len(frame) > 4 else None


def load(path):
    return json.loads(Path(path).read_text())['events']


def animations(events):
    paint = [event for event in events if event[1] == 'refresh']
    timestamps = [event[0] for event in paint]
    changes = defaultdict(list)
    endings = {}
    for t, name, *args in events:
        if name == 'animation-change':
            changes[args[0]].append(t)
        elif name == 'animation-end':
            endings[args[0]] = t

    for t, name, *args in events:
        if name != 'animation':
            continue
        ident, effect, duration, line = args
        indices = sorted({bisect_left(timestamps, change) for change in changes[ident]})
        frames = [paint[i] for i in indices if i < len(paint) and paint[i][0] - t < 1500]
        gaps = [b[0] - a[0] for a, b in zip(frames, frames[1:])]
        fps = len(gaps) * 1000 / sum(gaps) if len(gaps) > 1 and sum(gaps) else None
        end = 'interrupted' if ident not in endings else f'{endings[ident] - t:.0f} ms'
        print(f'  {t:8.1f} {effect}:{line} {end} [{duration * 1000:.0f} ms token] | '
              f'{len(frames)} frames | {metric(fps)} fps | {metric(p95(gaps))} ms gap p95 | '
              f'{metric(p95([f[3] for f in frames]))} ms refresh p95 | '
              f'{metric(median(pixels(f) for f in frames)) if frames else "—"} median pixels')


def touches(events):
    paints = [event for event in events if event[1] == 'refresh']
    for i, event in enumerate(events):
        t, name, *args = event
        if name != 'inject':
            continue
        label, down = args
        upcoming = events[i + 1:]
        inputs = [e for e in upcoming if e[1] == 'indev' and e[2] == ('PRESSED' if down else 'RELEASED')]
        trigger = inputs[0][0] if inputs and inputs[0][0] - t < 100 else None
        if trigger is None:
            continue
        paint = next((f for f in paints if f[0] >= trigger), None)
        delta = paint[0] - t if paint and paint[0] - t < 850 else None
        print(f'  {label:28} {"down" if down else "up":4} | {metric(trigger - t)} ms input | '
              f'{metric(delta)} ms to next flush ({metric(pixels(paint)) if delta is not None else "—"} px)')


if __name__ == '__main__':
    for path in sys.argv[1:]:
        print(path)
        events = load(path)
        animations(events)
        touches(events)
