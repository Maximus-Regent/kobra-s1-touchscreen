"""Pre-rendered rail destinations, with a vblank-driven KMS handoff."""
import ctypes as ct
from dataclasses import dataclass
import logging
import os
from pathlib import Path
import time

from kms_display import DRM_ERRORS, SIZE, STRIDE, TransitionRenderError
from ui_transition import FrameProducer, Neon, STEPS


WIDTH, HEIGHT, CONTENT = 800, 480, 696
TAP_PREPARE_BUDGET = .025
log = logging.getLogger('ui')


@dataclass
class Entry:
    page: object
    screen: object = None
    revision: int = -1
    stamp: object = None
    view_key: object = None
    dirty: bool = False
    retry_at: float = 0.0


class SnapshotRenderer:
    def __init__(self, lv, directory):
        self.ffi, self.native = lv.ffi, lv._lvgl
        self.color = lv.COLOR_FORMAT.XRGB8888.value
        self.rotation = lv.DISPLAY_ROTATION._180.value
        self.ok = lv.RESULT.OK.value
        library = ct.CDLL(str(Path(lv.__file__).with_name(lv._target_library)), mode=ct.RTLD_GLOBAL)
        try:
            self.take = library.lv_snapshot_take_to_draw_buf
        except AttributeError:
            self.take = ct.CDLL(str(directory / 'fx_snapshot.so')).lv_snapshot_take_to_draw_buf
        self.take.argtypes = (ct.c_void_p, ct.c_int, ct.c_void_p)
        self.take.restype = ct.c_int
        self.draw = self.ffi.new('lv_draw_buf_t *')

    def address(self, ptr):
        return int(self.ffi.cast('uintptr_t', ptr))

    def render(self, root, scratch, destination):
        if self.native.lv_draw_buf_init(self.draw, WIDTH, HEIGHT, self.color, STRIDE, scratch, SIZE) != self.ok:
            raise ValueError('Cannot initialize LVGL snapshot scratch')
        if self.take(self.address(root._pointer), self.color, self.address(self.draw)) != self.ok:
            raise ValueError('Cannot render retained screen')
        header = self.draw.header
        if (header.w, header.h, header.stride) != (WIDTH, HEIGHT, STRIDE):
            raise ValueError('Unexpected LVGL snapshot geometry')
        self.native.lv_draw_sw_rotate(scratch, destination, WIDTH, HEIGHT, STRIDE, STRIDE,
                                      self.rotation, self.color)


class Transition:
    def __init__(self, snapshot, effect, reverse):
        self.snapshot, self.effect, self.reverse = snapshot, effect, reverse
        self.step = 0
        self.frames = STEPS[effect]
        self.cancelled = False
        self.finishing = False


class RailSnapshots:
    def __init__(self, lv, display, pipeline, directory, keys, event, can_prime, *, animate=True):
        self.lv, self.display, self.pipeline = lv, display, pipeline
        self.keys = keys
        self.can_prime = can_prime
        self.allow_effect = lambda: True
        self.renderer = SnapshotRenderer(lv, directory)
        self.effect = os.environ.get('KOBRA_TRANSITION', os.environ.get('KOBRA_INSTANT_NAV_EFFECT', 'slide'))
        if not animate or (self.effect == 'fade' and os.environ.get('KOBRA_FADE') == 'cut'):
            self.effect = 'cut'
        self.neon = None
        if os.environ.get('KOBRA_TRANSITION_ENGINE') == 'rga':
            log.warning('Experimental RGA backend unavailable with this scanout; using NEON')
        if self.effect in STEPS:
            try:
                self.neon = Neon()
            except (ImportError, OSError) as error:
                log.warning('NEON transitions unavailable: %s', error)
        self.compose = None
        if self.neon is None and self.effect in STEPS and os.environ.get('KOBRA_INSTANT_NAV_EFFECT') in STEPS:
            try:
                self.compose = ct.CDLL(str(directory / 'libinstant_fx.so')).instant_fx_frame
                self.compose.argtypes = (ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_uint, ct.c_uint, ct.c_uint)
                self.compose.restype = None
            except OSError as error:
                log.warning('Instant rail transition uses a cut: %s', error)
        self.backend = None
        self.entries = {}
        self.active = None
        self.cursor = 0
        self.transition = None
        self.finished_press_us = None
        self.waiting = False
        self.retry_at = 0.0
        self.cpu_ns = self.captures = self.hits = 0
        self.slow_captures = []
        self.trace = os.environ.get('KOBRA_INSTANT_NAV_TRACE') == '1'
        event(display, self.invalidate, lv.EVENT_CODE.INVALIDATE_AREA)

    def note_input(self, now):
        captures, self.slow_captures = self.slow_captures, []
        for name, started, ended in captures:
            if now <= max(started + 1, ended + .05):
                log.warning('instant-nav slow capture=%s capture_ms=%.1f input_since_start_ms=%.1f',
                            name, (ended - started) * 1000, (now - started) * 1000)

    def invalidate(self, event):
        entry = self.entries.get(self.active.key) if self.active is not None else None
        if entry is not None and entry.screen is self.active:
            if self.effect == 'cut':
                native, ffi = self.lv._lvgl, self.lv.ffi
                ptr = native.lv_event_get_param(event._pointer)
                # Cut snapshots are captured with the rail at rest. Its only
                # live changes within this strip are press feedback.
                if ptr != ffi.NULL and ffi.cast('lv_area_t *', ptr)[0].x2 < WIDTH - CONTENT:
                    return
            entry.dirty = True

    def sync_backend(self):
        backend = self.pipeline.scanout
        if backend is not self.backend:
            self.backend = backend
            self.entries.clear()
            if self.transition is not None:
                self.finished_press_us = time.monotonic_ns() // 1000
            self.transition = None
            self.retry_at = 0.0
        return backend

    def shed_snapshots(self, limit=1):
        backend = self.sync_backend()
        if backend is None or len(self.entries) <= limit:
            return True
        if backend.busy or self.transition is not None:
            return False
        # Evict invalid entries before the oldest usable entry. The backend
        # keeps the active scanout intact.
        entries = sorted(self.entries, key=lambda key: self.entries[key].screen is not None and
                         not self.entries[key].dirty)
        for key in entries:
            if len(self.entries) <= limit:
                break
            try:
                released = backend.release_snapshot(self.entries[key].page)
            except OSError as error:
                log.warning('Cannot shed rail snapshot %s: %s', key[1], error)
                return False
            if released:
                del self.entries[key]
        return len(self.entries) <= limit

    def capture_one(self, screens, now, prepare, stamp, input_pending=None, admit=None, missing_only=False):
        backend = self.sync_backend()
        if backend is None or backend.busy or self.transition is not None:
            return
        for shift in range(len(self.keys)):
            index = (self.cursor + shift) % len(self.keys)
            key = self.keys[index]
            screen = screens.get(key)
            entry = self.entries.get(key)
            if (screen is None or (missing_only and entry is not None and entry.screen is not None)
                    or self.view_busy(screen) or
                    now < (entry.retry_at if entry is not None else self.retry_at)):
                continue
            current_stamp = stamp(screen)
            current_key = self.view_key(screen)
            if entry is not None:
                if self.matches(entry, screen, current_stamp, current_key):
                    continue
                if not backend.snapshot_writable(entry.page):
                    continue
            if admit is not None and not admit():
                return
            self.cursor = (index + 1) % len(self.keys)
            started, cpu_start = time.monotonic(), time.thread_time_ns()
            try:
                prepare(screen)
                if ((input_pending is not None and input_pending()) or self.view_busy(screen)
                        or self.view_key(screen) != current_key):
                    return True
                if entry is None:
                    entry = self.entries[key] = Entry(backend.allocate_snapshot())
                if input_pending is not None and input_pending():
                    return True
                self.render_snapshot(entry, screen, current_stamp, current_key)
            except (*DRM_ERRORS, ValueError, MemoryError) as error:
                if entry is not None:
                    entry.screen = None
                    entry.retry_at = now + 10
                else:
                    self.retry_at = now + 10
                log.warning('Rail snapshot %s unavailable: %s', key[1], error)
            finally:
                self.cpu_ns += time.thread_time_ns() - cpu_start
                ended = time.monotonic()
                if ended - started > .05:
                    self.slow_captures = [sample for sample in self.slow_captures if ended - sample[1] < 1]
                    self.slow_captures.append((key[1], started, ended))
                if self.trace:
                    log.info('instant-nav capture=%s cma_kib=%d captures=%d cpu_ns=%d capture_ms=%.1f',
                             key[1], len(self.entries) * SIZE // 1024, self.captures, self.cpu_ns,
                             (ended - started) * 1000)
            return True

    def render_snapshot(self, entry, screen, stamp, key):
        entry.screen = None  # A partially written endpoint cannot be presented.
        entry.page.sync(start=True, write=True)
        try:
            self.renderer.render(screen.root, self.pipeline.snapshot_scratch, entry.page.pixels)
        finally:
            entry.page.sync(start=False, write=True)
        entry.screen = screen
        entry.revision = screen.snapshot_revision
        entry.stamp = stamp
        entry.view_key = key
        entry.dirty = False
        self.captures += 1

    def refresh_for_tap(self, screen, prepare, stamp, parts_changed, deadline):
        """Project a retained destination and repair its existing unborrowed page."""
        entry = self.entries.get(screen.key)
        if entry is None:
            return None, False, 'no-reserved-page'
        if self.view_busy(screen):
            return None, False, 'destination-busy'
        if time.monotonic() >= deadline:
            return None, False, 'render-budget'
        prepare(screen)
        if time.monotonic() >= deadline:
            return None, True, 'render-budget'
        if self.view_busy(screen) or parts_changed(screen):
            return None, True, 'destination-changed'
        current_stamp, key = stamp(screen), self.view_key(screen)
        if self.matches(entry, screen, current_stamp, key):
            return entry, True, 'projected'
        if not self.backend.snapshot_writable(entry.page):
            return None, True, 'page-borrowed'
        if time.monotonic() < entry.retry_at:
            return None, True, 'capture-backoff'
        try:
            self.render_snapshot(entry, screen, current_stamp, key)
        except (*DRM_ERRORS, ValueError, MemoryError) as error:
            entry.retry_at = time.monotonic() + 10
            log.warning('Cannot render rail destination %s: %s', screen.key[1], error)
            return None, True, 'render-error'
        if (self.view_busy(screen) or parts_changed(screen) or current_stamp != stamp(screen)
                or key != self.view_key(screen)):
            entry.dirty = True
            return None, True, 'destination-changed'
        if time.monotonic() >= deadline:
            return None, True, 'render-budget'
        return entry, True, 'rendered'

    @staticmethod
    def view_busy(screen):
        return screen.snapshot_busy is not None and screen.snapshot_busy()

    def view_key(self, screen):
        key = screen.snapshot_key() if screen.snapshot_key is not None else None
        if self.effect == 'cut' and (hero := getattr(screen, 'hero3d', None)) is not None:
            return key, hero.from_cache
        return key

    @staticmethod
    def matches(entry, screen, stamp, view_key):
        return (entry.screen is screen and not entry.dirty and entry.revision == screen.snapshot_revision
                and entry.stamp == stamp and entry.view_key == view_key)

    def cached_destination(self, previous, screen, stamp):
        if previous is None or previous.key not in self.keys or screen is None:
            return None
        entry = self.entries.get(screen.key) if self.sync_backend() is not None else None
        if (entry is not None and not self.view_busy(screen)
                and self.matches(entry, screen, stamp(screen), self.view_key(screen))):
            return entry

    def candidate(self, previous, screen, parts_changed, stamp):
        entry = self.cached_destination(previous, screen, stamp)
        if entry is not None and not parts_changed(screen):
            return entry

    def start(self, previous, entry):
        backend = self.backend
        if self.transition is not None:
            self.cancel()
            return False
        if backend.busy:
            return False
        try:
            reverse = self.keys.index(previous.key) > self.keys.index(entry.screen.key)
            if not self.allow_effect():
                if not backend.present_snapshot(entry.page):
                    return False
            elif self.neon is not None:
                if not self.start_neon(entry, reverse):
                    return False
            elif self.compose is not None and self.pipeline.pause_flushes(wait=False):
                self.transition = Transition(entry.page, self.effect, reverse)
                self.advance()
            elif not backend.present_snapshot(entry.page):
                return False
        except DRM_ERRORS as error:
            self.pipeline.display_failed(error)
            self.sync_backend()
            return False
        self.hits += 1
        # Make the most recently presented entry the last eviction candidate.
        key = entry.screen.key
        self.entries[key] = self.entries.pop(key)
        if self.trace:
            log.info('instant-nav hit=%s hit_count=%d revision=%d', entry.screen.key[1], self.hits, entry.revision)
        return True

    @property
    def pipelined_active(self):
        return isinstance(self.transition, FrameProducer)

    def start_neon(self, entry, reverse):
        backend = self.backend
        if not self.pipeline.pause_flushes(wait=False):
            return False
        accepted = False
        try:
            try:
                shadow, incoming = backend.shadow_ptr(), entry.page.pixels
                producer = FrameProducer(self.neon, backend.begin_frame, shadow, incoming, CONTENT, self.effect, reverse)
            except Exception as error:
                log.warning('Finishing without a transition: cannot prepare endpoints: %s', error)
                return backend.present_snapshot(entry.page)
            screen = entry.screen

            def finished(presented):
                self.transition = None
                shadow_current = False
                try:
                    if presented:
                        try:
                            self.lv.ffi.memmove(shadow, incoming, SIZE)
                        except Exception as error:
                            raise TransitionRenderError(f'Cannot copy transition endpoint: {error}') from error
                        backend.mark_shadow_current(producer.final_page)
                        shadow_current = True
                finally:
                    self.finished_press_us = time.monotonic_ns() // 1000
                    self.pipeline.resume_flushes(redraw=not shadow_current or self.active is not screen)
                    self.display.get_refr_timer().ready()

            try:
                accepted = backend.start_transition(producer, finished, prime=self.can_prime())
            except TransitionRenderError as error:
                log.warning('Finishing without a transition: %s', error)
                return backend.present_snapshot(entry.page)
            if accepted:
                self.transition = producer
            return accepted
        finally:
            if not accepted:
                self.pipeline.resume_flushes(redraw=False)

    def activate(self, screen):
        # Suppress the screen-load invalidation only. Interaction, telemetry
        # and layout invalidations continue to accumulate during transitions.
        root = screen.root
        self.active = screen
        self.display.enable_invalidation(False)
        try:
            self.lv.screen_load(root)
        finally:
            self.display.enable_invalidation(True)

    def cancel(self):
        if self.pipelined_active:
            self.backend.finish_transition()
        elif self.transition is not None:
            self.transition.cancelled = True

    def reject_press(self, timestamp_us):
        if self.transition is not None:
            self.cancel()
            return True
        # The DRM event is serviced before evdev when both fds are readable.
        # Keep blocking a buffered press that began before the screen changed.
        if self.finished_press_us is not None and timestamp_us <= self.finished_press_us:
            return True
        self.finished_press_us = None
        return False

    def advance(self):
        backend = self.sync_backend()
        transition = self.transition
        if transition is None or self.pipelined_active or backend.busy:
            return
        if transition.finishing:
            self.transition = None
            self.finished_press_us = time.monotonic_ns() // 1000
            self.pipeline.resume_flushes(redraw=False)
            self.display.get_refr_timer().ready()
            return
        try:
            next_step = transition.step + 1
            if transition.cancelled or next_step >= transition.frames:
                if backend.present_snapshot(transition.snapshot):
                    transition.finishing = True
                return
            page = backend.try_begin_frame()
            if page is None:
                return
            slide = transition.effect == 'slide'
            limit = CONTENT if slide else 255
            eased = 1 - (1 - next_step / transition.frames) ** 3
            value = min(round(limit * eased), limit - (transition.frames - next_step))
            address = self.renderer.address
            self.compose(address(page.pixels), address(backend.shadow_ptr()), address(transition.snapshot.pixels),
                         slide, value, transition.reverse)
            backend.submit(page, wait=False)
            transition.step = next_step
        except DRM_ERRORS as error:
            self.pipeline.display_failed(error)
            self.sync_backend()
