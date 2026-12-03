"""Summarize completed flips, compositor CPU and touch traces from one panel slot."""
from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import median
import sys

MS = 1_000_000


def read(path):
    for line in path.read_text().splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            pass


def spread(values):
    return f'{min(values):.2f}–{max(values):.2f}' if values else '—'


def stats(values):
    values = sorted(values)
    if not values:
        return '—'
    return f'{median(values):.2f}/{values[math.ceil(.95 * len(values)) - 1]:.2f}/{values[-1]:.2f}'


def report_transitions(name, rows):
    complete, rapid = [], []
    for row in rows:
        frames = [f for f in row['frames'] if f['vblank']]
        if row['error'] or not frames or frames[-1]['fb_id'] != row['active_fb']:
            print(f'{name}: failed flip or CRTC check errno={row["error"]}')
            continue
        if any(f['flags'] & 2 for f in frames):
            rapid.append(row)
        else:
            complete.append((row, frames))
    if not complete:
        return
    frames_all = [f for _, frames in complete for f in frames]
    intervals = [(b['vblank'] - a['vblank']) / MS for _, frames in complete for a, b in zip(frames, frames[1:])]
    rates = [(len(frames) - 1) * 1e9 / (frames[-1]['vblank'] - frames[0]['vblank'])
             for _, frames in complete if len(frames) > 1]
    misses = sum(f['sequence'] != f['target_sequence'] for f in frames_all)
    duplicates = sum(f['flags'] == 1 for row, _ in complete for f in row['frames'])
    expired = sum(f['flags'] == 4 for row, _ in complete for f in row['frames'])
    holds = [((frames[-1]['sequence'] - row['origin_sequence']) & 0xffffffff) - len(frames)
             for row, frames in complete]
    cpu = [row['cpu'] / MS for row, _ in complete]
    print(f'{name}: n={len(complete)} canceled={len(rapid)} flips={spread([len(frames) for _, frames in complete])}'
          f' FPS={spread(rates)} interval ms={stats(intervals)} prep CPU ms={stats([f["cpu"] / MS for f in frames_all])}'
          f' transition CPU ms={stats(cpu)} held vblanks={spread(holds)}'
          f' missed target={misses} expired slot={expired} duplicates={duplicates}'
          f' dirty rows={spread([row["dirty_rows"] for row, _ in complete])}')
    print(f'  compose wall ms={stats([(f["end"] - f["start"]) / MS for f in frames_all])}'
          f' queue→vblank ms={stats([(f["vblank"] - f["wake"]) / MS for f in frames_all])}')
    if 'render_ns' in complete[0][0]:
        print('  build, settle, LVGL draw wall ms '
              + '; '.join(f'{key}: {stats([row[key] / MS for row, _ in complete])}'
                          for key in ('build_ns', 'snapshot_ns', 'render_ns', 'render_cpu_ns')))
        print('  nav→first flip, nav→last flip ms '
              + '; '.join(stats([(frames[i]['vblank'] - row['requested_ns']) / MS
                                 for row, frames in complete]) for i in (0, -1)))


def summarize(root):
    groups = defaultdict(list)
    bandwidth = defaultdict(list)
    base = []
    for path in sorted(root.glob('*.jsonl')):
        if path.name.endswith('.touch.jsonl'):
            continue
        rows = list(read(path))
        for row in rows:
            if row['kind'] == 'bandwidth':
                bandwidth[row['path'], row['bursts']].append(row)
            if row['kind'] == 'transition':
                if path.name == 'demo.jsonl':
                    label = ('demo', row['effect'], 'content' if row['content'] else 'full',
                             'NEON copy' if row['bursts'] else 'libc copy')
                    if row['effect'] == 'fade' and not row.get('dirty_only', True):
                        label += ('all rows',)
                else:
                    label = ('app', row['effect'])
                    if row['effect'] == 'fade' and not row.get('dirty_only', True):
                        label += ('all rows',)
                groups[label].append(row)
            if row['kind'] == 'baseline_frame' and row.get('vblank'):
                base.append(row)
        input_path = path.with_name(path.stem + '.touch.jsonl')
        if input_path.exists():
            injected = [r for r in read(input_path) if r['kind'] == 'inject']
            downs = [r for r in rows if r['kind'] == 'down']
            navs = [r for r in rows if r['kind'] == 'nav']
            delay = [(d['at'] - i['down']) / MS for d, i in zip(downs, injected)]
            work = [(d['returned'] - d['at']) / MS for d in downs]
            print(f'{path.stem} taps injected/down/nav={len(injected)}/{len(downs)}/{len(navs)}'
                  f' input→down ms={stats(delay)} down handler ms={stats(work)}')
    for (path, bursts), rows in sorted(bandwidth.items()):
        speed = [r['bytes'] * 1000 / r['wall'] for r in rows]
        cpu_speed = [r['bytes'] * 1000 / r['cpu'] for r in rows]
        print(f'{path} {"NEON" if bursts else "libc"} payload MB/s wall={spread(speed)} CPU={spread(cpu_speed)}')
    if base:
        print(f'baseline KMS n={len(base)}, nav→flip ms={stats([(r["vblank"] - r["start"]) / MS for r in base])},'
              f' app CPU ms={stats([r["cpu"] / MS for r in base])}')
    for label, rows in sorted(groups.items()):
        report_transitions(' '.join(label), rows)


if __name__ == '__main__':
    summarize(Path(sys.argv[1]))
