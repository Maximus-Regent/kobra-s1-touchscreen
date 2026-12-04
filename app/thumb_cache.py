"""Background PNG decoding with a bounded cache of display-size LVGL sources."""
from collections import OrderedDict
import ctypes as ct
from dataclasses import dataclass
from functools import cached_property
import hashlib
import logging
import mmap
import os
from threading import Lock
import time
from types import SimpleNamespace

from files_thumb_layout import FallbackPaused, HEIGHT, WIDTH, bind_symbol
from pixel_memory import buffer as pixel_buffer
from kms_display import MEMORY_RECOVER_KIB, MEMORY_SHED_KIB, available_kib
from memory_budget import TINT_START_KIB


MIN_AVAILABLE_KIB = 40 * 1024
MAX_SOURCE_BYTES = 4 * 1024 * 1024
RICH_PREVIEW_BYTES = 4 * 1024 * 1024
PREVIEW_RENDER_KIB = 256
VISIBLE_WORK_KIB = 10 * 1024
log = logging.getLogger('ui')


def admit_tint_safe_png(workspace_kib):
    # Leave 52 MiB after decode workspace, above the worker's 49.5 MiB
    # adaptive frame floor (including its zlib workspace).
    return available_kib() >= TINT_START_KIB + workspace_kib


def thumbnail_paths(metadata):
    variants = metadata.get('thumbnail_variants') or [
        (metadata.get(key), metadata.get(f'{key}_w') or 0, metadata.get(f'{key}_h') or 0)
        for key in ('thumb', 'thumb_small')
    ]
    ordered = sorted(variants, key=lambda item: item[1] * item[2], reverse=True)
    return tuple(dict.fromkeys(path for path, w, h in ordered
                               if path and 0 <= w * h * 4 <= MAX_SOURCE_BYTES))


def thumbnail_source(metadata):
    for path in thumbnail_paths(metadata):
        try:
            return path, os.stat(path)
        except (OSError, ValueError):
            continue
    return None


@dataclass(frozen=True)
class PreviewKey:
    path: str
    identity: tuple
    width: int
    height: int
    radius: int
    background: int
    outside: int
    band: int

    @property
    def size(self):
        return self.width * self.height * 4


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
        return self.decode_path(key.path, key.identity, admit=admit, overhead_kib=overhead_kib)

    def decode_path(self, path, identity=None, *, admit=None, overhead_kib=None):
        png = PngImage(version=1)
        with open(path, 'rb') as source:
            file_stat = os.fstat(source.fileno())
            if identity is not None and identity != (file_stat.st_dev, file_stat.st_ino, file_stat.st_size, file_stat.st_mtime_ns):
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
                workspace = ((size * 9 // 4 + 512 * 1024 + 1023) // 1024 if overhead_kib is None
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


def convert(*args, **kwargs):
    from files_thumb_pixels import convert as convert_pixels

    return convert_pixels(*args, **kwargs)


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
    def __init__(self, lv, byte_budget=2 * 1024 * 1024, *, touching=lambda: False, widget_event=None, notify=None,
                 before_publish=lambda _widget: False):
        self.lv = lv
        self.touching = touching
        self.widget_event = widget_event
        self.before_publish = before_publish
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
        trace_path = os.environ.get('KOBRA_THUMB_TRACE')
        self.trace = None
        if trace_path:
            from thumb_trace import ThumbnailTrace

            self.trace = ThumbnailTrace(trace_path)
        self.flash = None
        self._reserve_warned = False
        self._memory_warned = False
        self._publish_warned = False
        self.worker = None
        self._worker_lock = Lock()
        self._plate_active = False
        self.tint_running = lambda: False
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

    @staticmethod
    def _key(path, stat, width, height, radius, background, outside, band):
        identity = stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns
        return PreviewKey(path, identity, width, height, radius, background, outside, band)

    def apply(self, image, path, stat, width, height, *, radius, background, outside, band,
              placeholder, before_publish):
        lv = self.lv
        key = self._key(path, stat, width, height, radius, background, outside, band)
        if (self.decoder is None or key in self.failed or key.size > self.byte_budget
                or lv._lvgl.lv_draw_buf_width_to_stride(width, lv.COLOR_FORMAT.XRGB8888.value) != width * 4):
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
            self._attach(target, entry, placeholder)
        else:
            self.waiting.setdefault(key, {})[target] = placeholder, before_publish
            self.timer.resume()
            self.timer.ready()
        return True

    def prewarm(self, source, width, height, *, radius, background, outside):
        """Queue at most one preview that has no live LVGL user."""
        if self.decoder is None or self.pending is not None or self.waiting:
            return False
        key = self._key(*source, width, height, radius, background, outside, 0)
        if key in self.entries or key in self.failed:
            return False
        if self.bytes + key.size > RICH_PREVIEW_BYTES or not self.can_grow(self.preview_reserve(key)):
            return False
        self.byte_budget = RICH_PREVIEW_BYTES
        self.waiting[key] = {}
        self.timer.resume()
        self.timer.ready()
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

    def _attach(self, target, entry, placeholder):
        self.lv._lvgl.lv_image_set_src(target, entry.source)
        placeholder.add_flag(self.lv.OBJ_FLAG.HIDDEN)
        entry.users += 1

    def _detach(self, target):
        key = self.live.pop(target, None)
        if key in self.entries:
            self.entries[key].users -= 1
        if key in self.waiting:
            targets = self.waiting[key]
            targets.pop(target, None)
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
        return (key.size + 1023) // 1024 + PREVIEW_RENDER_KIB

    def _decode(self, key, speculative=False):
        trace = self.trace
        name = files_cache_name(key)
        if self.flash is not None:
            try:
                cached = self.flash.load(name, key.size)
            except OSError as error:
                log.warning('Could not map thumbnail %s: %s', name, error)
                cached = None
            if cached is not None:
                return cached, False

        def admit(kib):
            return self.growth_idle() and self.can_grow(kib)

        start = time.monotonic_ns() if trace else None
        decoded = self.decoder.decode(key, admit=admit if speculative else None)
        if decoded is None:
            return None
        if trace:
            trace.note('decode', name, start)
            start = time.monotonic_ns()
        if speculative and not admit(self.preview_reserve(key)):
            return None
        pixels = convert(*decoded, width=key.width, height=key.height, radius=key.radius,
                         background=key.background, outside=key.outside, band=key.band, mapped=True,
                         visible=None if speculative else lambda: bool(self.waiting.get(key)))
        if trace and pixels is not None:
            trace.note('scale', name, start)
        return (pixels, True) if pixels is not None else None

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
            except FallbackPaused:
                pass  # The requesting widget was deleted before the fallback completed.
            except Exception as error:
                if not self._publish_warned:
                    self._publish_warned = True
                    log.warning('Cannot cache thumbnail %s at %s (%s %r)', key.path,
                                getattr(error, 'name', None) or 'decode/publish',
                                type(error).__name__, error, exc_info=True)
                for placeholder, before_publish in self.waiting.pop(key, {}).values():
                    before_publish()
                    placeholder.remove_flag(self.lv.OBJ_FLAG.HIDDEN)
                self.failed[key] = None
                if len(self.failed) > 32:
                    self.failed.popitem(last=False)
            finally:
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
        for key in sorted(self.waiting, key=lambda key: not self.waiting[key]):
            speculative = not self.waiting[key]
            if speculative:
                if not self.growth_idle():
                    self.waiting.pop(key, None)
                    continue
                if not self.can_grow(self.preview_reserve(key)):
                    if self.adaptive_growth:
                        self.waiting.pop(key, None)
                    continue
            if self._reserve(key.size, evict=False):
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
        with self._worker_lock:
            if self.worker is None:
                from concurrent.futures import ThreadPoolExecutor

                self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='thumbs',
                                                 initializer=lower_worker_priority)
            future = self.worker.submit(fn, *args)
        if notify is not None:
            future.add_done_callback(lambda _: notify())
        return future

    def validate_plate(self, validate):
        # Called by Moon's metadata thread. Only the shared worker allocates
        # PNG buffers, and the UI can see this work while it's queued or running.
        self._plate_active = True
        try:
            return self._submit(None, lambda: validate(self.decoder)).result()
        finally:
            self._plate_active = False
            if self.notify_growth is not None:
                self.notify_growth()

    def enable_files(self, directory, idle, quiet):
        self.flash = FlashThumbnails(directory, self.trace)
        self.files = FilesThumbnailWindow(directory, idle, self, quiet)

    def decode_active(self):
        files = getattr(self, 'files', None)
        pending = files._pending if files is not None else None
        return self._plate_active or self.pending is not None or (pending is not None and not pending.done())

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

    def _publish(self, key, backing, generated):
        if not self._reserve(key.size):
            return
        lv = self.lv
        pixels = lv.ffi.from_buffer('const uint8_t[]', backing)
        source = image_descriptor(lv, pixels, key.width, key.height, lv.COLOR_FORMAT.XRGB8888)
        entry = SimpleNamespace(pixels=pixels, source=source, users=0)
        self.entries[key] = entry
        self.bytes += key.size
        for target, (placeholder, before_publish) in self.waiting.pop(key).items():
            start = time.monotonic_ns() if self.trace else None
            visible = before_publish()
            self._attach(target, entry, placeholder)
            if self.trace and visible:
                self.trace.publish(files_cache_name(key), start)
        if generated and self.flash is not None and self.files.allow_page_prefetch and self.adaptive_growth:
            self.submit_growth(self._persist_preview, key, backing)

    def _persist_preview(self, key, backing):
        if self.files.allow_page_prefetch and self.can_grow(0):
            self.flash.store(files_cache_name(key), backing)


FILES_PAGE_SIZE = 6
PIXEL_BYTES = WIDTH * HEIGHT * 4
FILES_DISK_LIMIT = 16 * 1024 * 1024
FILES_ADMIT_KIB = MIN_AVAILABLE_KIB
FILES_PAUSE_KIB = 32 * 1024
FILES_EVICT_KIB = 24 * 1024
FILES_MEMORY_CHECK_S = 5.0
THUMBNAIL_CACHE_VERSION = 5
files_log = logging.getLogger('ui.files')


def files_cache_name(key):
    digest = hashlib.blake2s(repr((THUMBNAIL_CACHE_VERSION, key)).encode('utf-8', 'surrogatepass'),
                            digest_size=20).hexdigest()
    return f'v{THUMBNAIL_CACHE_VERSION}-{digest}.xrgb'


def map_pixels(path, size=PIXEL_BYTES):
    with open(path, 'rb') as cache:
        if os.fstat(cache.fileno()).st_size != size:
            return None
        try:
            pixels = mmap.mmap(cache.fileno(), size, access=mmap.ACCESS_READ)
        except OSError:
            pixels = pixel_buffer(size)
            return pixels if cache.readinto(pixels) == size else None
        # mmap alone is lazy: fault pages on the worker instead of in LVGL.
        for offset in range(0, size, mmap.PAGESIZE):
            pixels[offset]
        return pixels


class FlashThumbnails:
    """Shared flash LRU. Only the serial thumbnail worker accesses the index."""
    def __init__(self, directory, trace):
        self.directory = directory
        self.trace = trace
        self._disk = None

    def load(self, name, size):
        start = time.monotonic_ns() if self.trace else None
        try:
            pixels = map_pixels(os.path.join(self.directory, name), size)
        except FileNotFoundError:
            pixels = None
        if self.trace:
            self.trace.note('flash-map', name, start, route='hit' if pixels is not None else 'miss')
        if pixels is not None and self._disk is not None:
            self._disk.pop(name, None)
            self._disk[name] = size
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
                        stem = entry.name[:-5]
                        if len(stem) == 40 and all(c in '0123456789abcdef' for c in stem):
                            # Older bakes used an unversioned digest as the filename.
                            try:
                                os.unlink(entry.path)
                                continue
                            except FileNotFoundError:
                                continue
                        stat = entry.stat(follow_symlinks=False)
                        existing.append((stat.st_mtime_ns, entry.name, stat.st_size))
        except FileNotFoundError:
            pass
        self._disk = {name: size for _, name, size in sorted(existing)}

    def _remove(self, name):
        try:
            os.unlink(os.path.join(self.directory, name))
        except FileNotFoundError:
            pass
        return self._disk.pop(name)

    def trim(self, keep, current):
        self._index_disk()
        for name in self._disk.keys() - keep:
            if not current():
                return
            self._remove(name)

    def store(self, name, pixels):
        start = time.monotonic_ns() if self.trace else None
        temporary = None
        try:
            os.makedirs(self.directory, exist_ok=True)
            self._index_disk()
            self._disk.pop(name, None)
            total = sum(self._disk.values())
            while total + len(pixels) > FILES_DISK_LIMIT:
                total -= self._remove(next(iter(self._disk)))
            from tempfile import NamedTemporaryFile

            with NamedTemporaryFile(dir=self.directory, prefix='.files-write-', delete=False) as output:
                temporary = output.name
                output.write(pixels)
            os.replace(temporary, os.path.join(self.directory, name))
            temporary = None
            self._disk[name] = len(pixels)
        except OSError as error:
            files_log.warning('Could not persist thumbnail %s: %s', name, error)
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass
            if self.trace:
                self.trace.note('flash-store', name, start)


class FilesThumbnailWindow:
    """Flash-backed page window served by the shared thumbnail executor."""

    def __init__(self, directory, idle, cache, quiet):
        self.flash = cache.flash or FlashThumbnails(directory, cache.trace)
        self.idle = idle
        self.quiet = quiet
        self.drawn = None
        self._presented = None
        self._prefetch_at = float('inf')
        self._writes = set()
        self.failures = {}
        self.cache = cache
        self.ready = {}
        self.ready_revision = 0
        self._window = (), 0
        self._window_lock = Lock()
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
        self.trace = cache.trace

    @property
    def allow_read_ahead(self):
        if self.profile_growth is not None:
            return not self._lean and self.profile_growth()
        return not self._lean and self._memory_gate == 'admitted'

    @property
    def allow_page_prefetch(self):
        return not self._lean and not self._memory_pressure

    def visible_entries(self):
        entries, count = self._window
        return entries[:count]

    def page_drawn(self, keys, ready, failures, revision):
        entries = self.visible_entries()
        if (entries and tuple(key for key, _ in entries) == tuple(keys) and
                all(key in ready or source == () or (source is not None and failures.get(key) == source)
                    for key, source in entries)):
            self.drawn = entries, revision

    def presented(self, receipt):
        """Arm work only once the frame containing the settled visible batch is scanned out."""
        with self._window_lock:
            if receipt != (self.visible_entries(), self.ready_revision) or receipt == self._presented:
                return False
            self._presented = receipt
            self._prefetch_at = time.monotonic() + self.quiet
            self._retry_at = min(self._retry_at, self._prefetch_at)
            return True

    def visible_prefetch_ready(self):
        return (self._window[1] and self.allow_page_prefetch and self._memory_gate == 'admitted'
                and time.monotonic() >= self._prefetch_at and self.idle())

    def _can_prefetch(self):
        if self._window[1]:
            return self.visible_prefetch_ready()
        return self.allow_read_ahead and self.idle()

    def rich_window_ready(self):
        entries, count = self._window
        return all(key in self.ready or not source or self._attempts.get(key, (None,))[0] == source
                   for key, source in (entries[:count] if count else entries))

    @property
    def ready_kib(self):
        return len(self.ready) * PIXEL_BYTES // 1024

    def shed_unpinned(self):
        with self._window_lock:
            self._retain_ready({key for key, _ in self.visible_entries()})

    def set_lean(self, enabled, *, shed_now=True):
        """Stop speculation now and shed on the existing Files worker."""
        with self._window_lock:
            if enabled != self._lean:
                self._lean = enabled
                entries, visible = self._window
                self._window = entries, visible
                self._retry_at = 0.0
                if enabled and shed_now:
                    self._retain_ready({key for key, _ in entries[:visible]})

    def _set_ready(self, ready):
        self.ready = ready
        self.ready_revision += 1

    def _retain_ready(self, keys):
        # Caller holds _window_lock. LVGL's individual tile descriptors
        # keep their own exported buffers until replaced or deleted.
        if self.ready.keys() - keys:
            self.ready = {key: pixels for key, pixels in self.ready.items() if key in keys}

    def request(self, sources, visible):
        window = tuple(sources.items()), visible
        with self._window_lock:
            if window != self._window:
                old = self._window
                self._window = window
                if window[0][:visible] != old[0][:old[1]]:
                    self.drawn = self._presented = None
                    self._prefetch_at = float('inf')
                if self.trace is not None and visible and (
                        window[0][:visible] and tuple(sources)[:visible] !=
                        tuple(key for key, _ in old[0][:old[1]])):
                    self.trace.note('page-request', [files_cache_name(key) for key in tuple(sources)[:visible]])
                if self._lean:
                    self._retain_ready({key for key, _ in window[0][:visible]})
                self._retry_at = 0.0
        self.pump()

    def _retry_window(self, window, delay):
        # A worker can finish after request() or set_lean() invalidates its window.
        with self._window_lock:
            if self._window is window:
                now = time.monotonic()
                remaining = self._prefetch_at - now
                if 0 <= remaining < float('inf'):
                    delay = min(delay, remaining)
                self._retry_at = now + delay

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
        monitor = self._window[0] or (not self._lean and self.flash._disk)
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
            if self._window is window and (self._lean or self._memory_pressure):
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
        self._writes.intersection_update(self.ready)
        self.failures = {key: source for key, source in self.failures.items() if wanted.get(key) == source}
        self._attempts = {key: attempt for key, attempt in self._attempts.items() if key in wanted}
        delay = float('inf')

        def current():
            return self._window is window and not self._paused

        def publish(batch, failures):
            with self._window_lock:
                active, count = self._window
                accepted = dict(active[:count] if self._lean or self._memory_pressure else active)
                ready = {key: pixels for key, (source, pixels) in batch.items()
                         if key in accepted and accepted[key] == source}
                failed = {key: source for key, source in failures.items() if accepted.get(key) == source}
                new_failures = {key: source for key, source in failed.items() if self.failures.get(key) != source}
                self.failures = ({key: source for key, source in self.failures.items() if key not in ready}
                                 | new_failures)
                self.ready = self.ready | ready
                on_screen = any(key in ready or key in new_failures for key, _ in active[:count])
                if on_screen:
                    if self.trace:
                        self.trace.note('worker-ready', list(map(files_cache_name, ready)))
                    self.drawn = self._presented = None
                    self._prefetch_at = float('inf')
                    self.ready_revision += 1
            if on_screen and self.cache.notify is not None:
                self.cache.notify()

        def load(group, foreground):
            nonlocal delay
            batch = {}
            failures = {}
            misses = []
            def wanted_now():
                return current() and (foreground or self._can_prefetch() and not self.cache.waiting)

            # A PNG miss must not delay the flash lookup for the rest of the page.
            for key, source in group:
                if not wanted_now():
                    delay = min(delay, .15)
                    break
                if key in self.ready:
                    continue
                previous_source, retry, was_visible = self._attempts.get(key, (None, 0.0, False))
                now = time.monotonic()
                if previous_source == source and now < retry and (was_visible or not foreground):
                    delay = min(delay, retry - now)
                    continue
                try:
                    pixels = self.flash.load(files_cache_name(key), PIXEL_BYTES)
                except OSError as error:
                    self._report_error('flash-map', error, key[0])
                    pixels = None
                if pixels is not None:
                    batch[key] = source, pixels
                else:
                    misses.append((key, source))
            if foreground and batch and misses:
                # Show flash hits while the worker decodes the remaining PNGs.
                publish(batch, failures)
                batch = {}
            for key, source in misses:
                if not wanted_now():
                    delay = min(delay, .15)
                    break

                def wanted_tile():
                    # Another tile's metadata can replace the window while this
                    # PNG is decoding. Keep work for the exact source still on screen.
                    return wanted_now() or (foreground and not self._paused and
                                            (key, source) in self.visible_entries())

                try:
                    pixels, primary = self._decode_tile(source, wanted_tile, foreground, files_cache_name(key))
                except FallbackPaused:
                    delay = min(delay, .15)
                    break
                except Exception as error:
                    self._report_error('tile', error, key[0])
                    pixels = None
                if not wanted_tile():
                    delay = min(delay, .15)
                    break
                if pixels is None:
                    wait = 30 if source else float('inf')
                    self._attempts[key] = source, time.monotonic() + wait, foreground
                    # Speculation can skip unsupported work. On demand we
                    # retry it without exposing an unavailable placeholder.
                    if source and foreground:
                        failures[key] = source
                    delay = min(delay, wait)
                else:
                    batch[key] = source, pixels
                    if primary:
                        self._writes.add(key)
            if foreground or wanted_now():
                publish(batch, failures)
            else:
                delay = min(delay, .15)

        before = self.ready_revision
        load(entries[:visible], True)
        # Even an already quiet display needs a new receipt when visible pixels
        # change. End this pass without starting more work on the worker.
        if self.ready_revision == before and self.allow_page_prefetch:
            if self._can_prefetch():
                if entries[visible:] and self.trace:
                    self.trace.note('prefetch-start', None)
                load(entries[visible:], False)
                for key in tuple(self._writes):
                    if not current() or not self._can_prefetch() or self.cache.waiting:
                        break
                    if self.admit_speculative is not None and not self.admit_speculative(0):
                        break
                    if key in self.ready:
                        self.flash.store(files_cache_name(key), self.ready[key])
                    self._writes.discard(key)
            elif visible and self._prefetch_at != float('inf'):
                if self.idle():
                    delay = min(delay, max(.01, self._prefetch_at - time.monotonic()))
                else:
                    delay = min(delay, self.quiet)
        if self._window is window:
            self._check_memory(visible_keys, window)
            if self._memory_gate == 'critical':
                try:
                    self.flash.trim({files_cache_name(key) for key in visible_keys}, current)
                except OSError as error:
                    files_log.warning('Could not trim Files thumbnail cache: %s', error)
            self._retry_window(window, delay)

    def _decode_tile(self, sources, wanted_now, foreground, name):
        if not sources or self.cache.decoder is None:
            return None, False
        if isinstance(sources, str):
            sources = (sources,)
        if not foreground:
            from files_thumb_pixels import native_scaler

            if native_scaler().scale is None:
                return None, False

        def admit(kib):
            if not wanted_now():
                return False
            if foreground:
                if self.cache.tint_running():
                    return admit_tint_safe_png(kib)
                return available_kib() >= FILES_EVICT_KIB + kib
            return self.admit_speculative is None or self.admit_speculative(kib)

        start = time.monotonic_ns() if self.trace else None
        for index, source in enumerate(sources):
            if not wanted_now():
                raise FallbackPaused
            try:
                decoded = self.cache.decoder.decode_path(source, admit=admit)
                break
            except (OSError, ValueError) as error:
                self._report_error('decode', error, source)
        else:
            return None, False
        if decoded is None:
            raise FallbackPaused
        if self.trace:
            self.trace.note('decode', name, start)
            start = time.monotonic_ns()
        pixels = convert(*decoded, visible=wanted_now if foreground else None,
                         checkpoint=None if foreground else wanted_now, mapped=True)
        if self.trace and pixels is not None:
            self.trace.note('scale', name, start)
        return pixels, index == 0


def files_image_source(lv, pixels):
    buffer = lv.ffi.from_buffer('const uint8_t[]', pixels)
    source = image_descriptor(lv, buffer, WIDTH, HEIGHT, lv.COLOR_FORMAT.XRGB8888)
    return source, buffer
