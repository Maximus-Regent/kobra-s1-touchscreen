"""Offscreen snapshots and vblank-scheduled slide and fade transitions."""
import ctypes as ct
from array import array
from contextlib import contextmanager
import errno
import mmap
import os
from pathlib import Path
import select
import socket
import struct
import subprocess
import sys
import time

from cffi import FFI
from fx_scanout import Scanout

W, H = 800, 480
BYTES = W * H * 4
VBLANKS = {'slide': 22, 'fade': 17}  # 280/220 ms motion tokens at the panel's native cadence.
LIBS = Path(__file__).resolve().parent
JOB_TIMEOUT = .12
REPLY = struct.Struct('=qqqqii')
OP = {'rotate': 1, 'capture': 2, 'blit': 3, 'blend': 4, 'slide': 5, 'blend_rotate': 6, 'blend_probe': 7}

ffi = FFI()
ffi.cdef('''
    int fx_sync(int, int, int);
''')


class RgaJobRejected(RuntimeError):
    pass


class Compositor:
    def __init__(self, pipeline=None):
        available = next(int(row.split()[1]) for row in Path('/proc/meminfo').read_text().splitlines()
                         if row.startswith('MemAvailable:'))
        if available < (65 if pipeline is not None else 68) * 1024:
            raise RuntimeError(f'Insufficient CMA and app headroom ({available} KiB available)')
        self.device = Scanout(pipeline)
        self.pipeline = pipeline
        self.fds = []
        self.maps = []
        self.worker = self.channel = None
        self.worker_cpu = 0
        self.request_trace = []
        self.failed = False
        self.blend_trial_variant = None
        try:
            self.lib = ffi.dlopen(str(LIBS / 'fx_rga.so'))
            self.channel, worker_channel = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            with worker_channel:
                fds = (worker_channel.fileno(), *(page[2] for page in self.device.pages))
                self.worker = subprocess.Popen([sys.executable, '-B', str(LIBS / 'fx_worker.py'),
                                                *map(str, fds)], pass_fds=fds)
            self.channel.settimeout(2)
            rights = array('i')
            result, ancillary, flags, _ = self.channel.recvmsg(REPLY.size, socket.CMSG_SPACE(2 * rights.itemsize),
                                                                socket.MSG_CMSG_CLOEXEC)
            for level, kind, data in ancillary:
                if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                    rights.frombytes(data[:len(data) - len(data) % rights.itemsize])
            self.fds.extend(rights)
            self.result(result)
            if len(self.fds) != 2 or flags & (socket.MSG_CTRUNC | socket.MSG_TRUNC):
                raise RuntimeError('RGA worker did not send two snapshot descriptors')
            for fd in self.fds:
                self.maps.append(mmap.mmap(fd, BYTES))
        except BaseException:
            self.close()
            raise

    def close(self):
        try:
            if self.channel is not None:
                self.channel.close()
            if self.worker is not None:
                try:
                    if self.failed:
                        self.worker.kill()
                    self.worker.wait(timeout=.15)
                except subprocess.TimeoutExpired:
                    self.worker.kill()
            for mapping in self.maps:
                mapping.close()
            for fd in self.fds:
                os.close(fd)
        finally:
            self.device.close()
            if self.pipeline is not None:
                self.pipeline.previous = [(0, W, H)]

    def operation(self, name, *args):
        deadline = time.monotonic() + JOB_TIMEOUT
        sent = time.monotonic_ns()
        try:
            self.channel.settimeout(JOB_TIMEOUT)
            self.channel.sendall(struct.pack('=8i', OP[name], *args, *([0] * (7 - len(args)))))
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError('RGA request deadline elapsed')
            self.channel.settimeout(left)
            response = self.channel.recv(REPLY.size)
            return self.result(response, name, sent, time.monotonic_ns())
        except RgaJobRejected:
            self.failed = True
            raise
        except (OSError, RuntimeError) as error:
            self.failed = True
            raise RuntimeError(f'RGA {name}{args} failed: {error}') from error

    def result(self, reply, name=None, sent=0, received=0):
        if len(reply) != REPLY.size:
            raise RuntimeError('RGA worker exited without a result')
        elapsed, cpu, worker_start, worker_done, status, _ = REPLY.unpack(reply)
        self.worker_cpu += cpu
        if name is not None:
            self.request_trace.append(dict(operation=name, submitted_ns=sent, worker_start_ns=worker_start,
                                           worker_done_ns=worker_done, received_ns=received,
                                           ioctl_wall_ns=elapsed, worker_cpu_ns=cpu))
        if status == -errno.ETIMEDOUT:
            raise TimeoutError('RGA driver timed out')
        if status:
            raise RgaJobRejected(f'RGA worker returned {status}')
        return elapsed

    @contextmanager
    def pixels(self, index, *, write=True):
        fd = self.fds[index]
        if not write and self.lib.fx_sync(fd, 1, 0):
            raise RuntimeError('DMA_BUF_SYNC_START failed')
        try:
            with ffi.from_buffer('uint8_t[]', self.maps[index]) as pixels:
                yield pixels
        finally:
            if self.lib.fx_sync(fd, 0, int(write)):
                raise RuntimeError('DMA_BUF_SYNC_END failed')

    def copy_outgoing(self):
        if self.device.front is None:
            raise RuntimeError('No completed KMS page to capture')
        return self.operation('capture', self.device.front, 0)

    def commit(self):
        with self.pixels(1, write=False) as pixels:
            ffi.memmove(self.pipeline.shadow, pixels, BYTES)
        self.pipeline.previous = [(0, W, H)]

    def snapshot(self, lv, screen, page):
        if not hasattr(self, 'snapshot_library'):
            path = Path(lv.__file__).with_name(lv._target_library)
            self.lv_library = ct.CDLL(str(path), mode=ct.RTLD_GLOBAL)
            self.snapshot_library = ct.CDLL(str(LIBS / 'fx_snapshot.so'))
            self.take = self.snapshot_library.lv_snapshot_take_to_draw_buf
            self.take.argtypes = (ct.c_void_p, ct.c_int, ct.c_void_p)
            self.take.restype = ct.c_int
        start = time.monotonic_ns()
        draw = lv.ffi.new('lv_draw_buf_t *')
        color = lv.COLOR_FORMAT.XRGB8888.value
        with self.pixels(1) as pixels:
            address = int(ffi.cast('uintptr_t', pixels))
            ok = lv.RESULT.OK.value
            if lv._lvgl.lv_draw_buf_init(draw, W, H, color, W * 4, lv.ffi.cast('void *', address), BYTES) != ok:
                raise RuntimeError('Initialize LVGL DMA draw buffer')
            if self.take(int(lv.ffi.cast('uintptr_t', screen._pointer)), color,
                         int(lv.ffi.cast('uintptr_t', draw))) != ok:
                raise RuntimeError('Render LVGL snapshot')
            if (draw.header.w, draw.header.h, draw.header.stride) != (W, H, W * 4):
                raise RuntimeError('Unexpected LVGL snapshot layout')
        offscreen_ns = time.monotonic_ns() - start
        return offscreen_ns, self.orient_incoming(page)

    def orient_incoming(self, page):
        if self.device.pending is not None or page == self.device.front:
            raise RuntimeError('Cannot rotate into a visible or pending page')
        return [self.operation('rotate', page), self.operation('capture', page, 1)]

    def compose(self, page, kind, width, progress, direction, rail=False):
        if self.device.pending is not None or page == self.device.front:
            raise RuntimeError('Cannot compose into a visible or pending page')
        if kind == 'fade':
            rail_ns = self.operation('blit', 1, page, width, width, 0, W - width, H) if rail else 0
            alpha = round(progress * 255)
            if 0 < alpha < 255:
                if self.blend_trial_variant is not None:
                    return [self.operation('blend_probe', self.blend_trial_variant, page, width, H, alpha)], rail_ns
                return [self.operation('blend', page, 0, 0, width, H, alpha)], rail_ns
            return [self.operation('blit', int(alpha == 255), page, 0, 0, 0, width, H)], rail_ns
        shift = 2 * round(width * progress / 2)
        if shift == width:
            return [self.operation('blit', 1, page, 0, 0, 0, W if rail else width, H)], 0
        return [self.operation('slide', page, width, shift, direction, int(rail))], 0


class Transition:
    def __init__(self, compositor, kind, width, direction, *, anchor=None, anchor_wake=None):
        self.compositor = compositor
        self.device = compositor.device
        self.kind, self.width, self.direction = kind, width, direction
        self.count = VBLANKS[kind]
        self.cpu_start = time.thread_time_ns()
        self.worker_cpu_start = compositor.worker_cpu
        self.anchor_seq, self.anchor_ns = self.device.vblank() if anchor is None else anchor
        self.anchor_wake = anchor_wake
        self.event_wake = None
        self.page = self.device.prepare()
        self.rail_ready = set()
        self.index = 1
        self.prepared = None
        self.submitted = None
        self.frames = []
        self.skips = {}

    def slot(self, index):
        return index

    def deadline(self, index):
        return self.anchor_ns + self.slot(index) * self.device.period

    def submit_at(self):
        return self.deadline(self.index) - self.device.period + 400_000

    def wait(self, delay, evdev_fd=None):
        fds = [] if evdev_fd is None else [evdev_fd]
        if self.submitted is not None:
            fds.append(self.device.fd)
        elif self.prepared is not None:
            delay = min(delay, max(0, self.submit_at() - time.monotonic_ns()) / 1e9)
        ready, _, _ = select.select(fds, [], [], delay)
        if self.submitted is not None and self.device.fd in ready:
            self.event_wake = time.monotonic_ns()
        return evdev_fd in ready

    def collect(self, wait=0):
        cpu = time.thread_time_ns()
        event = self.device.event(wait) if wait else self.device.event()
        now = time.monotonic_ns()
        if event is None:
            if wait or now - self.submitted['queued_ns'] > 150_000_000:
                raise RuntimeError('Page flip event timed out')
            return False
        page, seq, ns = event
        woke = self.event_wake or self.device.last_event_wake_ns
        self.frames.append(dict(self.submitted, sequence=seq, presented_ns=ns,
                                event_wake_ns=woke, event_seen_ns=now, event_cpu_ns=time.thread_time_ns() - cpu))
        self.event_wake = None
        self.submitted = None
        self.page = 1 - page
        self.index += 1
        return True

    def submit(self):
        cpu = time.thread_time_ns()
        flip_start = time.monotonic_ns()
        self.device.queue_page(self.page)
        self.submitted = dict(self.prepared, queued_ns=time.monotonic_ns(),
                              flip_start_ns=flip_start, queue_cpu_ns=time.thread_time_ns() - cpu)
        self.prepared = None

    def finish(self):
        if self.submitted is not None:
            self.collect(.15)
        if self.index > self.count:
            return
        self.index = self.count
        start, cpu, worker = time.monotonic_ns(), time.thread_time_ns(), self.compositor.worker_cpu
        self.compositor.request_trace.clear()
        durations, _ = self.compositor.compose(self.page, self.kind, W, 1.0, self.direction)
        self.prepared = dict(index=self.count, target_sequence=None, progress=1.0,
                             rga_ns=durations, rail_ns=0, compose_start_ns=start,
                             jobs=self.compositor.request_trace.copy(),
                             worker_cpu_ns=self.compositor.worker_cpu - worker,
                             compose_done_ns=time.monotonic_ns(), compose_cpu_ns=time.thread_time_ns() - cpu)
        self.submit()
        self.collect(.15)

    def step(self):
        if self.submitted is not None and not self.collect():
            return False
        if self.index > self.count:
            return True
        if self.prepared is None:
            cpu = time.thread_time_ns()
            now = time.monotonic_ns()
            while self.index < self.count and self.deadline(self.index) <= now:
                self.skips[self.index] = now
                self.index += 1
            t = self.index / self.count
            eased = 1 - (1 - t) ** 3  # Motion track's cubic ease-out.
            if self.kind == 'slide':
                # Reserve a distinct two-pixel position for each slot in the ease-out tail.
                shift = min(2 * round(self.width * eased / 2), self.width - 2 * (self.count - self.index))
                progress = shift / self.width
            else:
                alpha = min(round(255 * eased), 255 - (self.count - self.index))
                progress = alpha / 255
            start = time.monotonic_ns()
            worker = self.compositor.worker_cpu
            rail = self.width < W and self.page not in self.rail_ready
            if rail:
                self.rail_ready.add(self.page)
            self.compositor.request_trace.clear()
            durations, rail_ns = self.compositor.compose(self.page, self.kind, self.width, progress, self.direction, rail)
            self.prepared = dict(index=self.index, target_sequence=(self.anchor_seq + self.slot(self.index)) & 0xffffffff,
                                 progress=progress, rga_ns=durations, rail_ns=rail_ns, rail_update=rail, compose_start_ns=start,
                                 jobs=self.compositor.request_trace.copy(),
                                 worker_cpu_ns=self.compositor.worker_cpu - worker,
                                 compose_done_ns=time.monotonic_ns(), compose_cpu_ns=time.thread_time_ns() - cpu)
        if time.monotonic_ns() >= self.submit_at():
            self.submit()
        return False

    def missed_vblanks(self):
        presented = {frame['sequence'] for frame in self.frames}
        records = []
        for index in range(1, self.count + 1):
            expected = (self.anchor_seq + self.slot(index)) & 0xffffffff
            if expected in presented:
                continue
            deadline = self.deadline(index)
            previous = next((f for f in reversed(self.frames) if f['presented_ns'] < deadline), None)
            related = next((f for f in self.frames if f['index'] == index), None)
            if related is None:
                related = next((f for f in reversed(self.frames)
                                if f['index'] < index and f['compose_start_ns'] <= deadline <= f['presented_ns']), None)
            vblank_ns = previous['presented_ns'] if previous else self.anchor_ns
            wake_ns = previous['event_wake_ns'] if previous else self.anchor_wake
            records.append(dict(index=index, sequence=expected, deadline_ns=deadline,
                                previous_vblank_ns=vblank_ns, resumed_ns=wake_ns,
                                wake_latency_ns=None if wake_ns is None else wake_ns - vblank_ns,
                                skipped_at_ns=self.skips.get(index),
                                attempted_index=None if related is None else related['index'],
                                jobs=[] if related is None else related['jobs'],
                                flip_ioctl_ns=None if related is None else related['queued_ns'] - related['flip_start_ns'],
                                flip_start_ns=None if related is None else related['flip_start_ns'],
                                flip_end_ns=None if related is None else related['queued_ns']))
        return records
