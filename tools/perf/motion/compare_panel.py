"""Print range and median for same-slot, repeated baseline/candidate contacts."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys

from summarize_motion import p95


def samples(path):
    trace = json.loads(path.read_text())
    assert trace['fast'] and not trace['post_log'], path
    presses = {}
    values = defaultdict(list)
    events = trace['events']
    for stamp, kind, *fields in events:
        if kind != 'inject':
            continue
        label, down = fields
        if down:
            presses[label] = stamp
            continue
        begin = presses[label]
        if label.startswith('hold-'):
            # The Stop surface measures 154 × 72 px. Ignore unrelated larger redraws.
            frames = [row for row in events if row[1] == 'refresh' and begin <= row[0] < stamp
                      and 0 < row[4] <= 154 * 72]
            if len(frames) >= 2:
                gaps = [right[0] - left[0] for left, right in zip(frames, frames[1:])]
                values['Hold FPS'].append(1000 * len(gaps) / sum(gaps))
                values['Hold first paint (ms)'].append(frames[0][0] - begin)
                values['Hold p95 paint gap (ms)'].append(p95(gaps))
        elif label.startswith('tune-'):
            # Attribute the button's down paint and then the full opening redraw separately.
            pressed = next((row for row in events if row[1] == 'refresh' and begin <= row[0] < stamp
                            and row[4] == 176 * 72), None)
            painted = next((row for row in events if row[1] == 'refresh' and stamp <= row[0] < stamp + 650
                            and row[4] >= 130_000), None)
            if pressed:
                values['Tune press (ms)'].append(pressed[0] - begin)
            if painted:
                values['Tune release to full paint (ms)'].append(painted[0] - stamp)
    return values


def describe(seq):
    return f'{median(seq):.1f} ({min(seq):.1f}–{max(seq):.1f}, n={len(seq)})' if seq else '—'


def main(directory):
    by_build = {name: defaultdict(list) for name in ('baseline', 'candidate')}
    for build, totals in by_build.items():
        paths = sorted(directory.glob(f'{build}-ab-fast-pair*/probe.json'))
        if not paths:
            raise SystemExit(f'Missing {build} paired traces in {directory}')
        for path in paths:
            one = samples(path)
            print(path.parent.name, ' | '.join(f'{key} {describe(seq)}' for key, seq in one.items()))
            for key, seq in one.items():
                totals[key].extend(seq)
    print('\n| Metric | Baseline median (range, count) | Candidate median (range, count) |')
    print('| --- | ---: | ---: |')
    for key in dict.fromkeys([*by_build['baseline'], *by_build['candidate']]):
        before, after = (describe(build[key]) for build in by_build.values())
        print(f'| {key} | {before} | {after} |')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
