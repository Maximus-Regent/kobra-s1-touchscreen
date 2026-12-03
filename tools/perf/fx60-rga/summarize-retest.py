"""Summarize the clean-boot retest using the on-device JSON trace."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys

from summarize import describe, rows, series


def summarize(root):
    log = root / 'printer' / 'session.log'
    if not log.exists():
        log = root / 'session.log'
    cases = rows(log)
    retained = root / 'printer'
    known = {json_signature(row) for row in cases if row['event'] in ('transition', 'blend_variant', 'full_blend_check')}
    for side_log in [retained / 'priority.log', *sorted(retained.glob('blend-*.log'))]:
        if not side_log.exists():
            continue
        for row in rows(side_log):
            key = json_signature(row)
            if row['event'] in ('transition', 'blend_variant', 'full_blend_check') and key not in known:
                cases.append(row)
                known.add(key)
    jobs = defaultdict(list)
    transitions = defaultdict(list)
    variants = []
    for row in cases:
        if row['event'] == 'job':
            jobs[row['operation'], row['width']].append(row)
        if row['event'] == 'transition':
            transitions[row.get('phase') or 'standalone', row.get('nice'), row['engine'], row['mode'], row['width']].append(row)
        if row['event'] == 'blend_variant':
            variants.append(row)

    if jobs:
        print('| RGA operation | Size | n | Job wall ms | Request wall ms | Total CPU ms |')
        print('| --- | ---: | ---: | ---: | ---: | ---: |')
        for (name, width), group in jobs.items():
            timing = ' | '.join(series([r[key] / 1e6 for r in group])
                                for key in ('wall_ns', 'request_ns', 'cpu_ns'))
            print(f'| {name} | {width} × 480 | {len(group)} | {timing} |')
        print()

    if transitions:
        print('| Phase | Nice | Engine | Transition | Size | n | FPS median (range) | Frames presented | Missed slots | Loop CPU ms/frame '
              '| Request-to-first flip ms | Anchor-to-first flip ms |')
        print('| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
        for (phase, nice, engine, mode, width), group in transitions.items():
            fps, cpu, present, missed, first, pacing = [], [], [], [], [], []
            for row in group:
                count = len(row['frames'])
                fps.append(count * 1e9 / (row['frames'][-1]['presented_ns'] - row['anchor_ns']))
                cpu.append(row['cpu_ns'] / 1e6 / count)
                present.append(count)
                target = {(row['anchor_sequence'] + i) & 0xffffffff for i in range(1, row['planned'] + 1)}
                missed.append(len(target - {frame['sequence'] for frame in row['frames']}))
                if 'request_ns' in row:
                    first.append((row['first_presented_ns'] - row['request_ns']) / 1e6)
                    pacing.append((row['first_presented_ns'] - row['anchor_ns']) / 1e6)
            print(f'| {phase} | {nice if nice is not None else "—"} | {engine} | {mode} | {width} × 480 | {len(group)} | {median(fps):.2f} '
                  f'({min(fps):.2f}–{max(fps):.2f}) | {min(present)}–{max(present)}/{group[0]["planned"]} '
                  f'| {min(missed)}–{max(missed)} | {series(cpu)} | {series(first)} | {series(pacing)} |')
        print()
        print('| Phase | Nice | Engine | Transition | Size | Run | Frames | FPS | Flip intervals | Held vblanks | Missed slots '
              '| Composer job wall | Composer CPU | Loop CPU |')
        print('| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
        for (phase, nice, engine, mode, width), group in transitions.items():
            for row in group:
                print(f'| {phase} | {nice if nice is not None else "—"} | {engine} | {mode} | {width} × 480 | {row["run"]} | {describe(row)} |')
    if variants:
        print()
        print('| Variant | Status | Checked pixels | Mismatches | RGA call wall ms | First observed BGR |')
        print('| --- | --- | ---: | ---: | ---: | --- |')
        for row in variants:
            mismatch = row.get('first_mismatch') or {}
            wall = f'{row["rga_ns"] / 1e6:.2f}' if 'rga_ns' in row else '—'
            print(f'| {row["variant"]} | {row["outcome"]} | {row.get("checked", "—")} '
                  f'| {row.get("mismatched", "—")} | {wall} | {mismatch.get("bgr", row.get("detail", "—"))} |')
    if not jobs and not transitions and not variants:
        print('No operation timings or completed transitions were recorded.')


def json_signature(row):
    return tuple(row.get(key) for key in ('event', 'phase', 'engine', 'mode', 'width', 'nice', 'run', 'variant'))


if __name__ == '__main__':
    summarize(Path(sys.argv[1]))
