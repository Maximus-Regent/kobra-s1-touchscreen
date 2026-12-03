"""Calculate wall-window CPU, IRQ, task, context-switch, and memory deltas from samples."""
import collections
import json
import pathlib
import re
import statistics
import sys


def kernel_stat(snapshot, key):
    return [int(value) for line in snapshot['stat'].splitlines() if line.split()[0] == key
            for value in line.split()[1:]]


def memory_kib(snapshot, key):
    return int(re.search(r'^' + key + r':\s+(\d+)', snapshot['meminfo'], re.M)[1])


def deltas(a, b):
    return [after - before for before, after in zip(a, b)]


def counters(snapshot, key):
    result = {}
    for line in snapshot[key].splitlines()[1:]:
        match = re.match(r'\s*([^:]+):\s+(\d+)\s*(.*?)\s*$', line)
        if match:
            number, count, detail = match.groups()
            result[number + (' ' + detail if detail else '')] = int(count)
    return result


def ranges(rate):
    return f'{min(rate):.2f}–{max(rate):.2f}'


def summary(label, frames):
    before, after = frames[0], frames[-1]
    elapsed = after['time'] - before['time']
    if elapsed < (20 if '/service-' in label or label.endswith('/stock-ui-present') else 60):
        print(f'## {label} — incomplete, {elapsed:.1f} s')
        return
    totals = deltas(kernel_stat(before, 'cpu'), kernel_stat(after, 'cpu'))[:8]
    ticks = sum(totals)
    switches = deltas(kernel_stat(before, 'ctxt'), kernel_stat(after, 'ctxt'))[0] / elapsed
    intr = deltas(kernel_stat(before, 'intr'), kernel_stat(after, 'intr'))[0] / elapsed
    brightness = ', '.join(dict.fromkeys(row['brightness'] for row in frames))
    avails = [memory_kib(row, 'MemAvailable') / 1024 for row in frames]
    print(f'## {label} — {elapsed:.1f} s')
    print(f'\nBrightness {brightness}. Panel owner values {sorted({tuple(row["lock"]) for row in frames})}. '
          f'MemAvailable median {statistics.median(avails):.2f} MiB ({ranges(avails)}). '
          f'Observed established Moonraker connections {sorted({tuple(row["listeners"]) for row in frames})}.')
    bins = ('user', 'nice', 'system', 'idle', 'iowait', 'irq', 'softirq', 'steal')
    print('\n' + ', '.join(f'{key} {value * 100 / ticks:.2f}%' for key, value in zip(bins, totals))
          + f'. System {switches:.1f} context switches/s and {intr:.1f} interrupts/s.')
    processes, threads = [], []
    for pid, old in before['processes'].items():
        new = after['processes'].get(pid)
        if not new or new['start'] != old['start']:
            continue
        name = new.get('role') or new['name']
        total = (new['ticks'] - old['ticks']) * 100 / ticks
        pieces = []
        for a, b in zip(frames, frames[1:]):
            left = a['processes'].get(pid)
            right = b['processes'].get(pid)
            if left and right and old['start'] == left['start'] == right['start']:
                section_ticks = sum(deltas(kernel_stat(a, 'cpu'), kernel_stat(b, 'cpu'))[:8])
                pieces.append((right['ticks'] - left['ticks']) * 100 / section_ticks)
        switches = [0, 0]
        for tid, left in old['threads'].items():
            right = new['threads'].get(tid)
            if not right or right['start'] != left['start']:
                continue
            context = [(right.get(key, 0) - left.get(key, 0)) / elapsed for key in
                       ('voluntary_ctxt_switches', 'nonvoluntary_ctxt_switches')]
            switches = [a + b for a, b in zip(switches, context)]
            threads.append(((right['ticks'] - left['ticks']) * 100 / ticks, name, tid, right, context))
        processes.append((total, name, pid, new, switches, pieces))
    stable_accounted = sum(row[0] for row in processes)
    print(f'Stable PID CPU sum {stable_accounted:.2f}% (interrupt accounting may overlap; excludes changed PIDs).')
    print('\n| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|')
    for cpu, name, pid, row, context, pieces in sorted(processes, reverse=True):
        private = sum(row.get(key, 0) for key in ('Private_Clean', 'Private_Dirty', 'Private_Hugetlb'))
        pss = f'{row["Pss"] / 1024:.2f}' if 'Pss' in row else '—'
        uss = f'{private / 1024:.2f}' if 'Pss' in row else '—'
        child = (row.get('child_ticks', 0) - before['processes'][pid].get('child_ticks', 0)) * 100 / ticks
        print(f'| {name} | {pid} | {cpu:.2f}% | {ranges(pieces)} | {row["nice"]} | {row.get("VmRSS", 0) / 1024:.2f} '
              f'| {pss} | {uss} | {context[0]:.1f} / {context[1]:.1f} | {child:.2f}% | {row.get("wchan", "")} |')
    print('\n| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |')
    print('|---|---:|---|---:|---:|---:|---:|')
    for cpu, name, tid, row, context in sorted(threads, reverse=True):
        print(f'| {name} | {tid} | {row["name"]} | {cpu:.2f}% | {row["nice"]} | {row["policy"]} '
              f'| {context[0]:.1f} / {context[1]:.1f} |')
    for key in ('interrupts', 'softirqs'):
        left, right = counters(before, key), counters(after, key)
        print(f'\n{key.capitalize()} events/s\n')
        for name, rate in sorted(((name, (end - left.get(name, end)) / elapsed) for name, end in right.items()),
                                 key=lambda item: -item[1]):
            if rate:
                print(f'- {name} {rate:.2f}')
    print()


for path in sys.argv[1:]:
    groups = collections.defaultdict(list)
    for line in pathlib.Path(path).read_text().splitlines():
        frame = json.loads(line)
        label = frame.get('label', 'deployed')
        groups[label].append(frame)
    for label, snapshots in groups.items():
        summary(pathlib.Path(path).stem + '/' + label, snapshots)
