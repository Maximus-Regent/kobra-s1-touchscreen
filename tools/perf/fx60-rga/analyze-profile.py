"""Extract one row per missed target vblank and summarize the timed stages."""
from collections import defaultdict
import csv
from pathlib import Path
import sys

from summarize import rows, series


root = Path(sys.argv[1])
log = root / 'printer' / 'session.log'
trace = rows(log if log.exists() else root / 'session.log')
priority = root / 'printer' / 'priority.log'
if priority.exists() and not any(row.get('phase') == 'priority' for row in trace):
    trace.extend(rows(priority))
blocks = defaultdict(list)
for row in trace:
    if row.get('event') == 'transition' and row.get('phase'):
        blocks[row['phase'], row['engine'], row['mode'], row['width'], row['nice']].append(row)


def ms(ns):
    return None if ns is None else ns / 1e6


def interval(before, after, start, end):
    """Limit a timing segment to the nominal scheduling window."""
    if before is None or after is None:
        return 0.0
    return max(0, min(after, end) - max(before, start)) / 1e6


def missed(run, row):
    end = row['deadline_ns']
    start = end - run['period_ns']
    jobs = row['jobs']
    worker_start = jobs[0]['worker_start_ns'] if jobs else None
    worker_done = jobs[-1]['worker_done_ns'] if jobs else None
    request_start = jobs[0]['submitted_ns'] if jobs else None
    request_end = jobs[-1]['received_ns'] if jobs else None
    # If an earlier frame was still in flight, distinguish the time waiting
    # for scanout from the portion of its RGA request inside the slot.
    rga_in_window = sum(interval(job['worker_start_ns'], job['worker_done_ns'], start, end) for job in jobs)
    ipc_in_window = sum(interval(job['submitted_ns'], job['worker_start_ns'], start, end) +
                        interval(job['worker_done_ns'], job['received_ns'], start, end) for job in jobs)
    wake_in_window = interval(row['previous_vblank_ns'], row['resumed_ns'], start, end)
    in_ioctl = interval(row['flip_start_ns'], row['flip_end_ns'], start, end)
    return dict(slot=row['index'], sequence=row['sequence'], skipped_before_compose=row['skipped_at_ns'] is not None,
                attempted_slot=row['attempted_index'], wake_ms=ms(row['wake_latency_ns']),
                request_ms=None if request_end is None else ms(request_end - request_start),
                submit_to_worker_ms=None if worker_start is None else ms(worker_start - request_start),
                submit_to_done_ms=None if worker_done is None else ms(worker_done - request_start),
                worker_ms=None if worker_done is None else ms(worker_done - worker_start),
                done_to_receive_ms=None if worker_done is None else ms(request_end - worker_done),
                librga_ioctl_ms=None if not jobs else ms(sum(job['ioctl_wall_ns'] for job in jobs)),
                flip_ioctl_ms=ms(row['flip_ioctl_ns']), wake_in_window_ms=wake_in_window,
                worker_in_window_ms=rga_in_window, ipc_in_window_ms=ipc_in_window, flip_in_window_ms=in_ioctl)


header = ('phase', 'engine', 'mode', 'width', 'nice', 'run')
fields = ('slot', 'sequence', 'skipped_before_compose', 'attempted_slot', 'wake_ms', 'request_ms',
          'submit_to_worker_ms', 'submit_to_done_ms', 'worker_ms', 'done_to_receive_ms',
          'librga_ioctl_ms', 'flip_ioctl_ms', 'wake_in_window_ms', 'worker_in_window_ms', 'ipc_in_window_ms',
          'flip_in_window_ms')

with (root / 'missed-vblanks.csv').open('w', newline='') as stream:
    writer = csv.DictWriter(stream, header + fields)
    writer.writeheader()
    print('| Phase | Engine | Transition | Extent | Nice | Runs | Missed slots total | '
          'Wake all flips | Wake at missed slots | Submit to done at missed slots | '
          'Request at missed slots | Librga at missed slots | Flip ioctl at missed slots |')
    print('| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for key, runs in blocks.items():
        misses = []
        wakes = []
        for run in runs:
            wakes.extend(ms(frame['event_wake_ns'] - frame['presented_ns']) for frame in run['frames'])
            for row in run['missed_vblanks']:
                record = missed(run, row)
                misses.append(record)
                writer.writerow(dict(zip(header, (*key, run['run'])), **record))
        timings = [series([row[field] for row in misses if row[field] is not None])
                   for field in ('wake_ms', 'submit_to_done_ms', 'request_ms', 'librga_ioctl_ms', 'flip_ioctl_ms')]
        values = (*key, len(runs), len(misses), series(wakes), *timings)
        print('| ' + ' | '.join(map(str, values)) + ' |')
