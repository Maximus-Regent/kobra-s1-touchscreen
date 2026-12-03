"""Summarize individual vblank-timestamped transitions, including all tails."""
import argparse
import json
import math
from pathlib import Path
from statistics import median


def quantile(values, p):
    return sorted(values)[math.ceil(p * len(values)) - 1] if values else None


def ms(ns):
    return round(ns / 1e6, 3)


def measurements(trace):
    frames = trace['frames']
    if not frames:
        return dict(frames=0)
    t = [frame['present_ns'] for frame in frames]
    seq = [trace['start_seq']] + [frame['seq'] for frame in frames]
    skips = [((b - a) & 0xffffffff) - 1 for a, b in zip(seq, seq[1:])]
    if any(gap < 0 or gap > 1000 for gap in skips):
        raise ValueError(f'Invalid DRM sequence progress: {seq}')
    if any(frame['observed_ns'] < frame['present_ns'] for frame in frames):
        raise ValueError('Vblank timestamp is after userspace observed it')
    gaps = [b - a for a, b in zip(t, t[1:])]
    if any(gap <= 0 for gap in gaps):
        raise ValueError('DRM presentation timestamp did not advance')
    cpu = [frame['cpu_ns'] for frame in frames]
    compose = [frame['compose_cpu_ns'] for frame in frames]
    total_cpu = trace.get('process_cpu_ns')
    return dict(frames=len(t), fps=round((len(t) - 1) * 1e9 / (t[-1] - t[0]), 2) if gaps else None,
                median_ms=ms(median(gaps)) if gaps else None, p95_ms=ms(quantile(gaps, .95)) if gaps else None,
                max_ms=ms(max(gaps)) if gaps else None, skipped_vblanks=sum(skips[1:]),
                start_skips=skips[0], submit_median_ms=ms(median(cpu)), submit_p95_ms=ms(quantile(cpu, .95)),
                compose_median_ms=ms(median(compose)),
                whole_cpu_per_frame_ms=ms(total_cpu / len(t)) if total_cpu is not None else None,
                anchor_to_end_ms=ms(t[-1] - trace['start_ns']),
                ready_to_end_ms=ms(t[-1] - trace['anchor_observed_ns']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    traces = []
    for path in sorted(args.directory.glob('*.log')):
        for line in path.read_text(errors='replace').splitlines():
            if line.startswith('{"collect": "baseline_cut",'):
                row = json.loads(line)
                print(json.dumps(dict(source=path.name, mode='cut', tab=row['tab'],
                                      nav_to_present_ms=ms(row['present_ns'] - row['start_ns']))))
            if not line.startswith('{"collect": "transition",'):
                continue
            row = json.loads(line)
            summary = measurements(row)
            summary.update(source=path.name, mode=row['mode'], push=row['push'],
                           interrupted=row['interrupted'])
            for label in ('snapshot', 'snapshot_cpu', 'render', 'render_cpu', 'hold', 'hold_cpu'):
                if label + '_ns' in row:
                    summary[label + '_ms'] = ms(row[label + '_ns'])
            traces.append(summary)
            print(json.dumps(summary))
    return 0 if traces else 1


if __name__ == '__main__':
    raise SystemExit(main())
