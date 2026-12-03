"""Collect the compact host and panel metrics from the raw A/B artifacts."""
import csv
import json
import math
from pathlib import Path
import statistics

EVIDENCE = Path(__file__).resolve().parent / 'evidence'


def load(path):
    return json.loads(path.read_text())


def host():
    directory = EVIDENCE / 'host'
    for cadence in ('1.0', '0.25'):
        for arm in ('old', 'app'):
            prefix = directory / f'{cadence}-{arm}'
            result = [load(Path(f'{prefix}-{run}.json')) for run in (1, 2)]
            mutation = load(Path(f'{prefix}-mutations.json'))
            flushes = [r for row in result[0]['updates'] for r in row['rectangles']]
            full = sum(sum((x2 - x1 + 1) * (y2 - y1 + 1) for x1, y1, x2, y2 in row['rectangles']) >= 384000
                       for row in result[0]['updates'])
            print(cadence, arm, json.dumps({
                'pixels_s': [round(row['pixels_s_mean'], 2) for row in result],
                'cpu_ms_s': [round(row['cpu_ms_s_mean'], 3) for row in result],
                'flush_rects': len(flushes), 'full_screen_equivalents': full,
                'label_writes': mutation['label_writes'], 'region_rebuilds': mutation['region_rebuilds'],
            }, ensure_ascii=False))


def panel(directory):
    for name in ('ten-1', 'zero-1', 'ten-2', 'zero-2', 'old-1',
                 'static-1', 'dynamic-1', 'static-2', 'dynamic-2'):
        arm = directory / name
        if not (arm / 'cpu.jsonl').exists():
            continue
        cpu = read_rows(arm / 'cpu.jsonl')
        first, last = cpu[0]['start'], cpu[-1]['end']
        with (arm / 'flush.csv').open(newline='') as stream:
            flushes = [(float(t), int(x1), int(y1), int(x2), int(y2)) for t, x1, y1, x2, y2 in csv.reader(stream)]
        pixels = sum((x2 - x1 + 1) * (y2 - y1 + 1) for t, x1, y1, x2, y2 in flushes if first <= t <= last)
        scheduling = read_rows(arm / 'schedstat.jsonl')
        mode = (arm / 'schedstat-mode.txt').read_text().strip()
        delays = [row['delay_ms'] for row in scheduling if 'delay_ms' in row]
        intervals = [(row['end'] - row['start']) * 1000 for row in scheduling if 'end' in row]
        delay_available = bool(delays) and (mode == '1' or max(delays) > 0)
        rtts = read_rows(arm / 'rtt.jsonl')
        rtt_ms = [row['upstream_rtt_ms'] for row in rtts if 'upstream_rtt_ms' in row]
        proxy_rtt_ms = [row['rtt_ms'] for row in rtts if 'rtt_ms' in row]
        health = load(arm / 'klipper-health.json')
        mcu = {phase: health[phase].get('mcu', {}).get('last_stats', {}) for phase in ('before', 'after')}
        log_errors = {path: result['errors'] for path, result in health['timing_logs'].items() if 'errors' in result}
        summary = {
            'seconds': last - first, 'ui_nice': cpu[0]['ui_nice'], 'gklib_nice': cpu[0]['gklib_nice'],
            'ui_cpu': sum(row['ui_cpu'] * (row['end'] - row['start']) for row in cpu) / (last - first),
            'ui_cpu_p95': percentile([row['ui_cpu'] for row in cpu], .95),
            'gklib_cpu': sum(row['gklib_cpu'] * (row['end'] - row['start']) for row in cpu) / (last - first),
            'gklib_cpu_p95': percentile([row['gklib_cpu'] for row in cpu], .95),
            'gklib_run_delay_ms_p99': percentile(delays, .99) if delay_available else None,
            'gklib_run_delay_ms_max': max(delays) if delay_available else None,
            'schedstat_intervals': len(delays), 'schedstat_mode': mode,
            'schedstat_interval_ms_p99': percentile(intervals, .99) if intervals else None,
            'moonraker_rtt_ms_median': statistics.median(rtt_ms) if rtt_ms else None,
            'moonraker_rtt_ms_p95': percentile(rtt_ms, .95) if rtt_ms else None,
            'proxy_rtt_ms_median': statistics.median(proxy_rtt_ms) if proxy_rtt_ms else None,
            'proxy_rtt_ms_p95': percentile(proxy_rtt_ms, .95) if proxy_rtt_ms else None,
            'moonraker_rtt_errors': len(rtts) - len(rtt_ms),
            'wake_probe': load(arm / 'wake-probe.json'), 'gklib_switches': health['switches'],
            'mcu_stats': mcu, 'timing_log_errors': log_errors,
            'pixels_s': pixels / (last - first),
        }
        if (arm / 'frames.json').is_file():
            summary.update(nice_frames(arm, first, last))
        print(name, json.dumps(summary))


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def nice_frames(arm, first, last):
    frames = [frame for frame in load(arm / 'frames.json') if first <= frame['start'] <= last]
    burst = [frame['ms'] for frame in frames if frame['burst']]
    boosted = [frame['ms'] for frame in frames if frame['burst'] and frame['boosted']]
    intervals = []
    start = None
    trace = load(arm / 'boosts.json')
    for change in trace:
        if change['nice'] == 0:
            start = change['t']
        elif start is not None:
            intervals.append((start, change['t']))
            start = None
    edges = [edge for begin, end in intervals for edge in (end, begin + 10)]
    peak = max((sum(max(0, min(upper, end) - max(upper - 10, begin)) for begin, end in intervals)
                for upper in edges), default=0)
    return {'bursts': sum(first <= t <= last for t in load(arm / 'bursts.json')),
            'burst_frames': len(burst), 'boosted_frames': len(boosted),
            'burst_frame_p95_ms': percentile(burst, .95) if burst else None,
            'boosted_frame_p95_ms': percentile(boosted, .95) if boosted else None,
            'peak_boost_seconds_10s': peak}


def percentile(values, fraction):
    return sorted(values)[math.ceil(fraction * len(values)) - 1]


if __name__ == '__main__':
    import sys

    host()
    panel(Path(sys.argv[1]) if len(sys.argv) > 1 else EVIDENCE / 'panel')
