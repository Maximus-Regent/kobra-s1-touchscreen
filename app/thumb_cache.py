"""Background PNG decoding with a bounded cache of display-size LVGL sources."""
from collections import OrderedDict
import ctypes as ct
from functools import cached_property
import hashlib
import logging
import mmap
import os
import tempfile
from threading import Lock
import time
from types import SimpleNamespace

from files_thumb_pixels import FallbackPaused, HEIGHT, WIDTH, bind_symbol, convert, native_scaler
from pixel_memory import buffer as pixel_buffer
from kms_display import MEMORY_RECOVER_KIB, MEMORY_SHED_KIB, available_kib


MIN_AVAILABLE_KIB = 40 * 1024
MAX_SOURCE_BYTES = 4 * 1024 * 1024
RICH_PREVIEW_BYTES = 32 * 1024 * 1024
PREVIEW_RENDER_KIB = 256
VISIBLE_WORK_KIB = 6 * 1024
log = logging.getLogger('ui')


def thumbnail_source(metadata, width, height):
    """Return the small source if it covers the box, else the full source."""
    def rank(source):
        _, w, h = source
        return (0, w * h) if w >= width and h >= height else (1, -w * h)

    variants = metadata.get('thumbnail_variants')
    if variants:
        variants = sorted(variants, key=rank)
    else:
        sw, sh = metadata.get('thumb_small_w') or 0, metadata.get('thumb_small_h') or 0
        small = metadata.get('thumb_small'), sw, sh
        full = metadata.get('thumb'), metadata.get('thumb_w') or 0, metadata.get('thumb_h') or 0
        variants = (small, full) if sw >= width and sh >= height else (full, small)

    for path, w, h in variants:
        if not path or w * h * 4 > MAX_SOURCE_BYTES:
            continue
        try:
            return path, os.stat(path)
        except (OSError, ValueError):
            continue
    return None


class PngImage(ct.Structure):
    # libpng's simplified API needs no LVGL calls, callbacks or longjmp.
    _fields_ = [('opaque', ct.c_void_p), ('version', ct.c_uint32),
                ('width', ct.c_uint32), ('height', ct.c_uint32),
                ('format', ct.c_uint32), ('flags', ct.c_uint32),
                ('colormap_entries', ct.c_uint32), ('warning_or_error', ct.c_uint32),
                ('message', ct.c_char * 64)]


class PngDecoder:
    def __init__(self):
        self.lib = ct.CDLL('libpng16.so.16')
        png = ct.POINTER(PngImage)
        self.begin = bind_symbol(self.lib, 'png_image_begin_read_from_file', (png, ct.c_char_p), ct.c_int)
        self.finish = bind_symbol(self.lib, 'png_image_finish_read',
                                  (png, ct.c_void_p, ct.c_void_p, ct.c_int32, ct.c_void_p), ct.c_int)
        self.free = bind_symbol(self.lib, 'png_image_free', (png,), None)

    def decode(self, key, *, admit=None, overhead_kib=0):
        if available_kib() < MIN_AVAILABLE_KIB:
            return None
        path, *identity, _, _ = key
        return self.decode_path(path, identity, admit=admit, overhead_kib=overhead_kib)

    def decode_path(self, path, identity=None, *, admit=None, overhead_kib=None):
        png = PngImage(version=1)
        with open(path, 'rb') as source:
            file_stat = os.fstat(source.fileno())
            if identity is not None and identity != [file_stat.st_dev, file_stat.st_ino, file_stat.st_size, file_stat.st_mtime_ns]:
                raise ValueError('Thumbnail file changed before decode')
            try:
                filename = os.fsencode(f'/proc/self/fd/{source.fileno()}')
                if not self.begin(ct.byref(png), filename):
                    raise ValueError(png.message.decode(errors='replace'))
                size = png.width * png.height * 4
                if size <= 0 or size > MAX_SOURCE_BYTES:
                    raise ValueError(f'Thumbnail dimensions exceed decode budget: {png.width}×{png.height}')
                # Files can hold the PNG, an equally large crop and its
                # alpha plane before the small output tile is ready.
                workspace = ((size * 9 // 4 + 96 * 1024 + 1023) // 1024 if overhead_kib is None
                             else (size + 1023) // 1024 + overhead_kib)
                if admit is not None and not admit(workspace):
                    return None
                png.format = 0x13  # PNG_FORMAT_BGRA
                pixels = (ct.c_uint8 * size).from_buffer(pixel_buffer(size))
                if not self.finish(ct.byref(png), None, pixels, 0, None):
                    raise ValueError(png.message.decode(errors='replace'))
            finally:
                self.free(ct.byref(png))
        return pixels, png.width, png.height


def lower_worker_priority():
    # On Linux 0 targets this calling thread, preserving the UI's priority.
    os.setpriority(os.PRIO_PROCESS, 0, 19)


def image_descriptor(lv, pixels, width, height, color_format):
    source = lv.ffi.new('lv_image_dsc_t *')
    source.header.magic = 0x19  # LV_IMAGE_HEADER_MAGIC
    source.header.cf = color_format.value
    source.header.w = width
    source.header.h = height
    source.header.stride = width * 4
    source.data_size = width * height * 4
    source.data = lv.ffi.cast('uint8_t *', pixels)
    return source


class ThumbnailCache:
    def __init__(self, lv, byte_budget=2 * 1024 * 1024, *, touching=lambda: False, widget_event=None, notify=None):
        self.lv = lv
        self.touching = touching
        self.widget_event = widget_event
        self.notify = notify
        self.notify_growth = None
        self.notify_eviction = None
        self.make_visible_room = None
        self.growth_idle = lambda: True
        self.deferred = False
        self.byte_budget = byte_budget
        self.normal_byte_budget = byte_budget
        self.adaptive_growth = False
        self.can_grow = lambda _reserve: False
        self.bytes = 0
        self.entries = OrderedDict()
        self.live = {}
        self.waiting = OrderedDict()
        self.failed = OrderedDict()
        self.pending = None
        self.canvas = None
        self._canvas_pixels = None
        self._reserve_warned = False
        self._memory_warned = False
        self._publish_warned = False
        self.worker = None
        self.timer = lv.timer_create(self._pump, 80, None)
        self.timer.pause()

        @lv.ffi.callback('void(lv_event_t *)')
        def release(event):
            target = lv._lvgl.lv_event_get_current_target(event)
            self._detach(lv.ffi.cast('lv_obj_t *', target))

        self._release = release

    @cached_property
    def decoder(self):
        try:
            return PngDecoder()
        except (OSError, AttributeError) as error:
            log.warning('Thumbnail decoder lookup %s failed (%s %r)',
                        getattr(error, 'name', None) or 'libpng16.so.16',
                        type(error).__name__, error, exc_info=True)
            return None

    def apply(self, image, path, stat, width, height):
        lv = self.lv
        key = (path, stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, width, height)
        if (self.decoder is None or key in self.failed or min(width, height) <= 0
                or width * height * 4 > self.byte_budget
                or lv._lvgl.lv_draw_buf_width_to_stride(width, lv.COLOR_FORMAT.ARGB8888.value) != width * 4):
            return False
        target = image._pointer
        if target in self.live:
            self._detach(target)
        elif self._attach_release(image) is None:
            return False
        self.live[target] = key
        entry = self.entries.get(key)
        if entry is not None:
            self.entries.move_to_end(key)
            self._attach(target, entry)
        else:
            self.waiting.setdefault(key, set()).add(target)
            self.timer.resume()
        return True

    def prewarm(self, source, width, height):
        """Queue at most one preview that has no live LVGL user."""
        if self.decoder is None or self.pending is not None or self.waiting:
            return False
        path, stat = source
        key = (path, stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, width, height)
        if key in self.entries or key in self.failed:
            return False
        size = width * height * 4
        if self.bytes + size > RICH_PREVIEW_BYTES or not self.can_grow(self.preview_reserve(key)):
            return False
        self.byte_budget = RICH_PREVIEW_BYTES
        self.waiting[key] = set()
        self.timer.resume()
        return True

    def preview_full(self, width, height):
        return self.bytes + width * height * 4 > RICH_PREVIEW_BYTES

    def stop_prewarm(self):
        for key, users in tuple(self.waiting.items()):
            if not users:
                del self.waiting[key]
        self.byte_budget = self.normal_byte_budget

    def _attach_release(self, image):
        code = self.lv.EVENT_CODE.DELETE
        if self.widget_event is None:
            return image.add_event_cb(self._release, code, None)
        return self.widget_event(image, self._release, code)

    def _attach(self, target, entry):
        self.lv._lvgl.lv_image_set_src(target, entry.source)
        entry.users += 1

    def _detach(self, target):
        key = self.live.pop(target, None)
        if key in self.entries:
            self.entries[key].users -= 1
        if key in self.waiting:
            targets = self.waiting[key]
            targets.discard(target)
            if not targets:
                del self.waiting[key]

    def resume_ready(self):
        done = self.pending is not None and self.pending[1].done()
        if (self.deferred or done) and not self.touching():
            self.deferred = False
            self.timer.resume()
            self.timer.ready()

    @staticmethod
    def preview_reserve(key):
        return (key[-2] * key[-1] * 4 + 1023) // 1024 + PREVIEW_RENDER_KIB

    def _decode(self, key, speculative=False):
        if speculative:
            def admit(kib):
                return self.growth_idle() and self.can_grow(kib)

            reserve = self.preview_reserve(key)
            decoded = self.decoder.decode(key, admit=admit, overhead_kib=reserve)
            if decoded is None or not admit(reserve):
                return None
        else:
            decoded = self.decoder.decode(key)
        if decoded is None:
            return None
        return decoded, pixel_buffer(key[-2] * key[-1] * 4)

    def _pump(self, _):
        if self.touching():
            if self.notify is not None:
                self.deferred = True
                self.timer.pause()
            return
        if self.pending is not None:
            key, future = self.pending
            if not future.done():
                if self.notify is not None:
                    self.timer.pause()
                return
            decoded = None
            try:
                if key in self.waiting:
                    decoded = future.result()
                    if (decoded is not None and available_kib() >= MIN_AVAILABLE_KIB and
                            (self.waiting[key] or self.growth_idle() and
                             self.can_grow(self.preview_reserve(key)))):
                        self._publish(key, *decoded)
                    elif not self.waiting[key]:
                        del self.waiting[key]
            except Exception as error:
                if not self._publish_warned:
                    self._publish_warned = True
                    log.warning('Cannot cache thumbnail %s at %s (%s %r)', key[0],
                                getattr(error, 'name', None) or 'decode/publish',
                                type(error).__name__, error, exc_info=True)
                self.waiting.pop(key, None)
                self.failed[key] = None
                if len(self.failed) > 32:
                    self.failed.popitem(last=False)
            finally:
                # A finished Pipeline decode can still own its 4 MiB scratch.
                del decoded, future
                self.pending = None
                if self.notify_growth is not None:
                    self.notify_growth()
        if not self.waiting:
            self.timer.pause()
            return
        if available_kib() < MIN_AVAILABLE_KIB:
            if not self._memory_warned:
                log.warning('Thumbnail prewarm waiting for %d MiB MemAvailable', MIN_AVAILABLE_KIB // 1024)
                self._memory_warned = True
            self.timer.set_period(1000)
            return
        self.timer.set_period(80)
        for key in tuple(self.waiting):
            width, height = key[-2:]
            speculative = not self.waiting[key]
            if speculative:
                if not self.growth_idle():
                    self.waiting.pop(key, None)
                    continue
                if not self.can_grow(self.preview_reserve(key)):
                    if self.adaptive_growth:
                        self.waiting.pop(key, None)
                    continue
            if self._reserve(width * height * 4, evict=False):
                submit = self.submit_growth if speculative else self.submit
                if speculative:
                    future = submit(self._decode, key, True)
                else:
                    if self.make_visible_room is not None:
                        self.make_visible_room()
                    future = submit(self._decode, key)
                self.pending = key, future
                if self.notify is not None:
                    self.timer.pause()
                break
        else:
            if self.waiting:
                self.timer.set_period(1000)
            else:
                self.timer.pause()

    def submit(self, fn, *args):
        return self._submit(self.notify, fn, *args)

    def submit_growth(self, fn, *args):
        notify = self.notify_growth if self.notify_growth is not None else self.notify
        return self._submit(notify, fn, *args)

    def _submit(self, notify, fn, *args):
        if self.worker is None:
            from concurrent.futures import ThreadPoolExecutor

            self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='thumbs',
                                             initializer=lower_worker_priority)
        future = self.worker.submit(fn, *args)
        if notify is not None:
            future.add_done_callback(lambda _: notify())
        return future

    def enable_files(self, directory, idle):
        self.files = FilesThumbnailWindow(directory, idle, self)

    def decode_active(self):
        files = getattr(self, 'files', None)
        pending = files._pending if files is not None else None
        return self.pending is not None or (pending is not None and not pending.done())

    def _evict(self, key):
        entry = self.entries[key]
        self.lv._lvgl.lv_image_cache_drop(entry.source)
        self.bytes -= entry.source.data_size
        del self.entries[key]
        if self.notify_eviction is not None:
            self.notify_eviction()

    def reclaim_for_visible(self, target_kib):
        """Return speculative mappings to make room for a foreground decode."""
        needed = (target_kib - available_kib()) * 1024
        if needed <= 0:
            return
        for key in tuple(self.entries):
            entry = self.entries[key]
            if entry.users:
                continue
            if entry.pixels == self._canvas_pixels:
                self.canvas.delete()
                self.canvas = self._canvas_pixels = None
            needed -= entry.source.data_size
            self._evict(key)
            del entry
            if needed <= 0:
                needed = (target_kib - available_kib()) * 1024
                if needed <= 0:
                    break

    def shed_unpinned(self):
        if self.adaptive_growth:
            self.stop_prewarm()
        for key, entry in tuple(self.entries.items()):
            if not entry.users:
                self._evict(key)
        if (self.adaptive_growth and self.canvas is not None and
                all(entry.pixels != self._canvas_pixels for entry in self.entries.values())):
            self.canvas.delete()
            self.canvas = self._canvas_pixels = None

    def _reserve(self, size, *, evict=True):
        needed = self.bytes + size - self.byte_budget
        if needed <= 0:
            return True
        candidates = []
        for key, entry in self.entries.items():
            if not entry.users:
                candidates.append((key, entry))
                needed -= entry.source.data_size
                if needed <= 0:
                    if evict:
                        for old_key, _ in candidates:
                            self._evict(old_key)
                    return True
        if not self._reserve_warned:
            log.warning('Thumbnail cache capacity pinned by live images')
            self._reserve_warned = True
        return False

    def _publish(self, key, decoded, backing=None):
        lv = self.lv
        raw, source_width, source_height = decoded
        width, height = key[-2:]
        size = width * height * 4
        if not self._reserve(size):
            return
        ffi = self.lv.ffi
        raw_source = image_descriptor(lv, ct.addressof(raw), source_width, source_height, lv.COLOR_FORMAT.ARGB8888)
        pixels = ffi.from_buffer('uint32_t[]', backing if backing is not None else pixel_buffer(width * height * 4))
        scale = max(1, int(256 * min(width / source_width, height / source_height, 1.0)))
        try:
            self._render(pixels, width, height, raw_source, scale)
        finally:
            self.lv._lvgl.lv_image_cache_drop(raw_source)
        source = image_descriptor(lv, pixels, width, height, lv.COLOR_FORMAT.ARGB8888)
        entry = SimpleNamespace(pixels=pixels, source=source, users=0)
        self.entries[key] = entry
        self.bytes += size
        for target in self.waiting.pop(key):
            self._attach(target, entry)

    def _render(self, pixels, width, height, source, scale):
        lv = self.lv
        ffi, native = lv.ffi, lv._lvgl
        if self.canvas is None:
            self.canvas = lv.canvas(lv.layer_top())
            self.canvas.add_flag(lv.OBJ_FLAG.HIDDEN)
        self.canvas.set_buffer(pixels, width, height, lv.COLOR_FORMAT.ARGB8888)
        layer = ffi.new('lv_layer_t *')
        dsc = ffi.new('lv_draw_image_dsc_t *')
        native.lv_draw_image_dsc_init(dsc)
        dsc.src = source
        dsc.scale_x = dsc.scale_y = scale
        sw, sh = source.header.w, source.header.h
        dsc.pivot.x, dsc.pivot.y = sw // 2, sh // 2
        dsc.antialias = True
        x, y = width // 2 - sw // 2, height // 2 - sh // 2
        area = ffi.new('lv_area_t *', (x, y, x + sw - 1, y + sh - 1))
        native.lv_canvas_init_layer(self.canvas._pointer, layer)
        try:
            native.lv_draw_image(layer, dsc, area)
        finally:
            native.lv_canvas_finish_layer(self.canvas._pointer, layer)
            self._canvas_pixels = pixels


FILES_PAGE_SIZE = 6
PIXEL_BYTES = WIDTH * HEIGHT * 4
FILES_DISK_LIMIT = 16 * 1024 * 1024
FILES_ADMIT_KIB = MIN_AVAILABLE_KIB
FILES_PAUSE_KIB = 32 * 1024
FILES_EVICT_KIB = 24 * 1024
FILES_MEMORY_CHECK_S = 5.0
files_log = logging.getLogger('ui.files')


def files_cache_name(key):
    digest = hashlib.blake2s(repr(key).encode('utf-8', 'surrogatepass'), digest_size=20).hexdigest()
    return digest + '.xrgb'


def map_pixels(path):
    with open(path, 'rb') as cache:
        if os.fstat(cache.fileno()).st_size == PIXEL_BYTES:
            try:
                return mmap.mmap(cache.fileno(), PIXEL_BYTES, access=mmap.ACCESS_READ)
            except OSError:
                pixels = pixel_buffer(PIXEL_BYTES)
                return pixels if cache.readinto(pixels) == PIXEL_BYTES else None
    return None


class PipelineScratchPending(Exception):
    """The previous Pipeline decode still owns scratch until the UI collects it."""


class FilesThumbnailWindow:
    """Flash-backed page window served by the shared thumbnail executor."""

    def __init__(self, directory, idle, cache):
        self.directory = directory
        self.idle = idle
        self.cache = cache
        self.ready = {}
        self.ready_revision = 0
        self._window = (), 0
        self._window_lock = Lock()
        self._disk = None
        self._attempts = {}
        self._retry_at = float('inf')
        self._memory_check_at = 0.0
        self._memory_gate = None
        self._memory_pressure = False
        self._lean = False
        self.profile_growth = None
        self.admit_speculative = None
        self._pending = None
        self._paused = False
        self._reported_errors = set()

    @property
    def allow_read_ahead(self):
        if self.profile_growth is not None:
            return not self._lean and self.profile_growth()
        return not self._lean and self._memory_gate == 'admitted'

    def rich_window_ready(self):
        return all(key in self.ready or source is None or self._attempts.get(key, (None,))[0] == source
                   for key, source in self._window[0])

    def set_lean(self, enabled):
        """Stop speculation now and shed on the existing Files worker."""
        with self._window_lock:
            if enabled != self._lean:
                self._lean = enabled
                entries, visible = self._window
                self._window = entries, visible
                self._retry_at = 0.0
                if enabled:
                    self._retain_ready({key for key, _ in entries[:visible]})

    def _set_ready(self, ready):
        self.ready = ready
        self.ready_revision += 1

    def _retain_ready(self, keys):
        # Caller holds _window_lock. LVGL's individual tile descriptors
        # keep their own exported buffers until replaced or deleted.
        if self.ready.keys() - keys:
            self._set_ready({key: pixels for key, pixels in self.ready.items() if key in keys})

    def request(self, sources, visible):
        window = tuple(sources.items()), visible
        with self._window_lock:
            if window != self._window:
                self._window = window
                if self._lean:
                    self._retain_ready({key for key, _ in window[0][:visible]})
                self._retry_at = float('inf') if self.ready.keys() == sources.keys() else 0.0
        self.pump()

    def _retry_window(self, window, delay):
        # A worker can finish after request() or set_lean() invalidates its window.
        with self._window_lock:
            if self._window is window:
                self._retry_at = time.monotonic() + delay

    def retry_deadline(self):
        return self._retry_at if self._pending is None else float('inf')

    def pump(self):
        return self._pump_window(False)

    def pump_growth(self):
        return self._pump_window(True)

    def _pump_window(self, growth):
        self._paused = self.cache.touching()
        if self._paused:
            return
        if self._pending is not None:
            if not self._pending.done():
                return
            try:
                self._pending.result()
            except Exception as error:
                self._report_error('worker', error)
                self._retry_at = time.monotonic() + 1.0
            self._pending = None
        now = time.monotonic()
        if self.profile_growth is not None and not (growth or self._lean or self._window[1]):
            return
        monitor = self._window[0] or (not self._lean and self._disk)
        needs_growth = growth and self._retry_at == float('inf') and not self.rich_window_ready()
        if needs_growth or now >= self._retry_at or (monitor and now >= self._memory_check_at and
                                     (self.profile_growth is None or growth)):
            if self.profile_growth is None:
                self._pending = self.cache.submit(self._run)
            else:
                self._pending = self.cache.submit_growth(self._run)

    def _check_memory(self, visible_keys, window=None):
        if window is None:
            window = self._window
        available = available_kib()
        threshold = MEMORY_RECOVER_KIB if self._memory_pressure else MEMORY_SHED_KIB
        self._memory_pressure = available < threshold
        if available >= FILES_ADMIT_KIB and not self._memory_pressure:
            gate = 'admitted'
        elif available >= FILES_PAUSE_KIB:
            gate = 'hold'
        elif available >= FILES_EVICT_KIB:
            gate = 'paused'
        else:
            gate = 'critical'
        if gate != self._memory_gate:
            self._memory_gate = gate
            files_log.info('Files memory gate %s at %d KiB MemAvailable', gate, available)
        # LVGL can still hold a visible image. Drop cache references without closing its mapping.
        with self._window_lock:
            if self._window is window and (self._lean or (self.profile_growth is None and self._memory_pressure)):
                self._retain_ready(visible_keys)

    def _run(self):
        window = self._window
        try:
            self._prepare_window(window)
        except Exception as error:
            self._report_error('worker', error)
            self._retry_window(window, 1.0)

    def _report_error(self, stage, error, path=None):
        lookup = getattr(error, 'name', None)
        signature = (stage, type(error), lookup)
        if signature not in self._reported_errors:
            self._reported_errors.add(signature)
            files_log.warning('Files thumbnail %s%s at %s (%s %r)', stage,
                              f' {path}' if path else '', lookup or 'no named lookup',
                              type(error).__name__, error, exc_info=True)

    def _prepare_window(self, window):
        entries, visible = window
        wanted = dict(entries)
        visible_keys = {key for key, _ in entries[:visible]}
        self._memory_check_at = time.monotonic() + FILES_MEMORY_CHECK_S
        self._check_memory(visible_keys, window)
        with self._window_lock:
            if self._window is not window:
                return
            self._retain_ready(wanted.keys())
        self._attempts = {key: attempt for key, attempt in self._attempts.items() if key in wanted}
        delay = float('inf')
        for index, (key, source) in enumerate(entries):
            if self._window is not window:
                return
            if self.profile_growth is None and not visible and not self.allow_read_ahead:
                break
            if self._paused:
                delay = .15
                break
            if key in self.ready:
                continue
            shown = index < visible
            attempted_source, retry, attempted_visible = self._attempts.get(key, (None, 0.0, False))
            now = time.monotonic()
            if attempted_source == source and now < retry and (attempted_visible or not shown):
                delay = min(delay, retry - now)
                continue
            self._check_memory(visible_keys, window)
            if index >= visible and not self.allow_read_ahead:
                break
            if index >= visible and (not self.idle() or self.cache.pending is not None):
                delay = min(delay, .15)
                break
            if index >= visible and source is not None and self.admit_speculative is not None:
                if not self.admit_speculative((PIXEL_BYTES + 1023) // 1024):
                    break
            try:
                # Visible misses still decode on the shared nice-19 worker. Under pressure
                # they skip flash writes and release PNG scratch before the next tile.
                visible_now = (lambda: self._window is window and not self._paused) if shown else None
                pixels = self._load(key, source, persist=self.allow_read_ahead, visible=visible_now)
            except PipelineScratchPending:
                delay = min(delay, .05)
                continue
            except FallbackPaused:
                delay = min(delay, .15)
                break
            except Exception as error:
                self._report_error('tile', error, key[0])
                pixels = None
            if pixels is None:
                wait = 30 if source else float('inf')
                self._attempts[key] = source, time.monotonic() + wait, shown
                delay = min(delay, wait)
            else:
                with self._window_lock:
                    current, count = self._window
                    if self._window is not window and not any(
                            item == (key, source) for item in (current[:count] if self._lean else current)):
                        continue
                    self._set_ready(self.ready | {key: pixels})
                if self.cache.notify is not None and index < visible:
                    self.cache.notify()
        if self._window is window:
            self._check_memory(visible_keys, window)
            if self._memory_gate == 'critical':
                try:
                    self._trim_flash(window, visible_keys)
                except OSError as error:
                    files_log.warning('Could not trim Files thumbnail cache: %s', error)
            self._retry_window(window, delay)

    def _load(self, key, source, *, persist, visible):
        filename = files_cache_name(key)
        path = os.path.join(self.directory, filename)
        try:
            pixels = map_pixels(path)
            if pixels is not None:
                if self._disk is not None:
                    self._disk.pop(filename, None)
                    self._disk[filename] = len(pixels)
                return pixels
        except FileNotFoundError:
            pass
        if source is None or self.cache.decoder is None:
            return None
        # A mapped thumbnail needs no PNG scratch. Keep the existing guard at
        # decode admission so the worker cannot retain two PNG scratch buffers.
        pending = self.cache.pending
        if pending is not None and pending[1].done():
            raise PipelineScratchPending
        if visible is None and native_scaler().scale is None:
            return None
        if visible is None and self.admit_speculative is not None:
            decoded = self.cache.decoder.decode_path(source, admit=self.admit_speculative)
            if decoded is None:
                raise FallbackPaused
            _, width, height = decoded
            # The source mapping is resident now. Check the remaining
            # crop, alpha plane, padding and output before conversion.
            remaining = (width * height * 5 + 96 * 1024 + 1023) // 1024
            if not self.admit_speculative(remaining):
                raise FallbackPaused
        else:
            decoded = self.cache.decoder.decode_path(source)
        pixels = convert(*decoded, visible=visible, mapped=True)
        if pixels is None or not persist or not self.allow_read_ahead:
            return pixels
        try:
            self._store(path, filename, pixels)
            return map_pixels(path) or pixels
        except OSError as exc:
            files_log.warning('Could not persist Files thumbnail %s: %s', key[0], exc)
        return pixels

    def _index_disk(self):
        if self._disk is not None:
            return
        existing = []
        try:
            with os.scandir(self.directory) as entries:
                for entry in entries:
                    if entry.name.startswith('.files-write-') and entry.is_file(follow_symlinks=False):
                        os.unlink(entry.path)
                    if entry.name.endswith('.xrgb') and entry.is_file(follow_symlinks=False):
                        stat = entry.stat(follow_symlinks=False)
                        existing.append((stat.st_mtime_ns, entry.name, stat.st_size))
        except FileNotFoundError:
            pass
        self._disk = {name: size for _, name, size in sorted(existing)}

    def _remove_disk_entry(self, name):
        try:
            os.unlink(os.path.join(self.directory, name))
        except FileNotFoundError:
            pass
        return self._disk.pop(name)

    def _trim_flash(self, window, visible_keys):
        self._index_disk()
        keep = set(map(files_cache_name, visible_keys))
        for name in self._disk.keys() - keep:
            if self._window is not window:
                return
            self._remove_disk_entry(name)

    def _store(self, path, filename, pixels):
        os.makedirs(self.directory, exist_ok=True)
        self._index_disk()
        self._disk.pop(filename, None)
        total = sum(self._disk.values())
        while total + len(pixels) > FILES_DISK_LIMIT:
            total -= self._remove_disk_entry(next(iter(self._disk)))
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.directory, prefix='.files-write-', delete=False) as output:
                temporary = output.name
                output.write(pixels)
            os.replace(temporary, path)
            temporary = None
            self._disk[filename] = len(pixels)
        finally:
            if temporary is not None:
                os.unlink(temporary)


def files_image_source(lv, pixels):
    buffer = lv.ffi.from_buffer('const uint8_t[]', pixels)
    source = image_descriptor(lv, buffer, WIDTH, HEIGHT, lv.COLOR_FORMAT.XRGB8888)
    return source, buffer
