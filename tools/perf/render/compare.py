"""Compare successful rail changes using the shared bench's monotonic traces."""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

MS = 1_000_000
FULL_SCREEN = 800 * 480


def read_session(session):
    trace = json.loads((session / 'external.json').read_text())
    with (session / 'perf.csv').open() as f:
        rows = [row for row in csv.reader(f) if len(row) > 2 and row[1].isdigit()]
    return trace, rows


def paired(session, warmed=False, skip_rounds=0):
    trace, rows = read_session(session)
    native = any(row[0] == 'flush' for row in rows)
    view_field = 4 if native else 3
    area_field = 5 if native else 4
    renders = [(int(row[1]), int(row[2]), row[view_field]) for row in rows if row[0] == 'render']
    # Full-frame refresh ready timestamp, then the first framebuffer flush timestamp.
    frames = [(int(row[2]), int(row[9])) for row in rows
              if row[0] == 'frame' and int(row[area_field]) >= FULL_SCREEN]
    warm, cold, hits, total = defaultdict(list), defaultdict(list), defaultdict(int), defaultdict(int)
    passes = defaultdict(int)
    matched_warm = {}
    visited = {'home'}
    if warmed:
        first_measured = min((p['start_ns'] for p in trace['phases'] if p['scenario'] == 'tabs'), default=0)
        visited.update(view for _, end, view in renders if end < first_measured)
    for phase in trace['phases']:
        if phase['scenario'] != 'tabs':
            continue
        view = phase['expected_view']
        passes[view] += 1
        discard = passes[view] <= skip_rounds
        if not discard:
            total[view] += 1
        released = next(stamp for stamp, name, _ in phase['inputs'] if name == 'up')
        matches = [r for r in renders if released <= r[0] < phase['end_ns'] and r[2] == view]
        if not matches:
            continue
        start, end, _ = matches[0]
        if discard:
            if end < phase['end_ns']:
                visited.add(view)
            continue
        hit = next(((ready, first) for ready, first in frames if end <= first < phase['end_ns']), None)
        if hit is None:
            continue
        ready, first = hit
        tolerance = max(phase['sample_gaps_ns']) * 2
        visible = next((stamp for stamp, _ in phase['changes'] if first <= stamp <= ready + tolerance), None)
        if visible is None:
            continue
        sample = (end - start) / MS, (visible - released) / MS
        if view in visited:
            warm[view].append(sample)
            matched_warm[view, passes[view]] = sample
        else:
            cold[view].append(sample)
        visited.add(view)
        hits[view] += 1
    return warm, cold, hits, total, matched_warm


def render_stat(samples):
    if not samples:
        return '—'
    return ' / '.join('%.1f [%.1f–%.1f]' % (statistics.median(values), min(values), max(values))
                      for values in zip(*samples))


def targeted(session):
    trace, rows = read_session(session)
    area_field = 5 if any(row[0] == 'flush' for row in rows) else 4
    result = {}
    for phase in trace['phases']:
        if phase['scenario'] != 'targeted':
            continue
        start, stop = phase['start_ns'], phase['end_ns']
        relevant = [row for row in rows if start <= int(row[1]) and int(row[2]) <= stop]
        pixels = [int(row[area_field]) for row in relevant if row[0] == 'frame']
        renders = [(int(row[2]) - int(row[1])) / MS for row in relevant if row[0] == 'render']
        result[phase['action']] = (max(pixels, default=0), len(renders), max(renders, default=0))
    return result


def paired_live_pixels(sessions):
    by_arm = []
    for session in sessions:
        trace, rows = read_session(session)
        area = 5 if any(row[0] == 'flush' for row in rows) else 4
        pixels_by_action = {}
        for phase in trace['phases']:
            if phase['scenario'] != 'live':
                continue
            areas = [int(row[area]) for row in rows if row[0] == 'frame' and
                     phase['start_ns'] <= int(row[1]) <= int(row[2]) <= phase['end_ns']]
            if areas:
                pixels_by_action[phase['action']] = max(areas)
        by_arm.append(pixels_by_action)
    shared = by_arm[0].keys() & by_arm[1].keys()
    if shared:
        print('\nLive changes matched in both arms (largest flush per phase)')
        print('| Arm | Samples | Median px | Range px |')
        print('|---|---:|---:|---:|')
        for name, data in zip(('Baseline', 'Candidate'), by_arm):
            samples = [data[action] for action in shared]
            print('| %s | %d | %.0f | %d–%d |' % (name, len(samples), statistics.median(samples), min(samples), max(samples)))


def paired_memory(sessions):
    parent = sessions[0].parent
    if parent != sessions[1].parent:
        return
    with (parent / 'health.tsv').open() as f:
        health = list(csv.DictReader(f, delimiter='\t'))
    epochs = []
    for session in sessions:
        provenance = (session / 'provenance.txt').read_text().splitlines()
        started = datetime.strptime(provenance[0], '%a %b %d %H:%M:%S UTC %Y').replace(tzinfo=timezone.utc)
        uptime = float(next(line.split()[1] for line in provenance if line.startswith('uptime:')))
        epochs.append((started.timestamp(), started.timestamp() - uptime))
    print('\nApp RSS from the same slot')
    print('| Arm | Rail median RSS KiB | Rail RSS range KiB | Peak RSS KiB |')
    print('|---|---:|---:|---:|')
    for index, (session, (began, offset)) in enumerate(zip(sessions, epochs)):
        trace = json.loads((session / 'external.json').read_text())
        end = epochs[index + 1][0] if index + 1 < len(epochs) else float('inf')
        tabs = [phase for phase in trace['phases'] if phase['scenario'] == 'tabs']
        samples = [(int(row['unix_s']), int(row['app_rss_kib'])) for row in health
                   if row['app_rss_kib'] and began <= int(row['unix_s']) < end]
        if tabs and samples:
            rail_start = offset + tabs[0]['start_ns'] / 1e9
            rail_end = offset + tabs[-1]['end_ns'] / 1e9
            rail = [rss for stamp, rss in samples if rail_start <= stamp <= rail_end]
            if rail:
                print('| %s | %.0f | %d–%d | %d |' %
                      (session.name, statistics.median(rail), min(rail), max(rail), max(rss for _, rss in samples)))
    print('\nMinimum sampled MemAvailable: %d KiB' % min(int(row['mem_available_kib']) for row in health))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--warmed', action='store_true')
    parser.add_argument('--skip-rounds', type=int, default=0)
    parser.add_argument('sessions', nargs='+', type=Path)
    args = parser.parse_args()
    if len(args.sessions) == 2:
        arms = [json.loads((path / 'external.json').read_text()) for path in args.sessions]
        if (not arms[0].get('slot') or arms[0].get('slot') != arms[1].get('slot') or
                arms[0].get('settings') != arms[1].get('settings')):
            parser.error('paired comparison requires one panel slot and matching sampler settings')
    matched = []
    for session in args.sessions:
        print(session.name)
        warm, cold, hits, total, matched_warm = paired(session, args.warmed, args.skip_rounds)
        matched.append(matched_warm)
        print('| View | Matched taps | Warm render / release-to-FB ms (median [range]) | Cold render / release-to-FB ms (median [range]) |')
        print('|---|---:|---:|---:|')
        for view, count in total.items():
            print('| %s | %d/%d | %s | %s |' % (view, hits[view], count, render_stat(warm[view]), render_stat(cold[view])))
        print('| All | %d/%d | %s | %s |' % (sum(hits.values()), sum(total.values()),
                                             render_stat([item for samples in warm.values() for item in samples]),
                                             render_stat([item for samples in cold.values() for item in samples])))
        data = targeted(session)
        if data:
            print('\n| Data change | Largest flush (px) | App.render calls | Longest App.render (ms) |')
            print('|---|---:|---:|---:|')
            for name, (pixels, calls, wall) in data.items():
                print('| %s | %d | %d | %.1f |' % (name, pixels, calls, wall))
        print()
    if len(matched) == 2:
        baseline, candidate = matched
        common = sorted(baseline.keys() & candidate.keys())
        print('Warm rail taps matched in both arms')
        print('| View | Matched pairs | Baseline render / release-to-FB ms | Candidate render / release-to-FB ms |')
        print('|---|---:|---:|---:|')
        for view in sorted({view for view, _ in common}):
            keys = [key for key in common if key[0] == view]
            print('| %s | %d | %s | %s |' % (view, len(keys), render_stat([baseline[key] for key in keys]),
                                             render_stat([candidate[key] for key in keys])))
        print('| All | %d | %s | %s |' % (len(common), render_stat([baseline[key] for key in common]),
                                         render_stat([candidate[key] for key in common])))
        paired_live_pixels(args.sessions)
        if (args.sessions[0].parent / 'health.tsv').exists():
            paired_memory(args.sessions)
