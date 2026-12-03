"""Opt-in slide diagnostics using this application's Linux thread counters."""
import json
import logging
import os
from pathlib import Path
import threading
import time


log = logging.getLogger('ui')
OWN_TASKS = Path('/proc/self/task')


def thread_counters():
    result = {}
    try:
        for task in OWN_TASKS.iterdir():
            try:
                switches = dict(line.split(':', 1) for line in (task / 'status').read_text().splitlines()
                                if line.startswith(('voluntary_ctxt_switches:', 'nonvoluntary_ctxt_switches:')))
                voluntary = int(switches['voluntary_ctxt_switches'])
                involuntary = int(switches['nonvoluntary_ctxt_switches'])
            except (OSError, KeyError, ValueError):
                continue  # A thread may have exited during the sample.
            try:
                cpu, delay, slices = map(int, (task / 'schedstat').read_text().split()[:3])
            except (OSError, ValueError):
                cpu = delay = slices = None
            result[int(task.name)] = (cpu, delay, slices, voluntary, involuntary)
    except OSError:
        pass
    return result


class SlideTrace:
    def __init__(self):
        self.token = None
        self.ui_tid = threading.get_native_id()
        try:
            self.nice = os.getpriority(os.PRIO_PROCESS, 0)
            self.fd = os.open(OWN_TASKS / str(self.ui_tid) / 'schedstat', os.O_RDONLY | os.O_CLOEXEC)
        except OSError:
            self.fd = -1
        self.python_tids = {thread.native_id for thread in threading.enumerate()}
        self.before = thread_counters()
        self.start_ns = time.monotonic_ns()
        self.frames = []
        self.yields = []
        self.end_ns = None

    def stop(self):
        self.end_ns = time.monotonic_ns()
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1
        self.after = thread_counters()

    def finish(self, presented):
        if self.end_ns is None:
            self.stop()
        after = self.after
        names = ('cpu_ns', 'run_delay_ns', 'slices', 'voluntary', 'involuntary')
        threads = [dict(tid=tid, role='ui' if tid == self.ui_tid else 'worker', python=tid in self.python_tids,
                        **dict(zip(names, (b - a if a is not None and b is not None else None
                                           for a, b in zip(self.before[tid], after[tid])))))
                   for tid in sorted(self.before.keys() & after.keys())]
        log.info('rail cadence %s', json.dumps(dict(tap_ns=self.token, presented=presented,
                                                   nice=getattr(self, 'nice', None), yields=self.yields,
                                                   duration_ns=self.end_ns - self.start_ns, threads=threads,
                                                   new_tids=sorted(after.keys() - self.before.keys()),
                                                   exited_tids=sorted(self.before.keys() - after.keys()),
                                                   frames=self.frames), separators=(',', ':')))
