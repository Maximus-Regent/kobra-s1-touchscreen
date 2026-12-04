"""Rockchip KMS scanout for the Kobra S1 panel."""
import ctypes as ct
from dataclasses import dataclass
import errno
import fcntl
import logging
import mmap
import os
from pathlib import Path
import re
import select
import struct
import time
from pixel_memory import buffer as pixel_buffer
from ui_motion import RAIL_MAX_SLOTS


class Resources(ct.Structure):
    _fields_ = [('count_fbs', ct.c_int), ('fbs', ct.POINTER(ct.c_uint32)),
                ('count_crtcs', ct.c_int), ('crtcs', ct.POINTER(ct.c_uint32)),
                ('count_connectors', ct.c_int), ('connectors', ct.POINTER(ct.c_uint32)),
                ('count_encoders', ct.c_int), ('encoders', ct.POINTER(ct.c_uint32)),
                ('min_width', ct.c_uint32), ('max_width', ct.c_uint32),
                ('min_height', ct.c_uint32), ('max_height', ct.c_uint32)]


class Mode(ct.Structure):
    _fields_ = [('clock', ct.c_uint32)] + [(field, ct.c_uint16) for field in (
        'hdisplay', 'hsync_start', 'hsync_end', 'htotal', 'hskew',
        'vdisplay', 'vsync_start', 'vsync_end', 'vtotal', 'vscan',
    )] + [('vrefresh', ct.c_uint32), ('flags', ct.c_uint32), ('type', ct.c_uint32), ('name', ct.c_char * 32)]


class Crtc(ct.Structure):
    _fields_ = [(field, ct.c_uint32) for field in ('crtc_id', 'buffer_id', 'x', 'y', 'width', 'height')]
    _fields_ += [('mode_valid', ct.c_int), ('mode', Mode), ('gamma_size', ct.c_int)]


class DumbBuffer(ct.Structure):
    _fields_ = [(field, ct.c_uint32) for field in ('height', 'width', 'bpp', 'flags', 'handle', 'pitch')]
    _fields_ += [('size', ct.c_uint64)]


class DumbMap(ct.Structure):
    _fields_ = [('handle', ct.c_uint32), ('pad', ct.c_uint32), ('offset', ct.c_uint64)]


SIZE = 800 * 480 * 4
STRIDE = 800 * 4
SNAPSHOT_LIMIT = 5
MIN_CMA_FREE_KIB = 8 * 1024
FULL_FRAME = (0, 800, 480)
MEMORY_FLOOR = 60 * 1024
MEMORY_SHED_KIB = 66 * 1024
MEMORY_RECOVER_KIB = 70 * 1024
MIRROR_IDLE = .5
MIRROR_MAX_AGE = 2.0
MIRROR_TOUCH_MAX_AGE = 10.0
MAX_STALE_RECTS = 16
DRM_ERRORS = (OSError, RuntimeError)
NATIVE_RAIL = os.environ.get('KOBRA_NATIVE_RAIL', '1') != '0'
TRACE_RAIL = os.environ.get('KOBRA_RAIL_SCHED_TRACE') == '1'
_damage_fallback_logged = False
if TRACE_RAIL:
    from rail_cadence import SchedulerSample, TransitionTrace

# Keep the descriptor for the process lifetime. Worker and UI threads read
# independently at offset zero when they need a fresh admission decision.
try:
    _MEMINFO_FD = os.open('/proc/meminfo', os.O_RDONLY)
except OSError:
    _MEMINFO_FD = None


def _damage_functions(path):
    try:
        library = ct.CDLL(str(path))
    except OSError:
        return None, None
    copy = getattr(library, 'fx_copy_damage', None)
    rotate = getattr(library, 'fx_rotate_damage', None)
    if copy is not None:
        copy.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_uint, ct.c_uint]
        copy.restype = None
    if rotate is not None:
        rotate.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_uint, ct.c_uint, ct.c_uint]
        rotate.restype = None
    return copy, rotate


def memory_fields():
    with open('/proc/meminfo') as info:
        return {name: int(value.split()[0]) for name, value in (line.split(':', 1) for line in info)
                if name in ('MemAvailable', 'CmaReleased', 'CmaFree')}


def available_kib():
    if _MEMINFO_FD is not None:
        try:
            data = os.pread(_MEMINFO_FD, 256, 0)
            for row in data.split(b'\n')[:-1]:
                if row.startswith(b'MemAvailable:'):
                    return int(row.split()[1])
        except (OSError, ValueError, IndexError):
            pass
    return memory_fields().get('MemAvailable', 0)


def cma_released_kib():
    return memory_fields().get('CmaReleased', 0)


def recovery_path():
    return Path(os.environ.get('KOBRA_FBCON_STATE', '/tmp/kobra-ui.fbcon'))


def fbcon_id():
    # Only inspect this known-safe DRM debugfs file. Never select a foreign FB.
    inventory = Path('/sys/kernel/debug/dri/0/framebuffer').read_text()
    ids = re.findall(r'^framebuffer\[(\d+)\]:\n\s+allocated by = \[fbcon\]$', inventory, re.M)
    if len(ids) != 1:
        raise RuntimeError('Expected one fbcon framebuffer')
    return int(ids[0])


class Display:
    def __init__(self, *, recovering=False):
        library = ct.CDLL('libdrm.so.2', use_errno=True)
        u32p = ct.POINTER(ct.c_uint32)
        library.drmIsMaster.argtypes = (ct.c_int,)
        library.drmModeGetResources.argtypes = (ct.c_int,)
        library.drmModeGetResources.restype = ct.POINTER(Resources)
        library.drmModeFreeResources.argtypes = (ct.POINTER(Resources),)
        library.drmModeGetCrtc.argtypes = (ct.c_int, ct.c_uint32)
        library.drmModeGetCrtc.restype = ct.POINTER(Crtc)
        library.drmModeFreeCrtc.argtypes = (ct.POINTER(Crtc),)
        library.drmModeAddFB2.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.c_uint32,
                                         u32p, u32p, u32p, u32p, ct.c_uint32)
        library.drmModePageFlip.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.c_uint32, ct.c_void_p)
        library.drmModeRmFB.argtypes = (ct.c_int, ct.c_uint32)
        library.drmModeSetCrtc.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.c_uint32, ct.c_uint32,
                                          u32p, ct.c_int, ct.POINTER(Mode))
        library.drmPrimeHandleToFD.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.POINTER(ct.c_int))
        library.drmPrimeFDToHandle.argtypes = (ct.c_int, ct.c_int, ct.POINTER(ct.c_uint32))
        self.library = library
        self.native_rail = True
        self.fd = os.open('/dev/dri/card0', os.O_RDWR | os.O_CLOEXEC | os.O_NONBLOCK)
        try:
            if library.drmIsMaster(self.fd) != 1:
                raise RuntimeError('A different process is DRM master')
            resources = library.drmModeGetResources(self.fd)
            if not resources:
                raise OSError(ct.get_errno(), 'Cannot read DRM resources')
            try:
                if resources.contents.count_connectors != 1:
                    raise RuntimeError('Expected one connector')
                self.connector = resources.contents.connectors[0]
                crtcs = resources.contents.crtcs[:resources.contents.count_crtcs]
                console = fbcon_id()
                if recovering:
                    record = recovery_path().read_bytes()
                    connector = struct.unpack_from('=I', record)[0]
                    self.original = Crtc.from_buffer_copy(record, 4)
                    if connector != self.connector or self.original.crtc_id not in crtcs:
                        raise RuntimeError('Saved fbcon route does not match DRM resources')
                    if self.original.buffer_id != console:
                        raise RuntimeError('Saved fbcon framebuffer is no longer valid')
                else:
                    active = [self.read_crtc(crtc_id) for crtc_id in crtcs]
                    active = [crtc for crtc in active if crtc.mode_valid and crtc.buffer_id == console]
                    if len(active) != 1:
                        raise RuntimeError('Expected fbcon to be scanning out')
                    self.original = active[0]
                if (self.original.width, self.original.height, self.original.x, self.original.y) != (800, 480, 0, 0):
                    raise RuntimeError('Expected the Kobra S1 800x480 mode')
            finally:
                library.drmModeFreeResources(resources)
        except BaseException:
            os.close(self.fd)
            raise

    def remember_console(self):
        path = recovery_path()
        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile(dir=path.parent, prefix=path.name + '.', delete=False) as file:
            staged = Path(file.name)
            try:
                file.write(struct.pack('=I', self.connector) + bytes(self.original))
                file.close()
                staged.replace(path)
            finally:
                staged.unlink(missing_ok=True)

    def read_crtc(self, crtc_id):
        ref = self.library.drmModeGetCrtc(self.fd, crtc_id)
        if not ref:
            raise OSError(ct.get_errno(), 'Cannot read DRM CRTC')
        try:
            return Crtc.from_buffer_copy(ref.contents)
        finally:
            self.library.drmModeFreeCrtc(ref)

    def create_buffer(self):
        dumb = DumbBuffer(height=480, width=800, bpp=32)
        # DRM_IOCTL_MODE_CREATE_DUMB and DRM_IOCTL_MODE_MAP_DUMB.
        fcntl.ioctl(self.fd, 0xc02064b2, dumb)
        data = None
        try:
            mapping = DumbMap(handle=dumb.handle)
            fcntl.ioctl(self.fd, 0xc01064b3, mapping)
            data = mmap.mmap(self.fd, dumb.size, offset=mapping.offset)
            pitch = (ct.c_uint32 * 4)(dumb.pitch)
            handles = (ct.c_uint32 * 4)(dumb.handle)
            offsets = (ct.c_uint32 * 4)()
            fb_id = ct.c_uint32()
            if self.library.drmModeAddFB2(self.fd, 800, 480, 0x34325258, handles, pitch, offsets, ct.byref(fb_id), 0):
                raise OSError(ct.get_errno(), 'Cannot register a dumb XRGB8888 framebuffer')
        except BaseException:
            if data is not None:
                data.close()
            fcntl.ioctl(self.fd, 0xc00464b4, ct.c_uint32(dumb.handle))  # DESTROY_DUMB
            raise
        return fb_id.value, dumb.handle, dumb.pitch, data

    def flip(self, fb_id):
        start = time.monotonic_ns()
        self.queue(fb_id)
        self.wait()
        return (time.monotonic_ns() - start) / 1e6

    def import_snapshot(self, fd):
        handle, fb_id = ct.c_uint32(), ct.c_uint32()
        if self.library.drmPrimeFDToHandle(self.fd, fd, ct.byref(handle)):
            raise OSError(ct.get_errno(), 'Cannot import CMA snapshot')
        pitch = (ct.c_uint32 * 4)(STRIDE)
        handles = (ct.c_uint32 * 4)(handle.value)
        offsets = (ct.c_uint32 * 4)()
        if self.library.drmModeAddFB2(self.fd, 800, 480, 0x34325258, handles, pitch, offsets, ct.byref(fb_id), 0):
            error = ct.get_errno()
            self.close_handle(handle.value)
            raise OSError(error, 'Cannot register CMA snapshot framebuffer')
        return fb_id.value, handle.value

    def close_handle(self, handle):
        fcntl.ioctl(self.fd, 0x40086409, struct.pack('=II', handle, 0))

    def queue(self, fb_id):
        # Request a completion event and let KMS switch at vblank.
        self.queue_ns = time.monotonic_ns()
        if self.library.drmModePageFlip(self.fd, self.original.crtc_id, fb_id, 1, None):
            raise OSError(ct.get_errno(), 'DRM page flip failed')
        self.queue_return_ns = time.monotonic_ns()
        self.flip_deadline = self.queue_return_ns / 1e9 + .5

    def wait(self):
        deadline = self.flip_deadline
        while select.select([self.fd], [], [], max(0, deadline - time.monotonic()))[0]:
            timestamp = self.drain_events()
            if timestamp is not None:
                return timestamp
            if time.monotonic() >= deadline:
                break
        raise RuntimeError('DRM page flip event did not arrive')

    def drain_events(self):
        try:
            events = os.read(self.fd, 4096)
        except BlockingIOError:
            return None
        if not events:
            raise RuntimeError('DRM event stream closed')
        offset = 0
        while offset < len(events):
            if offset + 8 > len(events):
                raise RuntimeError('Truncated DRM event')
            event, size = struct.unpack_from('=II', events, offset)
            if size < 8 or offset + size > len(events):
                raise RuntimeError('Malformed DRM event')
            if event == 2 and size >= 32:
                seconds, micros, self.flip_sequence = struct.unpack_from('=III', events, offset + 16)
                return seconds * 1_000_000_000 + micros * 1000
            offset += size
        return None

    def restore(self):
        mode = self.original
        current = self.read_crtc(mode.crtc_id)
        if current.buffer_id == mode.buffer_id and current.mode_valid:
            return
        # Works with a disabled primary plane too, including after SIGKILL
        # when a different, non-master client still has card0 open.
        connector = ct.c_uint32(self.connector)
        if self.library.drmModeSetCrtc(self.fd, mode.crtc_id, mode.buffer_id, mode.x, mode.y,
                                       ct.byref(connector), 1, ct.byref(mode.mode)):
            raise OSError(ct.get_errno(), 'Cannot restore the fbdev CRTC')
        if self.read_crtc(mode.crtc_id).buffer_id != mode.buffer_id:
            raise RuntimeError('Restoring the original CRTC framebuffer did not take effect')


@dataclass(frozen=True, eq=False)
class Page:
    fb_id: int
    handle: int
    pitch: int
    pixels: object


@dataclass(eq=False)
class Snapshot:
    page: Page
    fd: int
    mapping: object

    @property
    def pixels(self):
        return self.page.pixels

    def sync(self, *, start, write=False):
        flags = (2 if write else 1) | (0 if start else 4)
        fcntl.ioctl(self.fd, 0x40086200, struct.pack('=Q', flags))


class TransitionRenderError(Exception):
    """A producer failed before submitting a DRM page."""


@dataclass
class Transition:
    producer: object
    on_finished: object
    slots: int
    next_slot: int = 1
    final_page: Page | None = None
    first_deadline: float | None = None
    first_timed_out: bool = False
    first_frame_ns: int | None = None
    prepared_slot: int | None = None
    pending_slot: int | None = None
    trace: 'TransitionTrace | None' = None
    commit_batch: tuple | None = None


class Scanout:
    """Keep front and pending pages immutable while preparing the next frame."""

    snapshot_min_kib = MEMORY_SHED_KIB

    def __init__(self, ffi, framebuffer, *, rotate_xrgb180=False, touching=None):
        global _damage_fallback_logged
        if available_kib() < 67 * 1024:
            raise RuntimeError('Not enough available memory for KMS scanout')

        self._ffi = ffi
        path = Path(__file__).with_name('artifacts') / 'ui_transition.so'
        self._copy_damage, native_rotate = _damage_functions(path)
        self._rotate_damage = native_rotate if rotate_xrgb180 else None
        if self._copy_damage is None and not _damage_fallback_logged:
            logging.getLogger(__name__).warning('Native KMS damage copy unavailable; using the Python fallback')
            _damage_fallback_logged = True
        # A truthy token remains stable for one contact so each drag gets its own grace period.
        self._touching = touching
        self._fb0 = self._pixels = None
        self._device = Display()
        self._pages = []
        self._snapshots = []
        self._front = self._pending = self._prepared = self._writable = None
        self._stale = {}
        self._damage = []
        self._transition = None
        self._painting_transition = False
        self._mirror_dirty = False
        self._mirror_since = None
        self._mirror_touch = self._mirror_touch_at = None
        self._shadow_page = None
        self._mirror_at = None
        self._mirror_damage = [FULL_FRAME]
        self._trace_scheduler = None
        try:
            self._fb0 = ffi.from_buffer('uint8_t[]', framebuffer)
            shadow = pixel_buffer(len(framebuffer))
            shadow[:] = memoryview(framebuffer)
            self._pixels = ffi.from_buffer('uint8_t[]', shadow)
            # Keep at least 4 MiB of reported released CMA after the three pages.
            count = 3 if cma_released_kib() >= 3 * SIZE // 1024 + 4096 else 2
            for index in range(count):
                try:
                    self._allocate_page()
                except OSError as error:
                    if index < 2 or error.errno not in (errno.ENOMEM, errno.ENOSPC):
                        raise
            if available_kib() <= MEMORY_FLOOR:
                raise RuntimeError('KMS allocation crossed the available-memory floor')
            self._device.remember_console()
            if TRACE_RAIL:
                self._trace_scheduler = SchedulerSample()
        except BaseException:
            self.close(restore=False)
            raise
        self.last_scanout_at = 0.0
        self.completed_flips = 0
        self.frame_observer = None

    def _allocate_page(self):
        fb_id, handle, pitch, mapping = self._device.create_buffer()
        if pitch != STRIDE:
            mapping.close()
            raise RuntimeError('Expected packed 800-pixel scanout rows')
        try:
            pixels = self._ffi.from_buffer('uint8_t[]', mapping)
        except BaseException:
            mapping.close()
            raise
        page = Page(fb_id, handle, pitch, pixels)
        self._pages.append((page, mapping))
        self._stale[page] = [FULL_FRAME]

    @property
    def drm_fd(self):
        return self._device.fd

    def shadow_ptr(self):
        """Borrow the cached, rotated 800x480 XRGB8888 frame."""
        return self._pixels

    def shadow_is_current(self, page):
        return self._front is self._shadow_page is page and not self._damage

    @property
    def busy(self):
        return self._pending is not None or self._transition is not None

    @property
    def submitted_flips(self):
        """Completion ordinal of the newest normal frame offered to KMS."""
        return self.completed_flips + (self._pending is not None) + (self._prepared is not None)

    def allocate_snapshot(self):
        """Allocate one cacheable, directly scannable XRGB8888 snapshot."""
        memory = memory_fields()
        cma_free = memory.get('CmaReleased', memory.get('CmaFree'))
        if (len(self._snapshots) >= SNAPSHOT_LIMIT or memory.get('MemAvailable', 0) < self.snapshot_min_kib or
                (cma_free is not None and cma_free < MIN_CMA_FREE_KIB + SIZE // 1024)):
            raise OSError('CMA or available-memory reserve prevents snapshot allocation')
        heap = os.open('/dev/rk_dma_heap/rk-dma-heap-cma', os.O_RDONLY | os.O_CLOEXEC)
        try:
            request = bytearray(struct.pack('=QIIQ', SIZE, 0, os.O_RDWR | os.O_CLOEXEC, 0))
            fcntl.ioctl(heap, 0xc0185200, request)
            _, fd, _, _ = struct.unpack('=QIIQ', request)
        finally:
            os.close(heap)
        mapping = pointer = None
        try:
            mapping = mmap.mmap(fd, SIZE)
            pointer = self._ffi.from_buffer('uint8_t[]', mapping)
            fb_id, handle = self._device.import_snapshot(fd)
        except BaseException:
            if pointer is not None:
                self._ffi.release(pointer)
            if mapping is not None:
                mapping.close()
            os.close(fd)
            raise
        snapshot = Snapshot(Page(fb_id, handle, STRIDE, pointer), fd, mapping)
        self._snapshots.append(snapshot)
        return snapshot

    def snapshot_writable(self, snapshot):
        return (snapshot in self._snapshots and snapshot.page is not self._front and
                snapshot.page is not self._pending)

    def release_snapshot(self, snapshot):
        """Release a cache entry only when scanout and composition have no borrowers."""
        if (self.busy or self._writable is not None or self._prepared is not None or
                not self.snapshot_writable(snapshot)):
            return False
        device = self._device
        if device.library.drmModeRmFB(device.fd, snapshot.page.fb_id):
            raise OSError(ct.get_errno(), 'Cannot release CMA snapshot framebuffer')
        self._snapshots.remove(snapshot)
        try:
            self._unmap_snapshot(device, snapshot)
        except OSError as error:
            # The framebuffer has already been removed. A GEM-close error is
            # reclaimed with the DRM device and must not leave a usable entry.
            logging.getLogger('ui').warning('Cannot finish releasing CMA snapshot: %s', error)
        return True

    def _unmap_snapshot(self, device, snapshot):
        try:
            self._ffi.release(snapshot.pixels)
            snapshot.mapping.close()
        finally:
            try:
                device.close_handle(snapshot.page.handle)
            finally:
                os.close(snapshot.fd)

    def present_snapshot(self, snapshot):
        """Queue a cached cut and bring the shared shadow to its destination."""
        if self.busy or self._writable is not None or snapshot not in self._snapshots:
            return False
        page = snapshot.page
        if page is not self._front:
            self._queue(page)
        self._ffi.memmove(self._pixels, page.pixels, SIZE)
        self._record_damage(page, [FULL_FRAME])
        return True

    def try_begin_frame(self):
        """Reserve a normal page only when the serial caller can submit it now."""
        if not self.busy and self._writable is None:
            return self.begin_frame()
        return None

    def begin_frame(self):
        """Reserve a writable page, waiting only when all pages are occupied."""
        if self._writable is None:
            while True:
                for page, _ in self._pages:
                    if page is not self._front and page is not self._pending and page is not self._prepared:
                        self._writable = page
                        return page
                self._complete(self._device.wait())
        return self._writable

    def export_dmabuf(self, page):
        """Export a KMS page for RGA. The caller owns the returned fd."""
        if not any(page is own_page for own_page, _ in self._pages):
            raise ValueError('Page does not belong to this scanout')
        fd = ct.c_int()
        if self._device.library.drmPrimeHandleToFD(self.drm_fd, page.handle, os.O_CLOEXEC | os.O_RDWR, ct.byref(fd)):
            raise OSError(ct.get_errno(), 'Cannot export scanout page')
        return fd.value

    def submit(self, page, *, wait=True, shadow_current=False):
        """Submit a reserved page after all CPU or RGA writes have completed."""
        if self._damage:
            raise RuntimeError('Cannot submit an external frame during LVGL flush')
        if page is None or page is not self._writable:
            raise ValueError('Only the reserved writable page may be submitted')
        # External composition changes a whole page. Only an explicitly updated
        # shadow can be used to mirror the external frame or catch up other pages.
        self._record_damage(page, [FULL_FRAME], shadow_current)
        self._submit(page)
        return self.wait_idle() if wait else None

    def wait_idle(self):
        timestamp = None
        while self._pending is not None:
            timestamp = self._wait_next()
        return timestamp

    def start_transition(self, producer, on_finished, *, prime=False):
        """Accept an exclusive producer with LVGL paused.

        The producer returns a reserved, fully painted page for each nominal
        slot, from 1 / slots through 1.0. All writes must finish before return.
        Run service() and drain_events() on the ordinary display event loop.
        A caller on that loop may request one immediate, non-waiting fill.
        By default the final offer has staged the shadow. A producer using
        stage_shadow_on_offer=False publishes it in its completion callback.
        """
        if self._device is None or self._transition is not None or self._writable is not None:
            return False
        if self._pending is not None:
            return False
        if not isinstance(producer.slots, int) or producer.slots < 1:
            raise ValueError('A transition needs at least one frame slot')
        effect = getattr(producer, 'effect', None)
        trace = (TransitionTrace(getattr(self, '_trace_scheduler', None), effect)
                 if TRACE_RAIL and effect in ('slide', 'fade') else None)
        timeout = getattr(producer, 'first_submit_timeout', None)
        deadline = None if timeout is None else time.monotonic() + timeout
        self._transition = Transition(producer, on_finished, producer.slots, first_deadline=deadline, trace=trace)
        for page in self._stale:
            self._stale[page] = [FULL_FRAME]
        self._mirror_at = None
        if prime and self._front is not None and self._prepared is None and not self._native_rail(producer):
            self._fill_transition(retry_busy=True)
        return True

    def finish_transition(self):
        """Discard any unqueued intermediate frame and request the final one."""
        transition = self._transition
        if transition is not None and transition.final_page is None:
            self._prepared = None
            transition.prepared_slot = None
            transition.next_slot = transition.slots

    def _next_presentable_slot(self, transition):
        if transition.first_frame_ns is None or not getattr(transition.producer, 'pace_late_slots', False):
            return 1
        elapsed = max(0, time.monotonic_ns() - transition.first_frame_ns)
        slot = 2 + elapsed // transition.producer.period_ns + (self._pending is not None)
        return min(transition.slots, slot)

    def _first_submission_expired(self, transition):
        return transition.first_deadline is not None and time.monotonic() >= transition.first_deadline

    def _paint_transition(self, transition, slot):
        trace = transition.trace
        if trace is not None:
            begin, cpu = time.monotonic_ns(), time.thread_time_ns()
        page = transition.producer.next_frame(slot / transition.slots)
        if trace is not None:
            trace.paints.append(dict(slot=slot, begin_ns=begin, end_ns=time.monotonic_ns(),
                                     cpu_ns=time.thread_time_ns() - cpu, owner='python'))
        if page is None or page is not self._writable:
            raise ValueError('Transition producer did not return the reserved page')
        return page

    def _fill_transition(self, *, retry_busy=False):
        transition = self._transition
        if self._painting_transition or transition.final_page is not None or self._prepared is not None:
            return
        if len(self._pages) == 2 and self._front is not None and self._pending is not None:
            return
        if self._first_submission_expired(transition):
            self._cut_unpresented_transition(transition)
        slot = max(transition.next_slot, self._next_presentable_slot(transition))
        self._painting_transition = True
        try:
            try:
                page = self._paint_transition(transition, slot)
                if slot != transition.slots and self._first_submission_expired(transition):
                    # Reuse the still-private page for the destination.
                    self._cut_unpresented_transition(transition)
                    slot = transition.slots
                    page = self._paint_transition(transition, slot)
            except Exception as error:
                self._writable = None
                self._end_transition(False)
                raise TransitionRenderError(f'Cannot render transition frame: {error}') from error
            final = slot == transition.slots
            shadow_current = final and getattr(transition.producer, 'stage_shadow_on_offer', True)
            self.submit(page, wait=False, shadow_current=shadow_current)
            # A successfully submitted page can still reach the CRTC even if
            # the event is late. Once display of frame one is possible, finish
            # the animation on its normal timeline.
            transition.first_deadline = None
        except DRM_ERRORS as error:
            self._writable = None
            if retry_busy and isinstance(error, OSError) and error.errno == errno.EBUSY:
                # The driver accepted no page. Normal loop service may retry the
                # same slot, without spinning or holding the writable page.
                return
            self._end_transition(False)
            raise
        finally:
            self._painting_transition = False
        if page is self._prepared:
            transition.prepared_slot = slot
        else:
            transition.pending_slot = slot
        if final:
            transition.final_page = page
        else:
            transition.next_slot = slot + 1

    def _end_transition(self, presented):
        transition, self._transition = self._transition, None
        if transition is not None:
            try:
                if transition.commit_batch is not None:
                    state, endpoint = transition.commit_batch
                    self._report_native_rail_frames(transition, state.frames, state.count, endpoint)
            finally:
                try:
                    transition.on_finished(presented)
                finally:
                    if transition.trace is not None:
                        transition.trace.finish(presented)

    def mark_shadow_current(self, page):
        """Mark a completed front page after copying its complete pixels to shadow."""
        if page is None or page is not self._front:
            raise TransitionRenderError('Cannot publish shadow for a page that is not the confirmed front')
        self._shadow_page = page
        if page in self._stale:
            self._stale[page] = []

    def _cut_unpresented_transition(self, transition):
        transition.first_deadline = None
        transition.first_timed_out = True
        self.finish_transition()

    def _wait_next(self):
        try:
            timestamp = self._device.wait()
            self._complete(timestamp)
        except DRM_ERRORS:
            self._end_transition(False)
            raise
        return timestamp

    def drain_events(self):
        """Service one readable DRM event and immediately queue a prepared frame."""
        if self._pending is not None:
            try:
                timestamp = self._device.drain_events()
                if timestamp is not None:
                    self._complete(timestamp)
                    return timestamp
            except DRM_ERRORS:
                self._end_transition(False)
                raise
        return None

    def collect_flip(self, *, ready=False):
        """Consume one completion and promote any prepared frame."""
        if ready:
            return self.drain_events()
        if self._pending is not None:
            return self._wait_next()
        return None

    @property
    def flip_deadline(self):
        """Absolute monotonic timeout for the outstanding flip, or None."""
        return self._device.flip_deadline if self._pending is not None else None

    @property
    def service_deadline(self):
        normal = self.flip_deadline if self._pending is not None else self._mirror_deadline
        watchdog = self._transition.first_deadline if self._transition is not None else None
        if watchdog is None:
            return normal
        return watchdog if normal is None else min(watchdog, normal)

    def service(self):
        if self._painting_transition:
            return
        now = time.monotonic()
        mirror = self._mirror_deadline
        if mirror is not None and now >= mirror:
            if self._pending is not None:
                # At the touch cap, let the queued shadow reach confirmed scanout.
                self.wait_idle()
            self._mirror_front()
        elif (deadline := self.flip_deadline) is not None and now >= deadline:
            self.wait_idle()
        if self._transition is not None:
            if self.native_transition:
                return  # Native presentation prepares and submits its own pages.
            self._fill_transition()
            if self._pending is not None:
                self._fill_transition()

    def _native_rail(self, producer):
        return (NATIVE_RAIL and len(self._pages) == 3 and getattr(self._device, 'native_rail', False)
                and getattr(producer, 'effect', None) in ('slide', 'fade') and 1 <= producer.slots <= RAIL_MAX_SLOTS
                and getattr(getattr(producer, 'engine', None), 'transition', None) is not None)

    @property
    def native_transition(self):
        return self._transition is not None and self._native_rail(self._transition.producer)

    def service_rail_transition(self, input_fd, wake_fd, *, during_commit=False):
        """Borrow the scanout state for one GIL-free batch on the same UI thread."""
        transition = self._transition
        if transition is None or not self._native_rail(transition.producer) or self._writable is not None:
            return
        if transition.commit_batch is not None:
            state, endpoint = transition.commit_batch
            transition.commit_batch = None
            self._report_native_rail_frames(transition, state.frames, state.count, endpoint)
            if endpoint is not None:
                self._end_transition(True)
                return
        device, producer = self._device, transition.producer
        ffi = producer.engine.ffi
        pages = [page for page, _ in self._pages]
        state = ffi.new('struct fx_transition_state *')
        for i, page in enumerate(pages):
            state.pixels[i], state.fb[i] = page.pixels, page.fb_id
            if page.fb_id in producer.filled_pages:
                state.filled |= 1 << i
        endpoint = producer.endpoint
        if endpoint is not None:
            state.fb[len(pages)] = endpoint.fb_id
            pages.append(endpoint)
        indices = {page: i for i, page in enumerate(pages)}
        front = self._front
        starting = self._pending is None
        state.front, state.pending, state.prepared = (indices.get(page, -1)
                                                     for page in (front, self._pending, self._prepared))
        if not starting and state.pending < 0:
            return
        state.pending_slot = transition.pending_slot or 0
        state.prepared_slot = transition.prepared_slot or 0
        state.next_slot = transition.slots + 1 if transition.final_page is not None else transition.next_slot
        if starting:
            state.first_deadline_ns = round((transition.first_deadline or 0) * 1e9)
        else:
            state.queued_ns, state.returned_ns = device.queue_ns, device.queue_return_ns
            state.deadline_ns = round(device.flip_deadline * 1e9)
        trace = transition.trace
        state.schedstat_fd = trace.fd if trace is not None else -1
        state.trace_paint = trace is not None
        state.slots = producer.slots
        state.fade = producer.effect == 'fade'
        state.period_ns = producer.period_ns
        state.first_frame_ns = transition.first_frame_ns or 0
        if state.fade:
            state.dirty = producer.engine.dirty_buffer
            state.classified = producer.dirty != ffi.NULL
        if producer.native_progress is None:
            progress = producer.fade_alpha if state.fade else producer.slide_shift
            producer.native_progress = ffi.new('unsigned[]', [progress(slot) for slot in range(1, state.slots + 1)])
        status = producer.engine.transition(device.fd, device.original.crtc_id,
                                            -1 if input_fd is None else input_fd, wake_fd, state,
                                            producer.shadow, producer.incoming, producer.width, producer.reverse,
                                            producer.native_progress)
        if state.classified:
            producer.dirty = state.dirty
        if trace is not None:
            trace.paints.extend(dict(slot=paint.slot, begin_ns=paint.begin_ns, end_ns=paint.end_ns,
                                     cpu_ns=paint.cpu_ns or None, owner='native')
                                for paint in state.paints[0:state.paint_count])

        if starting and status == -errno.EBUSY and not state.queued_ns:
            if state.first_timed_out:
                self._cut_unpresented_transition(transition)
            return  # The kernel owns no page. Ordinary loop service can retry.
        self._front = pages[state.front] if state.front >= 0 else front
        self._pending = pages[state.pending] if state.pending >= 0 else None
        self._prepared = pages[state.prepared] if state.prepared >= 0 else None
        transition.next_slot = state.next_slot
        transition.pending_slot = state.pending_slot if self._pending is not None else None
        transition.prepared_slot = state.prepared_slot if self._prepared is not None else None
        producer.filled_pages.update(page.fb_id for i, page in enumerate(pages) if state.filled & (1 << i))
        if state.queued_ns:
            device.queue_ns, device.queue_return_ns = state.queued_ns, state.returned_ns
            device.flip_deadline = state.deadline_ns / 1e9
            if starting:
                self._record_damage(self._pending or self._front, [FULL_FRAME], shadow_current=False)
                transition.first_deadline = None
        transition.first_timed_out |= bool(state.first_timed_out)

        endpoint = None
        if transition.pending_slot == transition.slots:
            transition.final_page = producer.final_page = self._pending
        elif transition.prepared_slot == transition.slots:
            transition.final_page = producer.final_page = self._prepared
        if state.count:
            first, last = state.frames[0], state.frames[state.count - 1]
            if transition.first_frame_ns is None:
                transition.first_frame_ns = first.confirmed_ns
            self.last_scanout_at = last.seen_ns / 1e9
            self._schedule_mirror(idle=self._pending is None)
            if last.slot == transition.slots:
                endpoint = transition.final_page = producer.final_page = self._front
                if transition.trace is not None:
                    transition.trace.stop()
            # The app still owns the LVGL release callback. Publish audited
            # frames and resume LVGL only after the destination is activated.
            if during_commit and status >= 0:
                transition.commit_batch = state, endpoint
            else:
                self._report_native_rail_frames(transition, state.frames, state.count, endpoint)
        if status > 0 and transition.trace is not None:
            transition.trace.yields.append(dict(ns=time.monotonic_ns(), input=bool(status & 1),
                                                wake=bool(status & 2), signal=bool(status & 4)))
        if status < 0:
            self._prepared = None
            self._end_transition(False)
            raise OSError(-status, 'Native rail page flip failed')
        if endpoint is not None and not during_commit:
            self._end_transition(True)

    def _report_native_rail_frames(self, transition, frames, count, endpoint):
        if transition.trace is not None:
            transition.trace.frames.extend(dict(ns=frame.confirmed_ns, seen_ns=frame.seen_ns, fb=frame.fb,
                                                 queue_ns=frame.queued_ns, queue_return_ns=frame.returned_ns,
                                                 poll_begin_ns=frame.poll_begin_ns, poll_return_ns=frame.poll_return_ns,
                                                 ui_cpu_ns=frame.cpu_ns if frame.schedstat_ok else None,
                                                 ui_run_delay_ns=frame.run_delay_ns if frame.schedstat_ok else None,
                                                 sequence=frame.sequence, slot=frame.slot, owner='native')
                                           for frame in frames[0:count])

    def _complete(self, timestamp):
        self._front, self._pending = self._pending, None
        if self.frame_observer is not None:
            self.frame_observer(self._front, timestamp)
        transition = self._transition
        if transition is not None and transition.trace is not None:
            device = self._device
            transition.trace.frames.append(dict(ns=timestamp, seen_ns=time.monotonic_ns(), fb=self._front.fb_id,
                                                queue_ns=getattr(device, 'queue_ns', None),
                                                queue_return_ns=getattr(device, 'queue_return_ns', None),
                                                sequence=getattr(device, 'flip_sequence', None),
                                                slot=transition.pending_slot, owner='python'))
        if transition is not None and transition.first_frame_ns is None:
            transition.first_frame_ns = timestamp
        if transition is not None and transition.prepared_slot is not None:
            if transition.prepared_slot < self._next_presentable_slot(transition):
                self._prepared = None
            transition.pending_slot = transition.prepared_slot if self._prepared is not None else None
            transition.prepared_slot = None
        self._schedule_mirror(idle=self._prepared is None)
        if self._prepared is not None:
            self._queue(self._prepared)
            self._prepared = None
        if self._transition is not None and self._front is self._transition.final_page:
            if transition.trace is not None:
                transition.trace.stop()
            self._end_transition(True)
        self.last_scanout_at = time.monotonic()  # A real DRM completion was consumed.
        self.completed_flips += 1

    def _queue(self, page):
        self._device.queue(page.fb_id)
        self._pending = page
        self._mirror_at = None

    def _submit(self, page):
        if self._pending is None:
            self._queue(page)
        else:
            self._prepared = page
        self._writable = None

    def _record_damage(self, page, damage, shadow_current=True):
        self._shadow_page = page if shadow_current else None
        self._accumulate_damage(self._mirror_damage, damage)
        for other, stale in self._stale.items():
            if other is page:
                self._stale[other] = [] if shadow_current else [FULL_FRAME]
            else:
                self._accumulate_damage(stale, damage)

    @staticmethod
    def _accumulate_damage(stale, damage):
        if stale == [FULL_FRAME]:
            return
        for rectangle in damage:
            if rectangle == FULL_FRAME or len(stale) >= MAX_STALE_RECTS:
                stale[:] = [FULL_FRAME]
                return
            if rectangle not in stale:
                stale.append(rectangle)

    def _schedule_mirror(self, *, idle):
        now = time.monotonic()
        if not self._mirror_dirty:
            self._mirror_dirty = True
            self._mirror_since = now
        if idle:
            self._mirror_at = min(now + MIRROR_IDLE, self._mirror_since + MIRROR_MAX_AGE)

    @property
    def _mirror_deadline(self):
        if not self._mirror_dirty:
            return None
        contact = self._touching() if self._touching is not None else None
        if not contact:
            self._mirror_touch = None
            return self._mirror_at
        if contact is not self._mirror_touch:
            self._mirror_touch = contact
            self._mirror_touch_at = time.monotonic() + MIRROR_TOUCH_MAX_AGE
        # Only arm the cap when the latest frame has cached pixels. This keeps
        # an overdue mirror from spinning on native transitions or external pages.
        latest = self._prepared or self._pending or self._front
        if self._transition is None and not self._damage and latest is not None and latest is self._shadow_page:
            return self._mirror_touch_at
        return None

    def _mirror_front(self, *, shutdown=False):
        self._mirror_at = None
        if not self._mirror_dirty:
            return
        shadow_current = self.shadow_is_current(self._front)
        # The live loop mirrors only confirmed shadow damage. Uncached
        # scanout reads can block it, so reserve readback for shutdown.
        if not shutdown and (self._transition is not None or not shadow_current):
            return
        if shadow_current:
            for rectangle in self._mirror_damage:
                self._copy(self._fb0, *rectangle)
        else:
            self._ffi.memmove(self._fb0, self._front.pixels, SIZE)
        self._mirror_damage.clear()
        self._mirror_dirty = False
        self._mirror_since = None
        self._mirror_touch = None

    def _copy(self, page, offset, width, height):
        if self._copy_damage is not None:
            address = self._ffi.cast
            self._copy_damage(int(address('uintptr_t', page + offset)),
                              int(address('uintptr_t', self._pixels + offset)), width, height)
        elif width == 800:
            self._ffi.memmove(page + offset, self._pixels + offset, STRIDE * height)
        else:
            for row in range(offset, offset + height * STRIDE, STRIDE):
                self._ffi.memmove(page + row, self._pixels + row, width * 4)

    def write(self, rotate, pixels, offset, width, height, source_stride, last):
        if self._transition is not None:
            raise RuntimeError('LVGL flush during a transition')
        current = (offset, width, height)
        page = self.begin_frame()
        if not self._damage:
            if current != FULL_FRAME:
                for rectangle in self._stale[page]:
                    if rectangle != current:
                        self._copy(page.pixels, *rectangle)
        if self._rotate_damage is None:
            rotate(pixels, self._pixels + offset, width, height, source_stride, STRIDE)
            self._copy(page.pixels, *current)
        else:
            address = self._ffi.cast
            self._rotate_damage(int(address('uintptr_t', page.pixels + offset)),
                                int(address('uintptr_t', self._pixels + offset)),
                                int(address('uintptr_t', pixels)), width, height, source_stride)
        self._damage.append(current)
        if last:
            self._record_damage(page, self._damage)
            self._submit(page)
            self._damage = []

    def close(self, *, restore=True):
        if self._device is None:
            return
        device = self._device
        try:
            self._end_transition(False)
            if restore:
                try:
                    # Finish only the flip the kernel already owns.
                    self._prepared = None
                    if self._pending is not None:
                        self._complete(device.wait())
                except DRM_ERRORS:
                    pass  # A timed-out flip still needs a modeset back to fb0.
                self._mirror_front(shutdown=True)
                device.restore()
        finally:
            self._device = None
            if getattr(self, '_trace_scheduler', None) is not None:
                self._trace_scheduler.close()
            try:
                for snapshot in self._snapshots:
                    device.library.drmModeRmFB(device.fd, snapshot.page.fb_id)
                    self._unmap_snapshot(device, snapshot)
                self._snapshots.clear()
                for page, mapping in self._pages:
                    self._ffi.release(page.pixels)
                    mapping.close()
                    device.library.drmModeRmFB(device.fd, page.fb_id)
                self._pages.clear()
                for pointer in (self._pixels, self._fb0):
                    if pointer is not None:
                        self._ffi.release(pointer)
            finally:
                os.close(device.fd)


