"""Summarize paired joint panel trials using DRM completion records."""
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import median
import sys


def ms(ns):
    return ns / 1_000_000


def p95(values):
    ordered = sorted(values)
    return ordered[(95 * len(ordered) + 99) // 100 - 1]


def summary(values):
    return f'{median(values):.2f} / {p95(values):.2f} / {max(values):.2f}' if values else '—'


def collect(log):
    groups = defaultdict(list)
    mid = defaultdict(int)
    blocks = defaultdict(int)
    arm = None
    for line in log.read_text().splitlines():
        if not line.startswith('{'):
            continue
        event = json.loads(line)
        if event['event'] == 'arm':
            arm = event['effect'], event['engine']
            groups[arm]
            blocks[arm] += 1
        elif arm is not None and event['event'] == 'trial':
            groups[arm].append(event)
        elif arm is not None and event['event'] == 'input-order':
            mid[arm] += 1
    return groups, mid, blocks


def write_miss_ledger(log, output):
    groups, _, _ = collect(log)
    writer = csv.writer(output)
    writer.writerow(('effect', 'engine', 'trial', 'target', 'missed_sequence', 'previous_slot', 'next_slot',
                     'previous_event_delay_ms', 'next_queue_to_flip_ms', 'next_event_delay_ms'))
    for (effect, engine), trials in groups.items():
        for trial in trials:
            frames = trial['frames']
            for prev, after in zip(frames, frames[1:]):
                distance = (after['sequence'] - prev['sequence']) & 0xffffffff
                for offset in range(1, distance):
                    sequence = (prev['sequence'] + offset) & 0xffffffff
                    writer.writerow((effect, engine, trial['trial'], trial['tab'], sequence, prev['slot'], after['slot'],
                                     ms(prev['seen_ns'] - prev['timestamp_ns']),
                                     ms(after['timestamp_ns'] - after['queued_ns']),
                                     ms(after['seen_ns'] - after['timestamp_ns'])))


def render(log):
    groups, mid, blocks = collect(log)
    if not groups:
        print('No panel comparison arm began.')
        return
    print('| Effect | Engine | Runs | Missed vblanks | Median FPS (min–max) | CPU ms/frame | '
          'Release→first scanout ms | Ready endpoints→first ms | Preparation ms | Flip interval ms | Ordered return taps |')
    print('| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for (effect, engine), trials in groups.items():
        fps = []
        cpu = []
        intervals = []
        release = []
        prepare = []
        endpoints = []
        misses = 0
        for trial in trials:
            frames = trial['frames']
            first, last = frames[0]['timestamp_ns'], frames[-1]['timestamp_ns']
            if len(frames) > 1:
                fps.append((len(frames) - 1) * 1e9 / (last - first))
            cpu.append(ms(trial['cpu_ns']) / len(frames))
            release.append(ms(first - trial['up_ns']))
            endpoints.append(ms(first - trial['begin_ns']))
            prepare.append(ms(trial['prep_ns']))
            intervals.extend(ms(b['timestamp_ns'] - a['timestamp_ns']) for a, b in zip(frames, frames[1:]))
            misses += trial['missed']
        rate = f'{median(fps):.2f} ({min(fps):.2f}–{max(fps):.2f})' if fps else '—'
        metrics = ' | '.join(summary(group) for group in (cpu, release, endpoints, prepare, intervals))
        print(f'| {effect} | {engine} | {len(trials)} | {misses} | {rate} | {metrics} | '
              f'{mid[effect, engine]}/{blocks[effect, engine]} |')
    print()
    print('Milliseconds are median / p95 / max. Misses count missing DRM sequences between the first and final '
          'confirmed frames. First-frame latency has its own column. Return-tap checks are outside the timing runs.')
    for (effect, engine), trials in groups.items():
        cuts = [trial for trial in trials if trial.get('watchdog')]
        if cuts:
            print(f'{effect} {engine} reached the first-flip watchdog on {len(cuts)}/{len(trials)} trials '
                  f'and skipped {sum(trial["skipped_slots"] for trial in cuts)} animation slots. '
                  'FPS omits one-frame trials.')
        first_cpu = [trial['phases']['first_next_cpu_ns'] for trial in trials
                     if 'first_next_cpu_ns' in trial.get('phases', {})]
        if first_cpu:
            skipped = sum(trial.get('skipped_slots', 0) for trial in trials)
            print(f'{effect} {engine} skipped {skipped} animation slots with {len(cuts)} watchdog cuts. '
                  f'First-painter CPU ms: {summary(list(map(ms, first_cpu)))}.')
    phases = [(key, trials) for key, trials in groups.items()
              if trials and all(trial.get('phases', {}).get('first_next_enter_ns') for trial in trials)]
    if phases:
        print()
        print('| Effect | Engine | Initially pending | Queued before activation | Release→handoff ms | '
              'Handoff→pager ms | Producer initialization ms | Pager entry→first paint ms | First paint ms | '
              'Queue→scanout ms | Scanout→event seen ms |')
        print('| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
        for (effect, engine), trials in phases:
            periods = []
            pending = early = 0
            for trial in trials:
                p = trial['phases']
                queued = trial['frames'][0]['queued_ns']
                pending += p['initially_pending'] or p['initially_prepared']
                early += queued < p['activate_enter_ns']
                periods.append((p['pager_enter_ns'] - trial['begin_ns'],
                                p['producer_init_return_ns'] - p['producer_init_enter_ns'],
                                p['first_next_enter_ns'] - p['pager_enter_ns'],
                                p['first_next_return_ns'] - p['first_next_enter_ns'],
                                p['first_flip_ns'] - queued, p['first_seen_ns'] - p['first_flip_ns']))
            release = summary([ms(trial['begin_ns'] - trial['up_ns']) for trial in trials])
            values = ' | '.join(summary(list(map(ms, spans))) for spans in zip(*periods))
            print(f'| {effect} | {engine} | {pending}/{len(trials)} | {early}/{len(trials)} | {release} | {values} |')


if __name__ == '__main__':
    log = Path(sys.argv[1])
    render(log)
    if len(sys.argv) == 3:
        with Path(sys.argv[2]).open('w', newline='') as output:
            write_miss_ledger(log, output)
