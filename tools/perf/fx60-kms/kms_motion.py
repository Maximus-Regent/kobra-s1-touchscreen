"""Vblank-paced snapshots for the 800x480, upside-down Kobra display."""
import ctypes as ct
import json
from pathlib import Path
import select
import time

from kms_display import HEIGHT, WIDTH

FRAME_BYTES = WIDTH * HEIGHT * 4
SLIDE_VBLANKS = 22  # Motion's 280 ms flick, rounded to a whole panel refresh.
FADE_VBLANKS = 17   # Motion's 220 ms surface entry, rounded likewise.
EVENT_TIMEOUT_NS = 250_000_000


def eased(t):
    return 1 - (1 - min(1, max(0, t))) ** 3


def pixels(buffer, offset=0):
    return ct.addressof(ct.c_char.from_buffer(buffer, offset))


def read_fb():
    target = bytearray(FRAME_BYTES)
    with open('/dev/fb0', 'rb', buffering=0) as source:
        if source.readinto(target) != FRAME_BYTES:
            raise RuntimeError('Expected one packed XRGB8888 fbdev page')
    return target


def memory_kib():
    with open('/proc/meminfo') as info:
        return next(int(line.split()[1]) for line in info if line.startswith('MemAvailable:'))


class Pixels:
    def __init__(self, filename=None):
        filename = filename or Path(__file__).with_name('kms_pixels.so')
        lib = ct.CDLL(str(filename))
        self.flush_stores = lib.kms_flush_stores
        self.flush_stores.argtypes, self.flush_stores.restype = [], None
        for name, args in (
            ('copy', [ct.c_void_p, ct.c_uint, ct.c_void_p]),
            ('slide', [ct.c_void_p, ct.c_uint, ct.c_void_p, ct.c_void_p, ct.c_uint]),
            ('fade', [ct.c_void_p, ct.c_uint, ct.c_void_p, ct.c_void_p, ct.c_uint]),
        ):
            fn = getattr(lib, 'kms_' + name)
            fn.argtypes, fn.restype = args, None
            setattr(self, name, fn)

    def into(self, page, source, x=0):
        self.copy(pixels(page.pixels, x * 4), page.pitch // 4, pixels(source))
        self.flush_stores()


def create_wide_page(display):
    page = display.create_page(WIDTH * 2)
    try:
        for x in (0, 1, 2, 3, 4, WIDTH // 2, WIDTH):
            display.pan(page, x, test=True)
    except BaseException:
        display.release_page(page)
        raise
    return page


class Transition:
    """One event in flight. Only the retired software page may be written."""

    def __init__(self, display, renderer, mode, push, *, pages=None, front=0, wide=None):
        self.display, self.renderer = display, renderer
        if not display.caps['monotonic']:
            raise RuntimeError('Transition timing requires monotonic KMS events')
        self.mode, self.push = mode, push
        self.vblanks = FADE_VBLANKS if mode == 'fade' else SLIDE_VBLANKS
        self.extent = 256 if mode == 'fade' else WIDTH
        drm_mode = display.original.mode
        self.period = round(drm_mode.htotal * drm_mode.vtotal * 1_000_000 / drm_mode.clock)
        self.duration = self.vblanks * self.period
        self.page_index, self.progress = front, 0
        self.rows = []
        self.inflight = None
        self.complete = False
        self.interrupted = False
        self.last_seq = None
        self.start_seq = self.start_ns = None
        self.anchor_observed_ns = None
        if mode == 'pan':
            self.wide = wide if wide is not None else create_wide_page(display)
        else:
            self.pages = pages if pages is not None else [display.create_page(), display.create_page()]
        self.from_x = WIDTH if push else 0
        self.to_x = WIDTH - self.from_x
        self.old = self.new = None

    def hold(self, outgoing):
        self.outgoing(outgoing)
        if self.mode == 'pan':
            self.display.pan(self.wide, self.from_x)
        else:
            self.renderer.into(self.pages[0], outgoing)
            self.display.legacy_flip(self.pages[0])
        return self.display.wait_event()

    def outgoing(self, snapshot):
        if self.mode == 'pan':
            self.renderer.into(self.wide, snapshot, self.from_x)
        else:
            self.old = snapshot

    def incoming(self, snapshot):
        if self.mode == 'pan':
            # The aperture still scans the disjoint outgoing half.
            self.renderer.into(self.wide, snapshot, self.to_x)
        else:
            self.new = snapshot
        self.start_seq, self.start_ns = self.display.sequence()
        self.anchor_observed_ns = time.monotonic_ns()
        self.last_seq = self.start_seq

    def receive(self, wait):
        if self.inflight is None:
            return True
        event = self.display.event(wait)
        progress, submitted, cpu, compose_cpu = self.inflight
        observed = time.monotonic_ns()
        if not event:
            if observed - submitted > EVENT_TIMEOUT_NS:
                raise RuntimeError('Timed out waiting for vblank completion')
            return False
        seq, present = event
        self.rows.append(dict(seq=seq, present_ns=present, submitted_ns=submitted,
                              observed_ns=observed, cpu_ns=cpu, compose_cpu_ns=compose_cpu,
                              progress=progress))
        self.last_seq = seq
        self.inflight = None
        self.complete = progress == self.extent
        return True

    def step(self, *, wait=0):
        if not self.receive(wait):
            return False
        if self.complete:
            return True

        now = time.monotonic_ns()
        elapsed = max((self.last_seq - self.start_seq) & 0xffffffff, (now - self.start_ns) // self.period)
        phase = min(self.vblanks, elapsed + 1)
        step = round(self.extent * eased(phase / self.vblanks))
        if phase < self.vblanks:
            # Reserve one integer step per remaining vblank, including the endpoint.
            remaining = self.vblanks - phase
            step = min(self.extent - remaining, max(self.progress + 1, step))
        if step == self.progress:
            return False

        start_cpu = time.process_time_ns()
        if self.mode == 'pan':
            x = self.from_x - step if self.push else step
            compose_cpu = 0
            self.display.pan(self.wide, x)
        else:
            self.page_index = 1 - self.page_index
            page = self.pages[self.page_index]
            if self.mode == 'fade':
                self.renderer.fade(pixels(page.pixels), page.pitch // 4, pixels(self.old), pixels(self.new), step)
            else:
                left, right = (self.new, self.old) if self.push else (self.old, self.new)
                x = self.from_x - step if self.push else step
                self.renderer.slide(pixels(page.pixels), page.pitch // 4, pixels(left), pixels(right), x)
            self.renderer.flush_stores()
            compose_cpu = time.process_time_ns() - start_cpu
            self.display.legacy_flip(page)
        submitted = time.monotonic_ns()
        self.inflight = (step, submitted, time.process_time_ns() - start_cpu, compose_cpu)
        self.progress = step
        return False

    def evidence(self, **fields):
        print(json.dumps(dict(collect='transition', mode=self.mode, push=self.push,
                              start_seq=self.start_seq, start_ns=self.start_ns,
                              anchor_observed_ns=self.anchor_observed_ns, target_ns=self.duration,
                              period_ns=self.period, interrupted=self.interrupted,
                              frames=self.rows, **fields)), flush=True)


class AppMotion:
    """Suspend the pipeline's normal flips while its rotated shadow is rendered."""

    def __init__(self, mode, pipeline, refresh_timer):
        if mode not in ('pan', 'slide', 'fade'):
            raise ValueError('KOBRA_KMS_MOTION must be pan, slide or fade')
        self.mode = mode
        self.renderer = Pixels()
        self.pipeline = pipeline
        self.refresh_timer = refresh_timer
        if memory_kib() < 67 * 1024:
            raise RuntimeError('Insufficient memory for KMS motion buffers at startup')
        self.wide = create_wide_page(pipeline.scanout.device) if mode == 'pan' else None
        self.spare_shadow = None if self.wide is not None else bytearray(FRAME_BYTES)
        self.transition = None
        self.finish = False
        self.ready = False

    def begin(self, push):
        if self.transition is not None:
            self.interrupt()
            return
        scanout = self.pipeline.scanout
        if scanout is None or scanout.front is None or memory_kib() < 60 * 1024:
            return
        begin, cpu = time.monotonic_ns(), time.process_time_ns()
        try:
            scanout.settle()
        except (OSError, RuntimeError):
            self.pipeline.close()
            raise
        self.transition = Transition(scanout.device, self.renderer, self.mode, push,
                                     pages=scanout.device.pages[:2], front=scanout.front, wide=self.wide)
        self.transition.outgoing(scanout.shadow)
        if self.wide is not None:
            # Build the normal return page during the incoming LVGL refresh.
            scanout.capture_page = scanout.pages[scanout.back][2]
        else:
            # Give LVGL a fresh shadow and retain its outgoing shadow as the
            # first source. Screen load always invalidates the full display.
            scanout.ffi.release(scanout.pixels)
            scanout.shadow, self.spare_shadow = self.spare_shadow, scanout.shadow
            scanout.pixels = scanout.ffi.from_buffer('uint8_t[]', scanout.shadow)
        self.hold_ns = time.monotonic_ns() - begin
        self.hold_cpu_ns = time.process_time_ns() - cpu
        self.prepare_ns, self.prepare_cpu = time.monotonic_ns(), time.process_time_ns()
        self.finish = False
        scanout.suspended = True

    def interrupt(self):
        if self.transition is not None:
            self.finish = True

    def update(self, refresh):
        transition = self.transition
        if transition is None:
            return
        scanout = self.pipeline.scanout
        if scanout is None:
            self.transition = None
            return
        if self.finish:
            if not transition.receive(0):
                return
            if not self.ready:
                refresh()
            self.resume(interrupted=True)
            return
        if not self.ready:
            refresh()
            self.refresh_timer.pause()
            render_ns = time.monotonic_ns() - self.prepare_ns
            render_cpu_ns = time.process_time_ns() - self.prepare_cpu
            start, cpu = time.monotonic_ns(), time.process_time_ns()
            transition.incoming(scanout.shadow)
            self.timings = dict(render_ns=render_ns, render_cpu_ns=render_cpu_ns,
                                snapshot_ns=time.monotonic_ns() - start,
                                snapshot_cpu_ns=time.process_time_ns() - cpu,
                                hold_ns=self.hold_ns, hold_cpu_ns=self.hold_cpu_ns)
            self.animation_cpu = time.process_time_ns()
            self.ready = True
        if transition.step():
            self.resume()

    def resume(self, *, interrupted=False):
        scanout, transition = self.pipeline.scanout, self.transition
        if self.mode == 'pan':
            # Rotation already prepared the normal-sized return page.
            target = scanout.device.pages[scanout.back]
            self.renderer.flush_stores()
            scanout.device.pan(target, 0)
            scanout.pending, scanout.back = scanout.back, 1 - scanout.back
        else:
            scanout.front, scanout.back = transition.page_index, 1 - transition.page_index
            if interrupted:
                target = scanout.device.pages[scanout.back]
                self.renderer.into(target, scanout.shadow)
                scanout.device.legacy_flip(target)
                scanout.pending, scanout.back = scanout.back, 1 - scanout.back
        scanout.previous = [(0, WIDTH, HEIGHT)]
        scanout.suspended = False
        scanout.capture_page = None
        completed_prep = self.ready
        self.ready = False
        self.refresh_timer.resume()
        self.refresh_timer.ready()
        if completed_prep:
            transition.interrupted = interrupted
            transition.evidence(process_cpu_ns=time.process_time_ns() - self.animation_cpu,
                                **self.timings)
        self.transition = None
        self.finish = False

    def sleep(self, seconds):
        transition = self.transition
        if transition is not None and transition.inflight:
            select.select([transition.display.fd], [], [], min(seconds, .004))
        else:
            time.sleep(seconds)
