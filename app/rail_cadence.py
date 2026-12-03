"""Opt-in timing from this process's Linux thread counters."""
import ctypes as ct
import errno
import json
import logging
import os
import threading
import time


class ThreadUsage(ct.Structure):
    # Linux struct rusage has two timevals and 12 accounting fields before
    # the context-switch counters. Each member uses the libc long ABI.
    _fields_ = [('accounting', ct.c_long * 16), ('voluntary', ct.c_long), ('involuntary', ct.c_long)]


getrusage = getattr(ct.PyDLL(None), 'getrusage', None)
if getrusage is not None:
    getrusage.argtypes = (ct.c_int, ct.POINTER(ThreadUsage))
    getrusage.restype = ct.c_int


def thread_cpu(ui_tid):
    result = {ui_tid: time.thread_time_ns()}
    for thread in threading.enumerate():
        tid = thread.native_id
        if tid is None or tid == ui_tid:
            continue
        # Linux CPUCLOCK_SCHED | CPUCLOCK_PERTHREAD. The clock takes a kernel
        # TID, so a worker that exited during sampling fails without using a
        # retired pthread handle.
        try:
            result[tid] = time.clock_gettime_ns((~tid << 3) | 6)
        except OSError:
            continue
    return result


class SchedulerSample:
    """Open the optional UI schedstat once, outside navigation."""

    def __init__(self):
        self.fd = -1
        self.sched_fd = -1
        self.error = None
        self.source = None
        tid = threading.get_native_id()
        paths = [f'/proc/self/task/{tid}/schedstat']
        if tid == os.getpid():
            paths.append('/proc/self/schedstat')
        for path in paths:
            try:
                self.fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
            except OSError as error:
                self.error = errno.errorcode.get(error.errno, 'unknown')
                continue
            if self.read() is not None:
                self.source = 'schedstat'
                return
            self.error = 'unreadable'
            self.close()
        # Some kernels expose wait_sum through sched even without schedstat.
        try:
            self.sched_fd = os.open(f'/proc/self/task/{tid}/sched', os.O_RDONLY | os.O_CLOEXEC)
        except OSError:
            return
        if self.read() is not None:
            self.source = 'sched:wait_sum'
        else:
            self.close()

    def read(self):
        try:
            if self.fd >= 0:
                _, delay, slices = map(int, os.pread(self.fd, 128, 0).split()[:3])
                return delay, slices
            if self.sched_fd >= 0:
                for line in os.pread(self.sched_fd, 4096, 0).splitlines():
                    field, _, value = line.partition(b':')
                    if field.strip() == b'se.statistics.wait_sum':
                        whole, _, fractional = value.strip().partition(b'.')
                        return int(whole) * 1_000_000 + int((fractional + b'000000')[:6]), None
        except (OSError, ValueError):
            return None
        return None

    def close(self):
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1
        if self.sched_fd >= 0:
            os.close(self.sched_fd)
            self.sched_fd = -1


class TransitionTrace:
    def __init__(self, scheduler, effect):
        self.token = None
        self.effect = effect
        self.scheduler = scheduler
        self.fd = scheduler.fd if scheduler is not None else -1
        self.ui_tid = threading.get_native_id()
        try:
            self.nice = os.getpriority(os.PRIO_PROCESS, 0)
        except OSError:
            self.nice = None
        self.before = thread_cpu(self.ui_tid)
        self.usage = self.thread_usage()
        self.sched_before = scheduler.read() if scheduler is not None else None
        self.start_ns = time.monotonic_ns()
        self.frames = []
        self.paints = []
        self.yields = []
        self.end_ns = None

    def stop(self):
        self.end_ns = time.monotonic_ns()
        self.after = thread_cpu(self.ui_tid)
        self.end_usage = self.thread_usage()
        self.sched_after = self.scheduler.read() if self.scheduler is not None else None

    @staticmethod
    def thread_usage():
        usage = ThreadUsage()
        if getrusage is not None and getrusage(1, ct.byref(usage)) == 0:  # Linux RUSAGE_THREAD
            return usage

    def finish(self, presented):
        if self.end_ns is None:
            self.stop()
        threads = []
        for tid in sorted(self.before.keys() & self.after.keys()):
            ui = tid == self.ui_tid
            row = dict(tid=tid, role='ui' if ui else 'worker', python=True,
                       cpu_ns=self.after[tid] - self.before[tid], run_delay_ns=None, slices=None,
                       voluntary=None, involuntary=None)
            if ui:
                if self.usage is not None and self.end_usage is not None:
                    row['voluntary'] = self.end_usage.voluntary - self.usage.voluntary
                    row['involuntary'] = self.end_usage.involuntary - self.usage.involuntary
                if self.sched_before is not None and self.sched_after is not None:
                    delay, slices = self.sched_before
                    row['run_delay_ns'] = self.sched_after[0] - delay
                    if slices is not None:
                        row['slices'] = self.sched_after[1] - slices
            threads.append(row)
        if self.scheduler is None:
            source = 'unconfigured'
        else:
            source = (self.scheduler.source if self.sched_after is not None
                      else self.scheduler.error or 'unreadable')
        logging.getLogger('ui').info('rail cadence %s', json.dumps(dict(
            tap_ns=self.token, effect=self.effect, presented=presented, nice=self.nice, yields=self.yields,
            start_ns=self.start_ns, duration_ns=self.end_ns - self.start_ns, scheduler_source=source,
            threads=threads, new_tids=sorted(self.after.keys() - self.before.keys()),
            exited_tids=sorted(self.before.keys() - self.after.keys()), frames=self.frames,
            paints=self.paints), separators=(',', ':')))
