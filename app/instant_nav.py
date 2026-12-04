"""Pre-rendered rail destinations, with a vblank-driven KMS handoff."""
import ctypes as ct
from dataclasses import dataclass
import gc
import logging
import math
import os
from pathlib import Path
import time

from kms_display import DRM_ERRORS, SIZE, STRIDE, TransitionRenderError
from ui_transition import FrameProducer, Neon, STEPS


WIDTH, HEIGHT, CONTENT = 800, 480, 696
TAP_PREPARE_BUDGET = .025
DIRTY_PREPARE_BUDGET = .030
MAX_REPAIR_RECTS = 8
MAX_REPAIR_PIXELS = 42_000
log = logging.getLogger('ui')


def dirty_prepare_budget():
    setting = os.environ.get('KOBRA_DIRTY_PREP_MS')
    if setting is None:
        return DIRTY_PREPARE_BUDGET
    try:
        milliseconds = float(setting)
        if math.isfinite(milliseconds) and milliseconds > 0:
            return milliseconds / 1000
    except ValueError:
        pass
    log.warning('Invalid KOBRA_DIRTY_PREP_MS; using the 30 ms repair deadline')
    return DIRTY_PREPARE_BUDGET


def measure(phases, phase, action, *args, **kwargs):
    if phases is None:
        return action(*args, **kwargs)
    started = time.monotonic()
    cpu = time.thread_time() if phase == 'projection' else None
    try:
        return action(*args, **kwargs)
    finally:
        phases[phase] = phases.get(phase, 0.0) + time.monotonic() - started
        if cpu is not None:
            phases['projection_cpu'] = phases.get('projection_cpu', 0.0) + time.thread_time() - cpu


class Rect(ct.Structure):
    _fields_ = [(name, ct.c_int32) for name in ('x1', 'y1', 'x2', 'y2')]

    def bounds(self):
        return self.x1, self.y1, self.x2, self.y2


class SnapshotDamage:
    def __init__(self):
        self.rects = []
        self.widgets = {}
        self.updates = 0
        self.blocked = None
        self.files_frame = None

    def add(self, bounds):
        if bounds is None or self.blocked:
            return
        a, b, c, d = bounds
        x1, y1, x2, y2 = max(a, 0), max(b, 0), min(c, WIDTH - 1), min(d, HEIGHT - 1)
        if x1 > x2 or y1 > y2:
            return
        # Restart after a merge since the expanded clip may intersect an earlier one.
        i = 0
        while i < len(self.rects):
            a, b, c, d = self.rects[i]
            if a <= x1 <= x2 <= c and b <= y1 <= y2 <= d:
                return
            if a <= x2 and x1 <= c and b <= y2 and y1 <= d:
                self.rects.pop(i)
                x1, y1, x2, y2 = min(a, x1), min(b, y1), max(c, x2), max(d, y2)
                i = 0
            else:
                i += 1
        self.rects.append((x1, y1, x2, y2))
        if len(self.rects) > MAX_REPAIR_RECTS:
            self.blocked = 'damage-rect-limit'
        elif sum((c - a + 1) * (d - b + 1) for a, b, c, d in self.rects) > MAX_REPAIR_PIXELS:
            self.blocked = 'damage-pixel-limit'


@dataclass
class Entry:
    page: object
    screen: object = None
    revision: int = -1
    stamp: object = None
    view_key: object = None
    dirty: bool = False
    retry_at: float = 0.0
    damage: object = None


class SnapshotRenderer:
    repair = None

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
        try:
            repair = ct.CDLL(str(directory / 'artifacts' / 'snapshot_repair.so'))
            render_clip = repair.fx_snapshot_repair
            widget_bounds = repair.fx_snapshot_bounds
        except (OSError, AttributeError) as error:
            if (directory / 'artifacts' / 'snapshot_repair.so').exists():
                log.warning('Clipped rail snapshot renderer unavailable: %s', error)
        else:
            self.repair = render_clip
            self.repair.argtypes = (ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.POINTER(Rect), ct.c_uint)
            self.repair.restype = ct.c_int
            self.bounds = widget_bounds
            self.bounds.argtypes = (ct.c_void_p, ct.POINTER(Rect))
            self.bounds.restype = ct.c_int

    def add_widget_bounds(self, damage, widget):
        area = Rect()
        result = self.bounds(self.address(widget._pointer), ct.byref(area))
        if result < 0:
            damage.blocked = 'layout-managed'
        elif result:
            damage.add(area.bounds())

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
        self.repair_enabled = self.effect == 'slide' and self.renderer.repair is not None
        self.prepare_budget = dirty_prepare_budget() if self.repair_enabled else TAP_PREPARE_BUDGET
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
            if entry.damage is not None:
                entry.damage.files_frame = None
            if self.effect == 'cut' or entry.damage is not None:
                native, ffi = self.lv._lvgl, self.lv.ffi
                ptr = native.lv_event_get_param(event._pointer)
                # Snapshots are captured with the rail at rest. Its only live
                # changes within this strip are press feedback. The tap gate
                # rejects destinations whose rail has not returned to rest.
                if ptr != ffi.NULL:
                    area = ffi.cast('lv_area_t *', ptr)[0]
                    if area.x2 < WIDTH - CONTENT:
                        return
                    if entry.damage is not None:
                        entry.damage.add((area.x1, area.y1, area.x2, area.y2))
                elif entry.damage is not None:
                    entry.damage.blocked = 'unknown-invalidation'
            entry.dirty = True

    def widget_changing(self, screen, widget):
        entry = self.entries.get(screen.key)
        if entry is None or entry.screen is not screen or entry.damage is None:
            return
        entry.dirty = True
        damage = entry.damage
        if damage.blocked:
            return
        damage.updates += 1
        pointer = widget._pointer
        if pointer not in damage.widgets:
            if len(damage.widgets) >= MAX_REPAIR_RECTS:
                damage.blocked = 'damage-widget-limit'
                return
            damage.widgets[pointer] = widget
            self.renderer.add_widget_bounds(damage, widget)

    def stage_files_capture(self, screen, backend, page, stamp):
        entry = self.entries.get(screen.key)
        if entry is None or entry.screen is not screen or entry.damage is None:
            return False
        damage = entry.damage
        damage.files_frame = None
        if self.active is not screen or self.backend is not backend or self.transition is not None:
            return False
        needs_recapture = (damage.blocked == 'damage-pixel-limit' or
                           screen.snapshot_revision != entry.revision + damage.updates)
        if not needs_recapture or screen.files_drag_x:
            return False
        if self.lv.layer_top().get_child_count() or self.lv.layer_sys().get_child_count():
            return False
        damage.files_frame = page, screen.snapshot_revision, stamp(screen), self.view_key(screen)
        return True

    def complete_files_capture(self, page, blocked):
        screen, backend = self.active, self.backend
        entry = self.entries.get(screen.key) if screen is not None else None
        if entry is None or entry.screen is not screen or entry.damage is None:
            return
        receipt = entry.damage.files_frame
        if receipt is None or receipt[0] is not page:
            return
        entry.damage.files_frame = None
        _, revision, stamp, view_key = receipt
        # The first Files paint after a slide can still have the snapshot on
        # scanout. Wait for this normal frame to take its place before writing.
        if (self.transition is not None or backend is not self.pipeline.scanout
                or revision != screen.snapshot_revision or screen.files_drag_x
                or not backend.shadow_is_current(page) or not backend.snapshot_writable(entry.page)):
            return
        try:
            if blocked():
                return
        except OSError:
            # Treat an unreadable input state as busy and let KMS queue the next flip.
            return
        try:
            # LVGL has already painted and rotated the full visible state. Copy
            # the cached KMS shadow once, without re-rendering the tiles or
            # reading back from the scanout allocation.
            self.write_snapshot(entry, None, 'visible', self.lv.ffi.memmove,
                                entry.page.pixels, backend.shadow_ptr(), SIZE)
        except (*DRM_ERRORS, MemoryError) as error:
            entry.retry_at = time.monotonic() + 10
            log.warning('Cannot refresh Files rail snapshot from scanout: %s', error)
            return
        self.publish(entry, screen, stamp, view_key)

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

    def write_snapshot(self, entry, phases, phase, render, *args):
        entry.screen = None  # A partially written endpoint cannot be presented.
        measure(phases, 'sync', entry.page.sync, start=True, write=True)
        try:
            return measure(phases, phase, render, *args)
        finally:
            measure(phases, 'sync', entry.page.sync, start=False, write=True)

    def render_snapshot(self, entry, screen, stamp, key, phases=None):
        self.write_snapshot(entry, phases, 'full', self.renderer.render,
                            screen.root, self.pipeline.snapshot_scratch, entry.page.pixels)
        self.publish(entry, screen, stamp, key)

    def publish(self, entry, screen, stamp, key):
        entry.screen = screen
        entry.revision = screen.snapshot_revision
        entry.stamp = stamp
        entry.view_key = key
        entry.dirty = False
        entry.damage = SnapshotDamage() if getattr(self, 'repair_enabled', False) else None
        self.captures += 1

    def repair_snapshot(self, entry, screen, stamp, key, deadline, phases):
        damage = entry.damage
        if entry.screen is not screen:
            return 'snapshot-replaced'
        if damage is None:
            return 'damage-unknown'
        if entry.view_key != key:
            return 'view-key'
        if entry.stamp != stamp:
            return 'view-stamp'
        if damage.blocked:
            return damage.blocked
        if screen.snapshot_revision != entry.revision + damage.updates:
            return 'untracked-revision'
        screen.root.update_layout()
        if screen.snapshot_revision != entry.revision + damage.updates:
            return 'untracked-layout-revision'
        for widget in damage.widgets.values():
            if not self.lv._lvgl.lv_obj_is_valid(widget._pointer):
                return 'widget-replaced'
            self.renderer.add_widget_bounds(damage, widget)
        if damage.blocked:
            return damage.blocked
        if time.monotonic() >= deadline:
            return 'render-budget'
        if damage.rects:
            renderer = self.renderer
            rects = (Rect * len(damage.rects))(*(Rect(*rect) for rect in damage.rects))
            if not self.write_snapshot(entry, phases, 'clip', renderer.repair,
                                       renderer.address(screen.root._pointer),
                                       renderer.address(self.pipeline.snapshot_scratch),
                                       renderer.address(entry.page.pixels), rects, len(rects)):
                raise ValueError('Cannot render clipped rail snapshot')
        self.publish(entry, screen, stamp, key)
        return 'repaired'

    def refresh_for_tap(self, screen, prepare, stamp, parts_changed, deadline, phases=None):
        """Project a retained destination and repair its existing unborrowed page."""
        entry = self.entries.get(screen.key)
        if entry is None:
            return None, False, 'no-reserved-page'
        if self.view_busy(screen):
            return None, False, 'destination-busy'
        if time.monotonic() >= deadline:
            return None, False, 'render-budget'
        measure(phases, 'projection', prepare, screen)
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
            if getattr(self, 'repair_enabled', False):
                result = self.repair_snapshot(entry, screen, current_stamp, key, deadline, phases)
                if result != 'repaired':
                    # Let the normal view draw the cut. The idle capture path
                    # can replace the complete cached endpoint off the tap path.
                    if result == 'render-budget':
                        return None, True, result
                    self.cursor = self.keys.index(screen.key)
                    if phases is not None:
                        phases['fallback'] = result
                    return None, True, 'full-recapture'
            else:
                self.render_snapshot(entry, screen, current_stamp, key, phases)
                result = 'rendered'
        except (*DRM_ERRORS, ValueError, MemoryError) as error:
            entry.retry_at = time.monotonic() + 10
            log.warning('Cannot render rail destination %s: %s', screen.key[1], error)
            return None, True, 'render-error'
        if (self.view_busy(screen) or parts_changed(screen) or current_stamp != stamp(screen)
                or key != self.view_key(screen)):
            entry.dirty = True
            entry.damage = None
            return None, True, 'destination-changed'
        if time.monotonic() >= deadline:
            return None, True, 'render-budget'
        return entry, True, result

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
        resume_gc = gc.isenabled()
        if resume_gc:
            gc.disable()
        try:
            try:
                shadow, incoming = backend.shadow_ptr(), entry.page.pixels
                producer = FrameProducer(self.neon, backend.begin_frame, shadow, incoming, CONTENT, self.effect, reverse,
                                         endpoint=entry.page.page)
            except Exception as error:
                log.warning('Finishing without a transition: cannot prepare endpoints: %s', error)
                return backend.present_snapshot(entry.page)
            screen = entry.screen
            producer.activate_on_finish = None

            def finished(presented):
                self.transition = None
                shadow_current = False
                try:
                    if producer.activate_on_finish is not None:
                        self._activate(producer.activate_on_finish)
                    if presented:
                        try:
                            self.lv.ffi.memmove(shadow, incoming, SIZE)
                        except Exception as error:
                            raise TransitionRenderError(f'Cannot copy transition endpoint: {error}') from error
                        backend.mark_shadow_current(producer.final_page)
                        shadow_current = True
                finally:
                    if resume_gc:
                        gc.enable()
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
                if resume_gc:
                    gc.enable()
                self.pipeline.resume_flushes(redraw=False)

    def activate(self, screen):
        transition = self.transition
        if isinstance(transition, FrameProducer) and transition.effect == 'slide':
            transition.activate_on_finish = screen
            return
        self._activate(screen)

    def _activate(self, screen):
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
