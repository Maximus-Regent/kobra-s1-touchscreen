"""Join recorded releases to raw DRM and show timestamps, or summarize host trials."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.startswith('{')]


def summary(values):
    values = sorted(values)
    return [round(median(values), 3), round(values[ceil(.95 * len(values)) - 1], 3)] if values else None


def panel(path):
    events = {row['prep']['tap_ns']: row for row in rows(path / 'design-run/production-transitions.jsonl')
              if row.get('prep') and row.get('frames')}
    slides = []
    for tap in rows(path / 'production-samples.jsonl'):
        if tap.get('path') != 'slide':
            continue
        event = events[tap['prep']['tap_ns']]
        first, last = event['frames'][0], event['frames'][-1]
        if first['queue_ns'] is None:
            continue
        end = last['ns']
        release = end - tap['release_to_settled_ms'] * 1e6
        begin, queue = event['begin_ns'], first['queue_ns']
        token = tap['prep']['tap_ns']
        trace = event.get('cadence', {})
        # R4 sets its elapsed counter at the last native read, before the
        # endpoint's own proc sample. The estimate is useful only for an
        # uninterrupted native batch, where reconciliation is adjacent.
        uninterrupted = trace.get('duration_ns') and not trace.get('yields') and all(
            frame.get('owner') == 'native' for frame in event['frames'])
        trace_start = last['seen_ns'] - trace['duration_ns'] if uninterrupted else None
        slides.append(dict(tab=tap['tab'], release_to_tap=(token-release)/1e6, tap_to_show=(begin-token)/1e6,
                           release_to_show=(begin-release)/1e6, show_to_queue=(queue-begin)/1e6,
                           release_to_queue=(queue-release)/1e6, queue_to_first=(first['ns']-queue)/1e6,
                           slide_span=(end-first['ns'])/1e6, release_to_settled=tap['release_to_settled_ms'],
                           show_wall=tap['show_wall_ms'], show_cpu=tap['show_cpu_ms'], prep=tap['prep']['total_ms'],
                           first_owner=first.get('owner'), yields=len(trace.get('yields', [])),
                           cached=tap.get('reason') == 'cached',
                           begin_to_trace=(trace_start-begin)/1e6 if trace_start is not None else None,
                           trace_to_queue=(queue-trace_start)/1e6 if trace_start is not None else None,
                           ui_run_delay=first.get('ui_run_delay_ns')))
    keys = ('release_to_tap', 'tap_to_show', 'release_to_show', 'show_to_queue', 'release_to_queue',
            'queue_to_first', 'slide_span', 'release_to_settled', 'show_wall', 'show_cpu', 'prep')
    return dict(slides=len(slides), owners=Counter(t['first_owner'] for t in slides),
                aggregate={key: summary(t[key] for t in slides) for key in keys},
                cached_native_trace={key: summary(t[key] for t in slides if t['cached'] and t[key] is not None)
                                     for key in ('begin_to_trace', 'trace_to_queue')},
                tabs={tab: {key: summary(t[key] for t in slides if t['tab'] == tab) for key in keys}
                      for tab in sorted({t['tab'] for t in slides})},
                worst=sorted(slides, key=lambda t: t['release_to_queue'], reverse=True)[:5])


def host(paths):
    taps = [row for path in paths for row in rows(path) if row.get('event') == 'live-tap']
    animated = [t for t in taps if t['animated'] and t.get('queue_ns') and t['queue_ns'][0] is not None]
    return dict(taps=len(taps), animated=len(animated),
                release_to_queue=summary((t['queue_ns'][0]-t['up'])/1e6 for t in animated),
                release_to_show=summary((t['show_begin_ns']-t['up'])/1e6 for t in animated),
                show_to_queue=summary((t['queue_ns'][0]-t['show_begin_ns'])/1e6 for t in animated),
                release_to_settled=summary((t['endpoint']-t['up'])/1e6 for t in animated),
                show_cpu=summary(t['show_cpu_ns']/1e6 for t in animated),
                show_wall=summary(t['show_wall_ns']/1e6 for t in animated))


def profile(path):
    data = [row for row in rows(path) if row.get('event') == 'r5-profile']
    phases = sorted({row['phase'] for row in data})
    focused = ('retain_hero', 'update_hero', 'set_display_status', '_present_display',
               'set_color', 'thread_counters', 'read_text', 'home_status')
    calls = {fn: [item for row in data for item in row.get('top_wall', ()) if item[2] == fn] for fn in focused}
    return dict(phases={phase: dict(samples=sum(row['phase'] == phase for row in data),
                                   wall=summary(row['wall_ms'] for row in data if row['phase'] == phase),
                                   cpu=summary(row['cpu_ms'] for row in data if row['phase'] == phase))
                        for phase in phases},
                calls={fn: dict(calls=sum(item[3] for item in items),
                                wall_ms=summary(item[5] for item in items)) for fn, items in calls.items()})


parser = argparse.ArgumentParser()
parser.add_argument('--panel', type=Path, action='append', default=[])
parser.add_argument('--host', type=Path, nargs='*')
parser.add_argument('--matrix', type=Path)
parser.add_argument('--profile', type=Path, action='append', default=[])
args = parser.parse_args()
matrix = {}
if args.matrix:
    layers = ('L17.8', 'L17.9', 'L17.9-REL', 'L17.10-REL')
    for layer in layers:
        paths = [args.matrix / round / layer / 'cadence-native.log' for round in ('forward', 'reverse')]
        if all(path.exists() for path in paths):
            matrix[layer] = host(paths)
    for path in sorted(args.matrix.glob('patched*/cadence-native.log')):
        matrix[path.parent.name] = host([path])
print(json.dumps({**{path.name: panel(path) for path in args.panel},
                  **({'host': host(args.host)} if args.host else {}),
                  **({'matrix': matrix} if matrix else {}),
                  **({'profiles': {path.parent.name: profile(path) for path in args.profile}}
                     if args.profile else {})}, indent=2))
