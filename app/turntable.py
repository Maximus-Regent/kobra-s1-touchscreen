"""Display preconverted turntable frames through the Rinkhals LVGL binding."""
from collections import OrderedDict
import logging
import math
import mmap
import os
import threading
import time


FORMATS = {"argb8888": ("ARGB8888", 4), "xrgb8888": ("XRGB8888", 4),
           "rgb888": ("RGB888", 3), "rgb565": ("RGB565", 2)}


class Turntable:
    """Keep this object alive until the LVGL image is deleted or changes source."""

    def __init__(self, lv, path, width, height, pixel_format="argb8888", *, expected_frames=None):
        color_format, bytes_per_pixel = FORMATS[pixel_format]
        if width <= 0 or height <= 0:
            raise ValueError("Frame dimensions must be positive")
        self.frame_bytes = width * height * bytes_per_pixel
        self.data = self._map_pack(path, expected_frames)
        self.pixels = lv.ffi.from_buffer("const uint8_t[]", self.data)
        self.count = len(self.data) // self.frame_bytes
        # LVGL keeps pointers to source descriptors. Each frame needs its own stable
        # descriptor so set_src can invalidate the image when the pointer changes.
        self.frames = lv.ffi.new("lv_image_dsc_t[]", self.count)
        self.set_src = lv._lvgl.lv_image_set_src  # Rinkhals' Python wrapper accepts paths only.
        self._updates = 0
        for index in range(self.count):
            frame = self.frames[index]
            frame.header.magic = 0x19  # LV_IMAGE_HEADER_MAGIC
            frame.header.cf = getattr(lv.COLOR_FORMAT, color_format).value
            frame.header.w = width
            frame.header.h = height
            frame.header.stride = width * bytes_per_pixel
            frame.data_size = self.frame_bytes
            frame.data = self.pixels + index * self.frame_bytes

    def _map_pack(self, path, expected_frames):
        # Publishers replace the path with a new inode. Existing mappings
        # continue to use the original immutable pack until their last frame.
        with open(path, "rb") as source:
            size = os.fstat(source.fileno()).st_size
            if not size or size % self.frame_bytes:
                raise ValueError(f"Unexpected frame pack size: {size}")
            if expected_frames is not None and size != expected_frames * self.frame_bytes:
                raise ValueError(f"Frame pack should contain {expected_frames} frames")
            return mmap.mmap(source.fileno(), size, access=mmap.ACCESS_READ)

    def show(self, image, index):
        index %= self.count
        self.set_src(image._pointer, self.frames + index)
        if self._updates % 4 == 0:
            self.trim(index)
        self._updates += 1

    def trim(self, index, neighbors=2):
        """Release mapped pages outside the current neighborhood after a refresh.

        Linux can retain them in the reclaimable file cache. Use a separate pack
        for each light state. The normal show() path trims every fourth update.
        """
        if neighbors < 0:
            raise ValueError("Neighbor count must be nonnegative")
        if neighbors * 2 + 1 >= self.count:
            return
        page = mmap.PAGESIZE
        index %= self.count
        first = (index - neighbors) % self.count
        last = (index + neighbors) % self.count
        if first <= last:
            ranges = ((0, first), (last + 1, self.count))
        else:
            ranges = ((last + 1, first),)
        for start, end in ranges:
            offset = (start * self.frame_bytes + page - 1) // page * page
            limit = end * self.frame_bytes // page * page
            if offset < limit:
                self.data.madvise(mmap.MADV_DONTNEED, offset, limit - offset)


# Bounds for a native-size panel asset and a complete revolution down to 1 degree.
MAX_WIDTH, MAX_HEIGHT, MAX_FRAMES = 800, 480, 360


def pack_geometry(manifest):
    width, height, count = (manifest[key] for key in ('width', 'height', 'frame_count'))
    step = float(manifest['step_deg'])
    if (not all(type(value) is int for value in (width, height, count)) or
            not (0 < width <= MAX_WIDTH and 0 < height <= MAX_HEIGHT and 2 <= count <= MAX_FRAMES) or
            not math.isclose(count * step, 360, abs_tol=.5)):
        raise ValueError('invalid turntable dimensions or angle interval')
    return width, height, count, step


class FrameQueue:
    """Decode the latest requested frame first, then spend spare time on its neighbours.

    The renderer owns the displayed entry. The worker owns its scratch space,
    and only swaps references while holding the condition lock.
    """

    def __init__(self, decode, max_bytes):
        self.decode = decode
        self.max_bytes = max_bytes
        self.changed = threading.Condition()
        self.cache = OrderedDict()
        self.cache_bytes = 0
        self.wanted = ()
        self.attempted = set()
        self.demand = self.ready = None
        self.generation = 0
        self.thread = None
        self.closed = False
        self.failure = None
        self.reading = False
        self.retry_at = 0.0

    def request(self, key, shown, neighbours, between):
        with self.changed:
            if self.failure is not None:
                return None
            result = self.cache.get(key) if key != shown else None
            if result is not None:
                self.cache.move_to_end(key)
            elif key != shown and self.ready is not None:
                ready_key, ready = self.ready
                if ready_key == key or (ready.error is None and ready_key[1:] == key[1:]
                                        and between(ready_key[0])):
                    result = ready
            if result is not None:
                if self.ready is not None and self.ready[1] is result:
                    self.ready = None
                shown = result.key
            if time.perf_counter() < self.retry_at:
                neighbours = ()
            wanted = tuple(candidate for candidate in dict.fromkeys((key, *neighbours)) if candidate != shown)
            demand = key if key != shown else None
            self.attempted.intersection_update(neighbours)
            if self.wanted != wanted or self.demand != demand:
                self.wanted, self.demand = wanted, demand
                self.changed.notify()
            if wanted and self.thread is None:
                self.thread = threading.Thread(target=self._run, name='hero-decode', daemon=True)
                try:
                    self.thread.start()
                except RuntimeError as exc:
                    self.failure = exc.with_traceback(None)
                    logging.exception('Could not start the Home decode thread')
            return result

    def read_contact(self, key):
        """Read one contact pose on the render thread using the same workspace."""
        with self.changed:
            cached = self.cache.get(key)
            if cached is not None:
                self.cache.move_to_end(key)
                return cached
            if (self.reading or self.wanted or self.failure is not None or
                    time.perf_counter() < self.retry_at):
                return None
            self.reading = True
        try:
            return self.decode(key)
        except MemoryError:
            self.shed(retry_after=.25)
            return None
        except Exception as exc:
            with self.changed:
                self.failure = exc.with_traceback(None)
            logging.exception('Home scrub frame read failed')
            return None
        finally:
            with self.changed:
                self.reading = False
                self.changed.notify()

    def shed(self, *, retry_after=0):
        with self.changed:
            if retry_after:
                self.retry_at = time.perf_counter() + retry_after
            demand = (self.demand,) if self.demand is not None else ()
            if self.wanted != demand or self.cache:
                self.generation += 1
                self.wanted = demand
            self.attempted.clear()
            if self.ready is not None and self.ready[0] != self.demand:
                self.ready = None
            self.cache.clear()
            self.cache_bytes = 0
            self.changed.notify()

    def cancel(self, *, close=False):
        with self.changed:
            self.generation += 1
            self.wanted = ()
            self.attempted.clear()
            self.demand = self.ready = None
            if close:
                self.closed = True
                self.cache.clear()
                self.cache_bytes = 0
            self.changed.notify()

    def _run(self):
        try:
            self._decode_loop()
        except Exception as exc:
            logging.exception('Home decode thread failed')
            with self.changed:
                self.failure = exc.with_traceback(None)
                self.reading = False

    def _decode_loop(self):
        try:
            os.setpriority(os.PRIO_PROCESS, 0, 10)
        except OSError:
            pass
        while True:
            with self.changed:
                while not self.closed:
                    key = next((candidate for candidate in self.wanted if candidate not in self.cache
                                and (candidate == self.demand or candidate not in self.attempted)
                                and (self.ready is None or candidate != self.ready[0])), None)
                    if key is not None and not self.reading:
                        break
                    self.changed.wait()
                if self.closed:
                    return
                remaining = self.retry_at - time.perf_counter()
                if remaining > 0:
                    self.changed.wait(remaining)
                    continue
                generation = self.generation
                self.reading = True
                urgent = key == self.demand
                if not urgent:
                    self.attempted.add(key)
            try:
                result = self.decode(key)
            except MemoryError:
                self.shed(retry_after=.25)
                result = None
            with self.changed:
                self.reading = False
                if (result is not None and self.generation == generation and self.wanted and
                        self.wanted[0][1:] == key[1:]):
                    if urgent or key == self.demand:
                        self.ready = key, result
                    if (self.wanted != (self.demand,) and key in self.wanted and
                            result.error is None and result.size <= self.max_bytes):
                        while self.cache_bytes + result.size > self.max_bytes or len(self.cache) >= 4:
                            _, evicted = self.cache.popitem(last=False)
                            self.cache_bytes -= evicted.size
                        self.cache[key] = result
                        self.cache_bytes += result.size
            # Do not keep a reference to an evicted frame while waiting on the condition.
            result = None
