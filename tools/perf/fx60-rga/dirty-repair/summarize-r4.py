"""Summarize the host stress trials and rephase the archived L17.8 flips."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
from statistics import median


PERIOD_NS = 13_120_000


def json_lines(path, marker=''):
    with path.open(encoding='utf-8') as data:
        for line in data:
            if marker and marker in line:
                yield json.loads(line.split(marker, 1)[1])
            elif not marker and line.startswith('{'):
                yield json.loads(line)


def stats(values):
    values = sorted(values)
    if not values:
        return None
    return [round(median(values), 3), round(values[math.ceil(.95 * len(values)) - 1], 3)]


def host(directory, label):
    rows = list(json_lines(directory / f'cadence-{label}.log'))
    taps = [row for row in rows if row.get('event') == 'live-tap']
    oracles = [row for row in rows if row.get('event') in ('pixel-oracle', 'dirty-oracle')]
    prefix = directory / f'cadence-{label}-prep.log'
    traces = list(json_lines(prefix, 'rail cadence '))
    native = [frame for row in traces for frame in row['frames'] if frame['owner'] == 'native']
    measured = [row for row in traces if row['tap_ns'] is not None][:len(taps)]
    ui_threads = [thread for row in measured for thread in row['threads'] if thread['role'] == 'ui']
    holds = next((row['windows'] for row in rows if row.get('event') == 'gil-windows'), [])
    holds_with_flip = [hold for hold in holds if any(hold[0] <= frame['ns'] <= hold[1] for frame in native)]
    holds_with_read = [hold for hold in holds if any(hold[0] <= frame['seen_ns'] <= hold[1] for frame in native)]
    holds_with_queue = [hold for hold in holds if any(
        hold[0] <= frame['queue_return_ns'] <= hold[1] for frame in native)]
    windows_inside_timed_slides = [hold for hold in holds if any(
        tap['transition_first'] <= hold[1] and hold[0] <= tap['endpoint'] for tap in taps if tap['animated'])]
    return dict(
        next(row for row in rows if row.get('event') == 'live-summary'),
        rgb=[sum(row['rgb_match'] is True for row in oracles), len(oracles)],
        release_prep_ms=stats(tap['prep_ms'] for tap in taps),
        native_frames=len(native),
        native_confirm_to_seen_ms=stats((frame['seen_ns'] - frame['ns']) / 1e6 for frame in native),
        native_poll_ready_to_return_ms=stats(
            (frame['poll_return_ns'] - max(frame['ns'], frame['poll_begin_ns'])) / 1e6 for frame in native),
        native_yield_reasons=Counter(key for row in measured for wake in row['yields']
                                     for key in ('input', 'wake', 'signal') if wake[key]),
        ui_nice=sorted({row['nice'] for row in measured if row['nice'] is not None}),
        ui_cpu_ms=stats(thread['cpu_ns'] / 1e6 for thread in ui_threads if thread['cpu_ns'] is not None),
        ui_run_delay_ms=stats(thread['run_delay_ns'] / 1e6 for thread in ui_threads
                              if thread['run_delay_ns'] is not None),
        gil_hold_ms=stats((end - begin) / 1e6 for begin, end in holds),
        gil_windows=len(holds), gil_windows_with_native_confirm=len(holds_with_flip),
        gil_windows_with_native_read=len(holds_with_read), gil_windows_with_native_queue=len(holds_with_queue),
        gil_windows_overlapping_timed_slides=len(windows_inside_timed_slides),
    )


def panel(directory):
    rows = list(json_lines(directory / 'production-samples.jsonl'))
    raw = {row['prep']['tap_ns']: row for row in json_lines(directory / 'design-run/production-transitions.jsonl')
           if row.get('prep') and row.get('begin_ns') is not None}
    gaps = Counter()
    late_after = Counter()
    tabs = defaultdict(list)
    for row in rows:
        frames = row['frames']
        if len(frames) != 7:
            continue
        for index, frame in enumerate(frames[1:], 1):
            gap = frame['gap_vblanks']
            gaps[gap] += 1
            if gap > 1:
                late_after[index] += 1
        first = frames[0]['ns']
        observed_span = frames[-1]['ns'] - first
        contiguous = row['down_to_settled_ms'] + (6 * PERIOD_NS - observed_span) / 1e6
        old_show = raw[row['prep']['tap_ns']]
        show_end = old_show['begin_ns'] + old_show['show_wall_ns']
        # Both scenarios retain seven slots and the measured phase of the CRTC.
        # The second waits for the archived callback and allows 2 ms to paint and queue frame one.
        shifted = max(0, math.ceil((show_end + 2e6 - first) / PERIOD_NS)) * PERIOD_NS / 1e6
        tabs[row['tab']].append((row['down_to_settled_ms'], contiguous, contiguous + shifted))
    return dict(gaps=gaps, late_after_frame=late_after,
                median_ms={tab: dict(zip(('physical_r3', 'same_first_flip', 'after_callback_plus_2ms'),
                                         (round(median(column), 2) for column in zip(*values))))
                           for tab, values in tabs.items()})


parser = argparse.ArgumentParser()
parser.add_argument('results', type=Path, nargs='?')
parser.add_argument('--panel', type=Path)
parser.add_argument('--check', action='store_true', help='check the three primary host cohorts')
args = parser.parse_args()
result = {}
if args.results:
    for name, label in (('native', 'native'), ('gil', 'gil'), ('hog', 'hog'),
                        ('python-control', 'gil'), ('nice5', 'hog')):
        folder = args.results if name == label else args.results / name
        if (folder / f'cadence-{label}-prep.log').exists():
            result[name] = host(folder, label)
if args.panel:
    result['panel_r3_model'] = panel(args.panel)
print(json.dumps(result, indent=2))
if args.check:
    for name in ('native', 'gil', 'hog'):
        arm = result.get(name)
        if (not arm or arm['animated'] != 32 or arm['count'] != 32 or arm['minimum_frames'] != 7
                or arm['gaps'] != 192 or arm['single_vblank_gaps'] < math.ceil(.95 * arm['gaps'])
                or arm['rgb'] != [19, 19] or arm['p95_ms'] > 40):
            parser.exit(1, f'{name} did not pass animation, cadence, RGB and first-pixel gates\n')
    if result['gil']['gil_windows_overlapping_timed_slides'] != 32 or result['gil']['gil_windows_with_native_queue'] < 32:
        parser.exit(1, 'GIL holds did not cover the timed cohort and native queue path\n')
