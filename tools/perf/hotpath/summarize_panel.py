"""Correlate same-slot scanned-page measurements with the UI/worker trace."""
import json
import math
from pathlib import Path
import statistics
import sys
from collections import Counter


def summarize(values):
    ordered = sorted(values)
    if not ordered:
        return 'no samples'
    return (f'n={len(ordered)} median={statistics.median(ordered):.2f} '
            f'p95={ordered[math.ceil(.95 * len(ordered)) - 1]:.2f} '
            f'range={ordered[0]:.2f}–{ordered[-1]:.2f} ms')


def timeline(sample, events, gil):
    start, end = sample['t_ns'], sample['seen_ns']
    during = [row for row in events if start <= row[0] <= end]

    def first(name, below=start):
        return next((row[0] for row in during if row[3] == name and row[0] >= below), None)

    evdev = next((row for row in during if row[3] == 'evdev-read'), None)
    read = evdev[0] if evdev else None
    kernel = evdev[4][0] if evdev else None
    down = first('_down-start')
    handler_end = first('_down-end', down or start)
    render = first('RENDER_START', down or start)
    flush = first('FLUSH_START', down or start)
    flush_end = first('FLUSH_FINISH', flush or start)
    submissions = [row[0] for row in during if row[3] == 'flip-submit' and row[4] == sample['fb']]
    submitted = submissions[-1] if submissions else None
    flip = (next((row[4] for row in events
                  if row[3] == 'flip-event-read' and submitted <= row[4] <= end), None)
            if submitted else None)
    gil_times = [duration / 1e6 for attempt, duration in gil if start <= attempt <= end]
    phases = {
        'inject_write': (start, sample['write_ns']),
        'inject_to_kernel': (start, kernel),
        'kernel_to_read': (kernel, read),
        'read_to_handler': (read, down),
        'handler_wall': (down, handler_end),
        'handler_to_flush': (down, flush),
        'render_to_flush': (render, flush),
        'flush_wall': (flush, flush_end),
        'submit_to_flip': (submitted, flip),
        'flip_to_probe': (flip, end),
        'input_to_handler': (start, down),
    }
    found = {name: round((b - a) / 1e6, 2) for name, (a, b) in phases.items() if a is not None and b is not None}
    ui_cpu = {row[0]: row[1] for row in during if row[2]}
    for name, left, right in (('render_cpu', render, flush), ('flush_cpu', flush, flush_end)):
        if left in ui_cpu and right in ui_cpu:
            found[name] = round((ui_cpu[right] - ui_cpu[left]) / 1e6, 2)
    active_gc = None
    for t, _cpu, ui, event, generation in events:
        if not ui:
            continue
        if event == 'gc-start':
            active_gc = t
        elif event == 'gc-stop' and active_gc is not None:
            overlap = min(t, end) - max(active_gc, start)
            if overlap > 0:
                found[f'gc_gen{generation}_overlap'] = round(overlap / 1e6, 2)
            active_gc = None
    if gil_times:
        found['max_gil_wait'] = round(max(gil_times), 3)
    if sample['ui_runqueue_ns'] is not None:
        found['runqueue'] = round(sample['ui_runqueue_ns'] / 1e6, 2)
    return found


def bucket(tap, phases):
    measured = tap['ms']
    if measured < 25:
        return 'under target'
    if any(value >= measured / 2 for key, value in phases.items() if key.startswith('gc_gen')):
        return 'overlaps UI GC'
    if phases.get('max_gil_wait', 0) >= measured / 2:
        return 'GIL acquisition'
    relevant = ('inject_to_kernel', 'kernel_to_read', 'read_to_handler', 'handler_to_flush',
                'flush_wall', 'submit_to_flip', 'flip_to_probe')
    if 'kernel_to_read' not in phases:
        relevant = (*relevant, 'input_to_handler')
    candidates = {name: phases[name] for name in relevant if name in phases}
    if not candidates or max(candidates.values()) < measured / 3:
        return 'mixed or unobserved'
    return max(candidates, key=candidates.get)


root = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
for arm in ('base', 'candidate', 'kms'):
    totals = []
    buckets = Counter()
    for trial in (1, 2):
        name = f'{arm}-{trial}'
        tap_file = root / f'{name}-taps.json'
        if not tap_file.exists():
            continue
        run = json.loads(tap_file.read_text())
        events = json.loads((root / f'{name}-trace.json').read_text())
        gil_file = root / f'{name}-gil.json'
        gil = json.loads(gil_file.read_text()) if gil_file.exists() else []
        valid = [sample['ms'] for sample in run['samples'] if sample['ms'] is not None]
        totals.extend(valid)
        print(name, summarize(valid), 'missed', run['missed'], 'minimum KiB', run['minimum_kib'])
        if gil:
            print('  native GIL', summarize([duration / 1e6 for _start, duration in gil]))
        for sample in run['samples']:
            if sample['seen_ns'] is None:
                continue
            start, end = sample['t_ns'], sample['seen_ns']
            detail = timeline(sample, events, gil)
            classification = bucket(sample, detail)
            buckets[classification] += 1
            print(f"  {sample['ms']:.2f} ms", classification, detail)
            if sample['ms'] < 25:
                continue
            segment = [(round((t - start) / 1e6, 2), scope, event, value)
                       for t, _cpu, scope, event, value in events
                       if start - 50_000_000 <= t <= end]
            print('    trace', segment)
    print(arm, summarize(totals), dict(buckets))
