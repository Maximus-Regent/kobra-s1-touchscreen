"""Two rotated snapshots and native DRM page flips for opt-in rail transitions."""
import atexit
import json
import logging
import os
from pathlib import Path
from threading import Thread
from time import monotonic_ns, process_time_ns

from cffi import FFI

log = logging.getLogger('ui')
WIDTH, HEIGHT, STRIDE = 800, 480, 3200
SIZE = STRIDE * HEIGHT
FX_FFI = FFI()
FX_FFI.cdef("""
    typedef struct fx60 fx60;
    typedef struct {
        uint64_t due, wake, vblank, start, end, cpu;
        uint32_t slot, target_sequence, sequence, value, flags, fb_id;
    } fx_frame;
    typedef struct {
        uint64_t start, end, cpu;
        uint32_t count, slots, front, error, origin_sequence, dirty_rows;
        fx_frame frame[32];
    } fx_trace;
    typedef struct {
        const uint8_t *old, *next;
        uint8_t *page[2];
        uint32_t id[2], crtc, back, period_ns, dirty_only;
        int fd;
    } fx_scanout;
    fx60 *fx_create(void);
    void fx_close(fx60 *fx);
    void fx_reset(fx60 *fx);
    void fx_cancel(fx60 *fx);
    void fx_run(fx60 *fx, const fx_scanout *display, unsigned effect, unsigned content, unsigned reverse,
                unsigned bursts, fx_trace *trace);
    void fx_bandwidth(uint8_t *dst, const uint8_t *src, unsigned bursts, unsigned repeats,
                      uint64_t *wall, uint64_t *cpu);
    void fx_slide_row(uint8_t *out, const uint8_t *a, const uint8_t *b,
                      unsigned width, unsigned shift, unsigned reverse, unsigned bursts);
    void fx_fade_row(uint8_t *out, const uint8_t *a, const uint8_t *b, unsigned bytes, unsigned alpha);
""")

EFFECTS = {'slide': 0, 'fade': 1}


def emit(kind, **data):
    print(json.dumps(dict(kind=kind, **data), separators=(',', ':')), flush=True)


def emit_trace(trace, **data):
    fields = ('due', 'wake', 'vblank', 'start', 'end', 'cpu', 'slot', 'target_sequence',
              'sequence', 'value', 'flags', 'fb_id')
    frames = [{key: getattr(f, key) for key in fields} for f in list(trace.frame)[:trace.count]]
    emit('transition', frames=frames, start=trace.start, end=trace.end, cpu=trace.cpu,
         slots=trace.slots, error=trace.error,
         origin_sequence=trace.origin_sequence, dirty_rows=trace.dirty_rows, **data)


class Compositor:
    def __init__(self, library=None):
        self.lib = FX_FFI.dlopen(str(library or Path(__file__).with_name('libfx60.so')))
        handle = self.lib.fx_create()
        if handle == FX_FFI.NULL:
            error = FX_FFI.errno
            raise OSError(error, os.strerror(error))
        self.handle = FX_FFI.gc(handle, self.lib.fx_close)
        self.trace = FX_FFI.new('fx_trace *')
        self.thread = None

    def surface(self, scanout, incoming, *, dirty_only=True):
        def pointer(pixels):
            return FX_FFI.cast('uint8_t *', int(scanout.ffi.cast('uintptr_t', pixels)))

        device = scanout.device
        mode = device.original.mode
        if not (mode.clock and mode.htotal and mode.vtotal):
            raise ValueError('KMS mode has no valid vblank period')
        return FX_FFI.new('fx_scanout *', dict(
            old=pointer(scanout.pixels), next=pointer(incoming), id=[p[0] for p in scanout.pages],
            page=[pointer(p[2]) for p in scanout.pages], back=scanout.back,
            crtc=device.original.crtc_id, fd=device.fd,
            period_ns=1_000_000 * mode.htotal * mode.vtotal // mode.clock,
            dirty_only=dirty_only,
        ))

    def run(self, surface, effect, content, reverse, bursts, done=None):
        try:
            self.lib.fx_run(self.handle, surface, EFFECTS[effect], content, reverse, bursts, self.trace)
        finally:
            if done is not None:
                os.write(done, b'x')

    def start(self, surface, effect, reverse, done):
        self.lib.fx_reset(self.handle)
        thread = Thread(target=self.run, args=(surface, effect, True, reverse, True, done), daemon=True)
        thread.start()
        self.thread = thread

    def finish(self, cancel):
        if self.thread is None:
            return False
        if cancel:
            self.lib.fx_cancel(self.handle)
        self.thread.join()
        self.thread = None
        return True


class RailTransitions:
    def __init__(self, lv, display, effect, *, pipeline=None):
        from fbdev_180 import DisplayPipeline

        self.compositor = Compositor()
        self.pipeline = DisplayPipeline(lv, display, WIDTH, HEIGHT) if pipeline is None else pipeline
        if self.pipeline.scanout is None:
            raise RuntimeError('FX60 requires atomic KMS scanout')
        self.lv = lv
        self.display = display
        self.timer = display.get_refr_timer()
        self.effect = effect
        self.trace_enabled = os.environ.get('KOBRA_FX60_TRACE') == '1'
        self.dirty_only = os.environ.get('KOBRA_FX60_DIRTY_ROWS') != '0'
        self.capture = False
        self.captured_pixels = 0
        self.refresh_again = False
        self.metadata = {}
        self.incoming = bytearray(SIZE)
        self.incoming_pixels = lv.ffi.from_buffer('uint8_t[]', self.incoming)

        def defer_refresh(_event):
            # The display's built-in REFR_REQUEST handler resumes its timer.
            # This listener runs after it and preserves queued damage.
            if self.active:
                self.timer.pause()

        self.defer_refresh = defer_refresh
        display.add_event_cb(self.defer_refresh, lv.EVENT_CODE.REFR_REQUEST, None)
        self.pipeline.transition = self
        self.ready_fd, self.done_fd = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
        atexit.register(self.close)

    @property
    def active(self):
        return self.compositor.thread is not None

    def poll(self):
        if self.active and not self.compositor.thread.is_alive():
            self.finish()
            return True
        return False

    def request_finish(self):
        if self.active:
            self.compositor.lib.fx_cancel(self.compositor.handle)

    def finish(self, cancel=False):
        if self.compositor.finish(cancel):
            os.read(self.ready_fd, 4096)
            scanout = self.pipeline.scanout
            trace = self.compositor.trace[0]
            if trace.error:
                log.error('FX60 KMS failed: %s', os.strerror(trace.error))
                self.pipeline.close()
                self.display.get_screen_active().invalidate()
            else:
                self.incoming, self.incoming_pixels = scanout.adopt(trace.front, self.incoming, self.incoming_pixels)
            if self.refresh_again:
                self.refresh_again = False
                self.display.get_screen_active().invalidate()
            self.timer.resume()
            if self.trace_enabled:
                active_fb = (scanout.device.read_crtc(scanout.device.original.crtc_id).buffer_id
                             if not trace.error else None)
                emit_trace(trace, effect=self.effect, active_fb=active_fb,
                           dirty_only=self.dirty_only, **self.metadata)

    def close(self):
        if self.ready_fd is None:
            return
        self.finish(cancel=True)
        self.pipeline.close()
        os.close(self.ready_fd)
        os.close(self.done_fd)
        self.ready_fd = None

    def animate(self, screen, reverse, old_tab, tab, requested_ns):
        scanout = self.pipeline.scanout
        if scanout is None or scanout.damage:
            return
        before_settle = monotonic_ns()
        scanout.settle()
        if scanout.front is None:
            return
        before_render = monotonic_ns()
        before_cpu = process_time_ns()
        self.capture = True
        self.captured_pixels = 0
        try:
            screen.invalidate()
            self.lv.refr_now(self.display)
        finally:
            self.capture = False
        render_end = monotonic_ns()
        if self.captured_pixels != WIDTH * HEIGHT:
            raise RuntimeError(f'incomplete incoming snapshot, {self.captured_pixels} pixels')
        self.metadata = dict(old_tab=old_tab, tab=tab, requested_ns=requested_ns,
                             build_ns=before_settle - requested_ns,
                             snapshot_ns=before_render - before_settle,
                             render_ns=render_end - before_render,
                             render_cpu_ns=process_time_ns() - before_cpu)
        self.timer.pause()
        surface = self.compositor.surface(scanout, self.incoming_pixels, dirty_only=self.dirty_only)
        self.compositor.start(surface, self.effect, reverse, self.done_fd)
        if self.trace_enabled:
            emit('transition_started', tab=tab, at=monotonic_ns())
