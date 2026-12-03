"""Join probe.py and exercise.py traces using the printer's monotonic clock."""
import collections
import json
import statistics
import sys


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.startswith('{')]


def summarize(prefix):
    trace, inputs = load(prefix + '.jsonl'), load(prefix + '-input.jsonl')
    renders = {e.get('change', e['t'] - e['wall_ms'] / 1000): e
               for e in trace if e['event'] in ('render', 'update')}
    frames = [e for e in trace if e['event'] == 'framebuffer']
    taps = collections.defaultdict(list)
    overlays = collections.defaultdict(list)
    unmatched = []
    events = [e for e in inputs if e['event'] != 'down']
    for i, e in enumerate(events):
        end = events[i + 1]['t'] if i + 1 < len(events) else e['t'] + 3
        candidates = [f for f in frames if e['t'] <= f['change'] < end]
        values = collections.Counter()
        for f in candidates:
            r = min(renders, key=lambda t: abs(t - f['change']))
            r = renders[r]
            if abs(r['t'] - r['wall_ms'] / 1000 - f['change']) > .04:
                continue
            if e['event'] == 'release' and f['view'] != r.get('view'):
                continue
            # Navigation measures the first frame of the requested view. Exclude unrelated
            # temperature updates and intermediate live redraws during the data-change tests.
            if e['name'] in ('home', 'files', 'controls', 'filament', 'settings', 'start'):
                if r['event'] != 'render' or f['view'][1] != e['name'] or r.get('old') == r.get('view'):
                    continue
            area = f['area']
            pixels = f.get('pixels', max(0, area[2] - area[0] + 1) * max(0, area[3] - area[1] + 1))
            d = (r['event'], r['wall_ms'], r['cpu_ms'], f['draw_ms'],
                 round((f['t'] - e['t']) * 1000, 1), pixels)
            values[d] += 1
        if e['event'] == 'release':
            if values:
                taps[e['name']].append(next(iter(values)))
            else:
                unmatched.append(e['name'])
        elif values:
            overlays[e['name']].extend(values)
    print(prefix, 'medians: event count, render wall ms, render CPU ms, draw ms, release to flush ms, bounds px')
    for name, samples in taps.items():
        print(name, len(samples), *(round(statistics.median(row[j] for row in samples), 1) for j in range(1, 6)))
    print('Unmatched taps:', ', '.join(unmatched))
    print('Overlay updates: event, wall, CPU, draw, overlay-to-flush, bounds px')
    for name, changes in overlays.items():
        print(name, changes)
    inc = [r for r in trace if r['event'] == 'tick' and r['cpu_ms'] < 5]
    if inc:
        print('Median tick CPU (samples below 5 ms):', statistics.median(e['cpu_ms'] for e in inc))
    print('Render count:', sum(e['event'] == 'render' for e in trace))


if __name__ == '__main__':
    for prefix in sys.argv[1:]:
        summarize(prefix)
