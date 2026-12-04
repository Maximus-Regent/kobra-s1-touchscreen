"""Bounded-memory LVGL turntable for the Kobra Home screen."""
from collections import deque
from dataclasses import dataclass
from errno import ENOMEM
from functools import cached_property, lru_cache
import json
import logging
import math
import os
from pathlib import Path
from threading import Lock, Thread
import time
from weakref import finalize
import zlib
from pixel_memory import buffer as pixel_buffer, fill, inflate

import lvgl as lv
import hero_codec
from hero_layers import OverlayPack, PACK_NAME
from hero_layout import BOOT_FRAME_PERIOD, HOME_HERO_RECT
from filament_color import dark_tube
from turntable import FrameQueue, pack_geometry
from ui_motion import FRAME_MS, FLICK, FLICK_SAMPLE_MS, FLICK_STALE_MS, SETTLE, ease_in_out

log = logging.getLogger(__name__)
NATIVE_TINT = Path(__file__).with_name('hero_tint_worker')
LAYERS = ('patch', 'mask')
DISPLAY_TEXTURE = [200, 120]
DECODE_CACHE_BYTES = 3 * 1024 * 1024
FRAME_ERRORS = (OSError, ValueError, zlib.error)
DRAG_SLOP = 8
DECODE_POLL_MS = FRAME_MS // 2
DEGREES_PER_PIXEL = 5 / 7
FRICTION = 9.0
MIN_COAST_SPEED = 32.0  # degrees per second
MAX_COAST_SPEED = 1100.0
RETURN_DELAY = 6.0
BOOT_RETURN_DELAY = .3
INTRO_SECONDS = 4.2
REVEAL_SECONDS = 2.0
INTRO_WAIT = 1.5
QUIET_REFRESH = .033
WAKE_SECONDS = 1.1
_, flick_ease = FLICK
SETTLE_SECONDS, settle_ease = SETTLE
VELOCITY_WINDOW = FLICK_SAMPLE_MS / 1000


def loaded_filament_color(mmu, parse_hex):
    from moon import loaded_gate

    mmu = mmu or {}
    gate = loaded_gate(mmu)
    colors = mmu.get('gate_color') or ()
    if gate is None or gate >= len(colors):
        return None
    raw = colors[gate]
    if not isinstance(raw, str) or len(raw.lstrip('#')) not in (6, 8):
        return None
    color = parse_hex(raw)
    return color if color is not None and 0 <= color <= 0xffffff else None


class _Assets:
    def __init__(self, root):
        self.root = root
        manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
        self.width, self.height, self.count, self.step = pack_geometry(manifest)
        fmt = manifest['format'].lower()
        if fmt not in hero_codec.BASE_EXT:
            raise ValueError(f'unsupported frame format {fmt}')
        self.codec = hero_codec.BASE_EXT[fmt]
        self.compressed = self.codec != 'raw'
        self.size = self.width * self.height * 4
        self.frame_cf = lv.COLOR_FORMAT.XRGB8888
        self.has_layers = [False] * len(LAYERS)
        self.tint_result = None
        screen = manifest.get('display')
        has_screen = (isinstance(screen, dict) and screen.get('texture') == DISPLAY_TEXTURE
                      and screen.get('blend') == 'additive' and screen.get('uv_bits') == 8)
        self.has_display = has_screen
        display_limit = max(128 * 128, self.width * self.height // 8)
        stats = {}
        packed = 'pack_id' in manifest
        self.pack_id = manifest.get('pack_id')
        root_dir = str(root)

        def file(name, packed_size, expected=None):
            if not name or name.startswith('/') or '\\' in name or '..' in name.split('/'):
                raise ValueError(f'invalid asset path {name}')
            path = os.path.join(root_dir, name)
            size = packed_size
            if not packed:
                attrs = os.stat(path)
                size = attrs.st_size
                stats[name] = (size, attrs.st_mtime_ns)
            if type(size) is not int or size <= 0 or (expected is not None and size != expected):
                raise ValueError(f'invalid asset size for {name}')
            return path, size

        def display_layer(entry):
            gain, uv = entry['gain'], entry['uv']
            rect = tuple(gain[key] for key in ('x', 'y', 'w', 'h'))
            x, y, w, h = rect
            if (not all(type(value) is int for value in rect) or
                    not (0 <= x < x + w <= self.width and 0 <= y < y + h <= self.height)
                    or w * h > display_limit or tuple(uv[key] for key in ('x', 'y', 'w', 'h')) != rect):
                raise ValueError('invalid display bounds')
            files = []
            for layer, bpp in ((gain, 1), (uv, 2)):
                path, size = file(layer['file'], layer.get('bytes'))
                expected = w * h * bpp
                if size > expected + 4096:
                    raise ValueError('oversized display payload')
                compressed = path.endswith(('.z', '.zlib')) or size != expected
                files.append((path, size, compressed))
            return rect, files

        rows = sorted(manifest['frames'], key=lambda row: row['index'])
        if [row['index'] for row in rows] != list(range(self.count)):
            raise ValueError('frame indices must be contiguous')
        if any('spool_masks' in row or 'empty_patches' in row for row in rows):
            raise ValueError('Home requires the printer-only asset pack')
        for row in rows:
            for layers in row.get('filament', {}).values():
                for i, layer in enumerate(LAYERS):
                    self.has_layers[i] |= layers.get(layer) is not None

        @lru_cache(maxsize=None)
        def frame(n):
            row = rows[n]
            base = []
            filament = []
            encoded_size = 0
            for variant in ('light_off', 'light_on'):
                path, size = file(row.get(variant, f'{variant}/f{n:03d}.{self.codec}'),
                                  row.get('bytes', {}).get(variant),
                                  None if self.compressed else self.size)
                if self.compressed:
                    if size > hero_codec.encoded_limit(self.size, self.codec):
                        raise ValueError(f'oversized compressed frame {path}')
                    encoded_size = max(encoded_size, size)
                base.append((path, size))
                refs = row.get('filament', {}).get(variant, {})
                layers = []
                for i, layer in enumerate(LAYERS):
                    rect = refs.get(layer)
                    if rect is None:
                        layers.append(None)
                        continue
                    x, y, w, h = (rect[k] for k in ('x', 'y', 'w', 'h'))
                    if not (0 <= x < x + w <= self.width and 0 <= y < y + h <= self.height):
                        raise ValueError(f'invalid filament {layer} bounds for frame {n}, {variant}')
                    path, size = file(rect['file'], rect.get('bytes'))
                    if size > w * h * (1 if layer == 'mask' else 4) + 4096:
                        raise ValueError(f'oversized compressed filament {layer} {path}')
                    encoded_size = max(encoded_size, size)
                    layers.append((path, x, y, w, h, size))
                filament.append(layers)
            checksums = tuple(hero_codec.frame_crc(row, variant, self.codec)
                              for variant in ('light_off', 'light_on'))
            entries = [None, None]
            if has_screen:
                entries = []
                for variant in ('light_off', 'light_on'):
                    try:
                        entry = (row.get('display') or {}).get(variant)
                        layer = display_layer(entry) if entry else None
                        if layer is not None:
                            for _, size, compressed in layer[1]:
                                if compressed:
                                    encoded_size = max(encoded_size, size)
                        entries.append(layer)
                    except (OSError, TypeError, ValueError, KeyError, AttributeError) as exc:
                        log.warning('Home display frame %d %s unavailable: %s', n, variant, exc)
                        entries.append(None)
            return base, filament, checksums, entries, encoded_size

        self.frame = frame
        frame(0)

        def prepare_tint():
            # Finish validating the pack away from the renderer. The receipt and
            # an early scrub can still load any individual frame immediately.
            try:
                os.setpriority(os.PRIO_PROCESS, 0, 19)
            except OSError:
                pass
            try:
                import hero_tint
                import rich_tints
                import subprocess  # Warm the optional tint-worker launch.
                frames = tuple(frame(n) for n in range(self.count))
                identity = hero_tint.asset_key(manifest, stats.copy())
            except (ImportError, OSError, ValueError, TypeError, KeyError, AttributeError, MemoryError) as exc:
                log.warning('Home tint unavailable: %s', exc)
                result = None, None
            else:
                # Drop the raw JSON and parsing state after all rows are available.
                self.frame = frames.__getitem__
                result = hero_tint, identity
            self.prepare_tint = None
            self.tint_result = result

        self.prepare_tint = prepare_tint

    @property
    def identity(self):
        result = self.tint_result
        return result[1] if result is not None else None

    @property
    def tint(self):
        result = self.tint_result
        return result[0] if result is not None else None

    @cached_property
    def frames(self):
        return [self.frame(n)[:2] for n in range(self.count)]

    @cached_property
    def display_layers(self):
        if self.has_display:
            return [self.frame(n)[3] for n in range(self.count)]

def _read_into(path, view, size):
    with open(path, 'rb', buffering=0) as source:
        if source.readinto(view[:size]) != size or source.read(1):
            raise ValueError(f'asset length changed: {path}')


class _Pixels:
    def __init__(self, size, *, data=None):
        self.data = data if data is not None else pixel_buffer(size) if size >= 64 * 1024 else bytearray(size)
        self.view = memoryview(self.data)
        self.pointer = lv.ffi.from_buffer('uint8_t[]', self.data)

    def load(self, path, size, inflater=None, *, payload=None):
        target = inflater.encoded if inflater is not None else self.view
        if payload is None:
            _read_into(path, target, size)
        else:
            target[:size] = payload
        if inflater is not None:
            inflater.decode(size, self)

    def load_alpha(self, path, size, width, height, inflater, alpha, dark_color, *, payload=None):
        if payload is None:
            _read_into(path, inflater.encoded, size)
        else:
            inflater.encoded[:size] = payload
        inflater.decode(size, alpha, width * height)
        codec = hero_codec.library()
        if codec is not None:
            codec.kobra_expand_mask(int(lv.ffi.cast('uintptr_t', self.pointer)),
                                    int(lv.ffi.cast('uintptr_t', alpha.pointer)), width, height,
                                    dark_color if dark_color is not None else -1)
            return
        fill(self.view, b'\xff')
        self.view[3::4] = alpha.view[:width * height]
        if dark_color is not None:
            self.add_tube_rim(alpha.view, width, height, dark_color)

    def add_tube_rim(self, alpha, width, height, color):
        # Keep the dark core, and light one neighbouring pixel around it.
        # The mask rectangle already has transparent padding for this rim.
        count = width * height
        core = bytes((color & 255, (color >> 8) & 255, color >> 16))
        self.view[0:count * 4:4] = core[0:1] * count
        self.view[1:count * 4:4] = core[1:2] * count
        self.view[2:count * 4:4] = core[2:3] * count
        rim = b'\xd6\xbf\xac\x50'
        for y in range(1, height - 1):
            for x in range(1, width - 1):
                i = y * width + x
                if alpha[i] < 40 and (alpha[i - 1] >= 40 or alpha[i + 1] >= 40 or
                                     alpha[i - width] >= 40 or alpha[i + width] >= 40):
                    self.view[i * 4:i * 4 + 4] = rim

class _ImageSource:
    def __init__(self, cf):
        self.dsc = lv.ffi.new('lv_image_dsc_t *')
        self.dsc.header.magic = 0x19  # LV_IMAGE_HEADER_MAGIC
        self.dsc.header.cf = cf.value

    def show(self, image, pixels, width, height):
        if lv.image_cache_is_enabled():
            lv._lvgl.lv_image_cache_drop(self.dsc)
        self.dsc.header.w = width
        self.dsc.header.h = height
        self.dsc.header.stride = width * 4
        self.dsc.data_size = width * height * 4
        self.dsc.data = pixels.pointer
        # The binding's set_src wrapper only accepts file paths.
        lv._lvgl.lv_image_set_src(image._pointer, self.dsc)


class _FrameStorage:
    """Keep one spare base mapping for reuse."""

    def __init__(self):
        self.lock = Lock()
        self.epoch = 0
        self.spare = None

    @property
    def bytes(self):
        with self.lock:
            return len(self.spare) if self.spare is not None else 0

    def shed(self):
        with self.lock:
            self.epoch += 1
            self.spare = None

    def borrow(self, size, epoch):
        if epoch is None or size < 64 * 1024:
            return _Pixels(size)
        with self.lock:
            if epoch == self.epoch:
                data, self.spare = self.spare, None
            else:
                data = None
        pixels = _Pixels(size, data=data)
        # The renderer, cache and worker can all hold a frame. Recycle its base
        # only when the last Python owner of the pixel buffer lets go.
        finalize(pixels, self.recycle, pixels.data, epoch)
        return pixels

    def recycle(self, data, epoch):
        with self.lock:
            if epoch == self.epoch and self.spare is None:
                self.spare = data


class _Inflater:
    def __init__(self, capacity):
        self.encoded = memoryview(pixel_buffer(capacity))
        self.native = None
        try:
            import ctypes as c

            self.address = c.addressof(c.c_uint8.from_buffer(self.encoded))
            z = c.CDLL('libz.so.1').uncompress2
            z.argtypes = [c.c_void_p, c.POINTER(c.c_ulong), c.c_void_p, c.POINTER(c.c_ulong)]
            z.restype = c.c_int
            self.in_size, self.out_size = c.c_ulong(), c.c_ulong()
            self.in_length, self.out_length = c.byref(self.in_size), c.byref(self.out_size)
            self.native = z
        except (ImportError, OSError, AttributeError):
            pass

    def load_cache(self, path, dest):
        # The worker publishes by rename, so this open sees either a complete file or misses.
        with open(path, 'rb', buffering=0) as source:
            size = source.readinto(self.encoded)
            if not size or source.read(1):
                raise ValueError('invalid baked tint length')
        self.decode(size, dest)

    def load_lz4(self, path, dest, size=None, checksum=None):
        if size is None:
            # Baked tint stores its CRC in a four-byte footer.
            with open(path, 'rb', buffering=0) as source:
                count = source.readinto(self.encoded)
                if count <= 4 or source.read(1):
                    raise ValueError(f'invalid LZ4 frame length: {path}')
            size = count - 4
            checksum = int.from_bytes(self.encoded[size:count], 'little')
        else:
            _read_into(path, self.encoded, size)
        hero_codec.verify_crc(self.encoded[:size], checksum)
        target = int(lv.ffi.cast('uintptr_t', dest.pointer))
        hero_codec.decode(self.address, size, target, len(dest.data))

    def decode(self, size, dest, expected=None):
        capacity = len(dest.data) if expected is None else expected
        if self.native is not None:
            self.in_size.value, self.out_size.value = size, capacity
            address = int(lv.ffi.cast('uintptr_t', dest.pointer))
            status = self.native(address, self.out_length, self.address, self.in_length)
            if status == -4:  # Z_MEM_ERROR
                raise MemoryError('zlib could not allocate workspace')
            if status or self.out_size.value != capacity or self.in_size.value != size:
                raise ValueError('invalid compressed frame')
        else:
            chunks = (self.encoded[start:min(start + 32768, size)] for start in range(0, size, 32768))
            inflate(chunks, dest.view[:capacity])


@dataclass
class _Frame:
    key: tuple
    size: int = 0
    base: object = None
    layers: tuple = ()
    display: object = None
    baked: bool = False
    error: Exception = None


class _FrameReader:
    """Read one frame and its overlays without touching any LVGL object."""

    def __init__(self, assets, can_cache=lambda: False):
        self.assets = assets
        self.can_cache = can_cache
        self.storage = _FrameStorage()
        self.inflater = None

    @cached_property
    def overlay_pack(self):
        a = self.assets
        if a.pack_id is None:
            return None
        try:
            source = (a.root / PACK_NAME).open('rb', buffering=0)
            try:
                return OverlayPack(source, a.pack_id, a.count)
            except BaseException:
                source.close()
                raise
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:
            if isinstance(exc, OSError) and exc.errno == ENOMEM:
                raise
            log.warning('Home overlay pack unavailable: %s', exc)
            return None

    def boot_base(self, index):
        a = self.assets
        base = _Pixels(a.size)
        bases, _, checksums, _, _ = a.frame(index)
        path, size = bases[False]
        inflater = _Inflater(size) if a.compressed else None
        if a.codec == 'lz4':
            inflater.load_lz4(path, base, size, checksums[False])
        else:
            base.load(path, size, inflater)
        return base

    def __call__(self, key):
        a = self.assets
        epoch = self.storage.epoch
        if not self.can_cache():
            epoch = None
        try:
            record = a.frame(key[0])
            baked_size = (hero_codec.encoded_limit(a.size, a.codec) + (4 if a.codec == 'lz4' else 0)
                          if key[3] is not None else 0)
            capacity = max(record[-1], baked_size)
            if capacity and (self.inflater is None or len(self.inflater.encoded) < capacity):
                self.inflater = _Inflater(capacity)
            return self._read(key, a, self.inflater, epoch, record)
        except (MemoryError, OSError) as exc:
            if isinstance(exc, MemoryError) or exc.errno == ENOMEM:
                self.inflater = None
                self.storage.shed()
                raise MemoryError('hero pixel allocation failed') from None
            return _Frame(key, error=exc.with_traceback(None))
        except (ValueError, TypeError, KeyError, AttributeError, zlib.error) as exc:
            # Do not retain pixel allocations through an exception traceback.
            return _Frame(key, error=exc.with_traceback(None))

    def _read(self, key, a, inflater, epoch, record):
        index, light, color, cache = key
        base = self.storage.borrow(a.size, epoch)
        bases, filament, checksums, display_layers, _ = record
        baked = False
        if cache is not None:
            path = cache / ('light_on' if light else 'light_off') / f'f{index:03d}.{a.codec}'
            try:
                if a.codec == 'lz4':
                    inflater.load_lz4(path, base)
                else:
                    inflater.load_cache(path, base)
                baked = True
            except FRAME_ERRORS as exc:
                if isinstance(exc, OSError) and exc.errno == ENOMEM:
                    raise
                # A missing or damaged on-flash cache falls back to live tint.
        layers = []
        used = a.size
        if not baked:
            path, size = bases[light]
            if a.codec == 'lz4':
                inflater.load_lz4(path, base, size, checksums[light])
            else:
                base.load(path, size, inflater if a.compressed else None)
        patch, mask = filament[light]
        display_entry = display_layers[light]
        payloads = (None, None, None, None)
        live_filament = not baked and (patch is not None or (mask is not None and color is not None))
        if display_entry is not None or live_filament:
            if (pack := self.overlay_pack) is not None:
                gain_size, uv_size = (file[1] for file in display_entry[1]) if display_entry else (0, 0)
                sizes = (patch[-1] if patch is not None else 0,
                         mask[-1] if mask is not None else 0, gain_size, uv_size)
                try:
                    payloads = pack.read(index, light, sizes)
                except (OSError, ValueError) as exc:
                    if isinstance(exc, OSError) and exc.errno == ENOMEM:
                        raise
                    log.warning('Home overlay record %d unavailable: %s', index, exc)
        if not baked:
            for i, entry in enumerate((patch, mask if color is not None else None)):
                if entry is None:
                    continue
                path, x, y, w, h, size = entry
                pixels = _Pixels(w * h * 4)
                if i == 1:
                    pixels.load_alpha(path, size, w, h, inflater, _Pixels(w * h),
                                      color if dark_tube(color) else None, payload=payloads[i])
                else:
                    pixels.load(path, size, inflater, payload=payloads[i])
                    if color is None:
                        # Keep the strand patch's coverage and darken the empty tube.
                        for channel, value in enumerate(b'\x20\x1b\x16'):
                            pixels.view[channel::4] = bytes((value,)) * (w * h)
                layers.append((i, (x, y, w, h), pixels))
                used += w * h * 4
        display = None
        if display_entry is not None:
            rect, files = display_entry
            count = rect[2] * rect[3]
            try:
                gain, uv = _Pixels(count), _Pixels(count * 2)
                for pixels, (path, size, compressed), payload in zip((gain, uv), files, payloads[2:]):
                    pixels.load(path, size, inflater if compressed else None, payload=payload)
                display = rect, gain, uv
                used += count * 3
            except FRAME_ERRORS as exc:
                if isinstance(exc, OSError) and exc.errno == ENOMEM:
                    raise
                log.warning('Home display frame %d unavailable: %s', index, exc)
        return _Frame(key, used, base, tuple(layers), display, baked)


class Hero3D:
    def __init__(self, app_dir, display, touch, light, can_animate, guard, cache_dir=None, is_printing=None,
                 *, widget_event, delete_widgets, lean=lambda: False, can_cache=lambda: True):
        self.ok = False
        self.display = display
        self.widget_event = widget_event
        self.delete_widgets = delete_widgets
        self.touch = touch
        self.light = light
        self.can_animate = can_animate
        self.lean = lean
        self.can_cache = can_cache
        self.guard = guard
        self.is_printing = is_printing or (lambda: not self.can_animate())
        self.cache_dir = Path(cache_dir or (Path(os.environ.get('KOBRA_CACHE') or Path(app_dir) / 'cache') / 'hero'))
        self.cache_worker = None
        self.tint_preparing = False
        self.worker_sig = None
        self.worker_stopping = False
        self.worker_retry = 0.0
        self.cache_sig = self.cache_identity = None
        self.cache_path = None
        self.from_cache = False
        self.image = None
        self.overlays = []
        self.display_status = None
        self.on_display_visibility = None
        self._display_image = self._display_buffers = self._display_key = None
        self._display_unavailable = False
        self.position = 0.0             # fractional frame index, equivalent to angle / step_deg
        self.frame = 0
        self.variant = False
        self.bank = 0
        self.shown = self.frames = None
        self._reader = None
        self.direction = 0
        self.lookahead = 1
        self.motion = None
        self.timer = None
        mode = os.environ.get('KOBRA_HERO_INTRO')
        self.intro_mode = mode if mode in ('spin', 'reveal') else None
        self.intro_pending = 'intro' if self.intro_mode is not None else None
        self.intro_deadline = None
        self.intro_quiet = 0
        self.next_quiet_refresh = 0.0
        self.intro_online = False
        self.boot_frozen = False
        self._boot_return = False
        self._boot_needs_live_frame = False
        self.return_due = 0.0
        self.pressed = False
        self.scrubbing = False
        self.origin = 0.0
        self.press_x = 0
        self.samples = deque(maxlen=12)
        self.color = None
        # The touch coordinate buffer follows the hero's lifetime.
        self.point = lv.ffi.new('lv_point_t *')
        try:
            root = Path(os.environ.get('KOBRA_HERO_DIR', str(Path(app_dir) / 'hero' / 'kobra_printer')))
            self.assets = a = _Assets(root)
            self.sources = [
                (_ImageSource(a.frame_cf), *(_ImageSource(lv.COLOR_FORMAT.ARGB8888) if present else None
                                            for present in a.has_layers))
                for _ in range(2)
            ]
            self.ok = True
        except (OSError, ValueError, TypeError, KeyError, zlib.error, AttributeError) as exc:
            log.warning('Home hero disabled: %s', exc)

    @property
    def phase(self):
        return 'drag' if self.pressed else self.motion[0] if self.motion else 'idle'

    @property
    def tracking(self):
        return self.pressed and self.touch.get_state() == lv.INDEV_STATE.PRESSED.value

    def _fail(self, exc):
        if self.ok:
            log.warning('Home hero disabled: %s', exc)
        self.ok = False
        self._stop_worker()
        self.suspend()

    def set_color(self, color):
        if self._set_color(color) and self.image is not None:
            self._present()

    def _set_color(self, color):
        if not self.ok or (color == self.color and self.cache_identity == self.assets.identity):
            return False
        self.color = color
        dark = dark_tube(color)
        self.cache_sig = f'{color:06x}' if color is not None and not dark else None
        self._locate_cache()
        return True

    def _locate_cache(self):
        self.cache_path = None
        if not self.ok:
            return
        self.cache_identity = self.assets.identity
        if not self.cache_sig or not self.cache_identity or not self.assets.compressed:
            return
        from rich_tints import rich_source

        paths = [self.cache_dir / self.cache_sig]
        if os.environ.get('KOBRA_ADAPTIVE_RAM') != '0':
            paths.insert(0, rich_source(self.cache_dir, self.cache_sig))
        for path in paths:
            try:
                if (path / 'source').read_text().strip() == self.assets.identity:
                    self.cache_path = path
                    return
            except OSError:
                pass

    def _stop_worker(self, reap=False):
        worker = self.cache_worker
        if worker is not None and not self.worker_stopping:
            self.worker_stopping = True
            try:
                worker.terminate()
            except ProcessLookupError:
                pass
        if reap and worker is not None:
            import subprocess

            # Teardown: poll_tint() won't run again, so collect the exit status here.
            try:
                worker.wait(timeout=.2)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait()
            self.cache_worker = None

    def stop_tint(self):
        if self.cache_worker is not None and self.cache_worker.poll() is not None:
            self.cache_worker = None
        self._stop_worker()

    def poll_tint(self, color):
        """Poll the one background worker from the app's existing update timer."""
        if self.is_printing():
            self.stop_tint()
            return
        if not self.ok:
            if self.cache_worker is not None and self.cache_worker.poll() is not None:
                self.cache_worker = None
            return
        self.set_color(color)
        if not self.pressed and not self.motion and not self.intro_pending:
            self.prepare_tint()
        if not self.assets.identity or not self.assets.compressed:
            return
        tint = self.assets.tint
        if self.cache_path is None:
            self._locate_cache()
        complete = self.cache_path is not None and (self.cache_path / 'complete').is_file()
        if self.cache_worker is None and complete:
            return
        can_work = (self.cache_sig is not None and not self.is_printing()
                    and os.environ.get('KOBRA_HERO_TINT_WORKER', '1') != '0')
        if self.cache_worker is not None:
            status = self.cache_worker.poll()
            if status is None:
                if not self._tint_memory(tint.RUN_MIN_AVAILABLE_KIB):
                    self.worker_retry = time.monotonic() + 30
                    self._stop_worker()
                elif not can_work or self.worker_sig != self.cache_sig:
                    self._stop_worker()
                return
            self.cache_worker = None
            if status and not self.worker_stopping:
                log.warning('Hero tint worker exited with status %d', status)
                self.worker_retry = time.monotonic() + 10
        if not can_work or complete or time.monotonic() < self.worker_retry or not os.access(NATIVE_TINT, os.X_OK):
            return
        if not self._tint_memory(tint.MIN_AVAILABLE_KIB):
            return
        import subprocess
        from tempfile import TemporaryFile
        from shutil import disk_usage
        from rich_tints import MIN_FREE_BYTES

        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            if disk_usage(self.cache_dir).free < MIN_FREE_BYTES:
                self.worker_retry = time.monotonic() + 30
                return
            with TemporaryFile() as plan:
                tint.worker_plan(self.assets, plan)
                if not self._tint_memory(tint.MIN_AVAILABLE_KIB):
                    return
                self.cache_worker = subprocess.Popen(
                    tint.worker_command(NATIVE_TINT, self.assets, self.cache_dir, self.cache_sig, os.getpid()),
                    stdin=plan, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            self.worker_sig = self.cache_sig
            self.worker_stopping = False
        except OSError as exc:
            log.warning('Could not start hero tint worker: %s', exc)
            self.worker_retry = time.monotonic() + 10

    def _tint_memory(self, threshold):
        try:
            return self.assets.tint.available_kib() >= threshold
        except OSError:
            return False

    def prepare_tint(self):
        if self.ok and self.assets.compressed and not self.tint_preparing:
            self.tint_preparing = True
            try:
                Thread(target=self.assets.prepare_tint, name='hero-assets', daemon=True).start()
            except RuntimeError:
                self.assets.prepare_tint = None
                self.assets.tint_result = None, None
                log.exception('Could not prepare Home tint')

    def adopt_boot_frame(self, receipt):
        """Keep the outgoing light-off frame verbatim until BootReveal releases it."""
        if not self.ok or receipt is None:
            return False
        index = receipt.index
        assets = self.assets
        if (type(index) is not int or not 0 <= index < assets.count
                or (assets.width, assets.height) != HOME_HERO_RECT[2:]):
            return False
        import hashlib

        try:
            shown = self.shown
            if shown is not None and shown.key[:2] == (index, False) and not shown.baked:
                base = shown.base
            else:
                base = _FrameReader(assets).boot_base(index)
        except (*FRAME_ERRORS, TypeError, KeyError, AttributeError, MemoryError):
            return False
        if hashlib.sha256(base.view).hexdigest() != receipt.digest:
            return False
        decoded = _Frame((index, False, None, None), assets.size, base)
        self.suspend()
        self.frame, self.variant = index, False
        self.shown = decoded
        self.position = float(index)
        self.boot_frozen = True
        self._boot_needs_live_frame = True
        self.intro_pending = None
        self.from_cache = False
        if self.image is not None:
            self._publish(decoded)
        if self.on_display_visibility is not None:
            self.on_display_visibility(False)
        return True

    def release_boot_frame(self, resume=False):
        if not self.boot_frozen:
            return
        self.boot_frozen = False
        self._prepare_display()
        self._boot_return = False
        self.position = float(self.frame)
        self.return_due = time.monotonic() + RETURN_DELAY
        if self.on_display_visibility is not None:
            self.on_display_visibility(self.shows_display_status)
        if resume and self.image is not None and self.can_animate():
            self._animate('boot', self.position + 3, BOOT_FRAME_PERIOD)
        else:
            self._present()

    def attach_home(self, root):
        return self.attach(root, *HOME_HERO_RECT[:2])

    def attach(self, parent, x, y):
        if not self.ok:
            return False
        if self.image is not None:
            return self.image.get_parent()._pointer == parent._pointer
        self.image = lv.image(parent)
        events = lv.EVENT_CODE
        self.widget_event(self.image, self._on_delete, events.DELETE)
        self.image.move_background()
        self.image.set_pos(x, y)
        self.image.set_size(self.assets.width, self.assets.height)
        flags = lv.OBJ_FLAG
        self.image.add_flag(flags.CLICKABLE | flags.PRESS_LOCK)
        self.image.remove_flag(flags.SCROLLABLE | flags.GESTURE_BUBBLE | flags.SCROLL_CHAIN)
        for i, present in enumerate(self.assets.has_layers):
            if not present:
                self.overlays.append(None)
                continue
            child = self._image_child()
            child.set_style_image_recolor_opa(255 if i == 1 and not dark_tube(self.color) else 0, 0)
            child.set_blend_mode(lv.BLEND_MODE.ADDITIVE if i == 1 else lv.BLEND_MODE.NORMAL)
            if i == 1 and self.color is not None:
                child.set_style_image_recolor(lv.color_hex(self.color), 0)
            self.overlays.append(child)
        self._reader = _FrameReader(self.assets, self.can_cache)
        self.frames = FrameQueue(self._reader, DECODE_CACHE_BYTES)
        try:
            decoded = self.shown if self.boot_frozen else self._reader(self._frame_key())
        except MemoryError as exc:
            decoded = _Frame(self._frame_key(), error=exc)
        if decoded.error is not None:
            self._fail(decoded.error)
            self.delete_widgets(self.image)
            return False
        self._prepare_display()
        self._publish(decoded)
        for code in (events.PRESSED, events.PRESSING, events.RELEASED, events.PRESS_LOST):
            self.widget_event(self.image, self._touch_event, code)
        if not self.lean():
            self.resume()
        return True

    def resume(self):
        if self.intro_pending == 'intro' and self.intro_deadline is None:
            self.intro_deadline = time.monotonic() + INTRO_WAIT

    @property
    def waiting_intro(self):
        return self.ok and self.image is not None and self.intro_pending == 'intro'

    def home_loaded(self, online):
        if self.waiting_intro:
            self.intro_online = online
            self.intro_quiet = 0
            self.next_quiet_refresh = time.monotonic() + QUIET_REFRESH

    def after_refresh(self, busy, allow_intro):
        if not self.waiting_intro or not allow_intro or self.pressed or not self.can_animate():
            return
        now = time.monotonic()
        if busy > QUIET_REFRESH:
            self.intro_quiet = 0
            self.next_quiet_refresh = now + QUIET_REFRESH
        elif now >= self.next_quiet_refresh:
            self.intro_quiet += 1
            self.next_quiet_refresh = now + QUIET_REFRESH
        if now < self.intro_deadline and not (self.intro_online and self.intro_quiet >= 2):
            return
        self.intro_pending = None
        count = self.assets.count
        if self.intro_mode == 'reveal':
            self._animate('intro', count, REVEAL_SECONDS, start=max(1, count - max(1, round(120 / self.assets.step))))
            self._present()
        else:
            self._animate('intro', count, INTRO_SECONDS, start=0.0)

    def _image_child(self):
        child = lv.image(self.image)
        flags = lv.OBJ_FLAG
        child.remove_flag(flags.CLICKABLE | flags.SCROLLABLE | flags.GESTURE_BUBBLE)
        child.add_flag(flags.HIDDEN)
        return child

    def _on_delete(self, event):
        if self.image is not None and event.get_current_target_obj()._pointer == self.image._pointer:
            self.detach()

    def detach(self):
        self.suspend()
        self._stop_worker(reap=True)
        self.image = None
        self.overlays = []
        self.on_display_visibility = None
        if self.frames is not None:
            self.frames.cancel(close=True)
            self.frames = None
            self._reader.storage.shed()
            self._reader = None
        if self._display_buffers is not None:
            self._display_buffers[0].close()
            lv._lvgl.lv_image_cache_drop(self._display_buffers[1].dsc)
        self._display_image = self._display_buffers = self._display_key = None
        self._display_unavailable = False
        if not self.boot_frozen:
            self.shown = None

    @property
    def frame_cache_bytes(self):
        if self.frames is None:
            return 0
        return self.frames.cache_bytes + self._reader.storage.bytes

    def shed_frames(self):
        """Release optional frame storage. The source bound to LVGL stays pinned."""
        if self.frames is not None:
            self.frames.shed()
            self._reader.storage.shed()

    def release_frames(self):
        """Drop storage once the retired Home root has detached its images."""
        if self.image is not None:
            return
        for bank in self.sources:
            for source in bank:
                if source is not None:
                    lv._lvgl.lv_image_cache_drop(source.dsc)
        self.shown = None

    @property
    def needs_live_frame(self):
        return self._boot_needs_live_frame and not self.boot_frozen

    @property
    def shows_display_status(self):
        return (self.ok and self.image is not None and not self.image.has_flag(lv.OBJ_FLAG.HIDDEN)
                and self._display_image is not None and not self._display_image.has_flag(lv.OBJ_FLAG.HIDDEN))

    def set_display_status(self, status):
        """Refresh the current display tile without loading or moving the base frame."""
        if status == self.display_status:
            return False
        self.display_status = status
        if self.ok and self.image is not None and not self.boot_frozen:
            self._prepare_display()
            self._present_display()
        return True

    def _show_display_tile(self, visible):
        child = self._display_image
        if child is None:
            return
        shown = not child.has_flag(lv.OBJ_FLAG.HIDDEN)
        if shown == visible:
            return
        if visible:
            child.remove_flag(lv.OBJ_FLAG.HIDDEN)
        else:
            child.add_flag(lv.OBJ_FLAG.HIDDEN)
        if self.on_display_visibility is not None:
            self.on_display_visibility(self.shows_display_status)

    def _prepare_display(self):
        if self.display_status is None or not self.assets.has_display or self._display_unavailable:
            return
        try:
            if self._display_buffers is None:
                from hero_display import FaceTexture

                library = os.environ.get('KOBRA_HERO_DISPLAY_LIB') or Path(__file__).with_name('libhero_display.so')
                face = FaceTexture(native=library)
                self._display_buffers = face, _ImageSource(lv.COLOR_FORMAT.ARGB8888), None
            self._display_buffers[0].prepare(self.display_status)
        except (ImportError, OSError, ValueError, TypeError, KeyError, zlib.error, AttributeError) as exc:
            log.warning('Home display unavailable: %s', exc)
            self._display_unavailable = self._display_buffers is None

    def _present_display(self):
        key = self.frame, self.variant, self.display_status
        if key == self._display_key:
            return
        self._display_key = key
        layer = self.shown.display if self.shown is not None else None
        if (layer is None or self._display_buffers is None
                or self.display_status is None or self.boot_frozen
                or self._display_buffers[0].status != self.display_status):
            self._show_display_tile(False)
            return
        face, source, tile = self._display_buffers
        (x, y, w, h), gain, uv = layer
        if tile is None or len(tile.data) < w * h * 4:
            tile = _Pixels(w * h * 4)
            self._display_buffers = face, source, tile
        face.gather(tile.data, gain.data, uv.data, w * h, self.frame)
        child = self._display_image
        if child is None:
            child = self._display_image = self._image_child()
            child.set_blend_mode(lv.BLEND_MODE.ADDITIVE)
        source.show(child, tile, w, h)
        child.set_pos(x, y)
        self._show_display_tile(True)

    def suspend(self):
        self._stop_timer()
        if self.frames is not None:
            self.frames.cancel()
        self.direction = 0
        self.lookahead = 1
        self.pressed = False
        self.scrubbing = False
        self.samples.clear()
        self.motion = None
        self.position = float(self.frame)

    def wake(self):
        if self.intro_mode is not None and self.intro_pending != 'intro':
            self.intro_pending = 'wake'

    def interaction(self, down):
        self._boot_return = False
        self.return_due = time.monotonic() + RETURN_DELAY
        if down and self.waiting_intro:
            self.intro_pending = None
        if down and self.motion is not None:
            self.suspend()

    def wake_deadline(self):
        """For View.wake_deadline: the idle-return deadline when attached, eligible, idle and away from rest."""
        if (self.image is not None and self.ok and not self.boot_frozen and self.can_animate()
                and self.timer is None and not self.pressed):
            if self.waiting_intro:
                return self.intro_deadline
            if self.frame:
                return self.return_due
        return None

    def update(self, color, allow_intro, *, front=False):
        """Refresh the pose and patches. LEAN only paints a changed input."""
        if self.image is None or not self.ok or self.boot_frozen:
            return False
        lean = self.lean()
        if (lean and self.color == color and self.shown.key == self._frame_key() and
                not self._boot_needs_live_frame and not (front and self.frame)):
            return False
        before = self.frame, self.variant, self.color, self.ok, self._boot_needs_live_frame
        enabled = not lean and not front and self.can_animate()
        if not enabled and (self.motion or self.pressed or self.timer is not None):
            self.suspend()
        if front:
            self.position = 0.0
        self._set_color(color)
        self._present()
        if enabled and self.ok:
            if allow_intro and self.intro_pending == 'wake':
                self.intro_pending = None
                count = self.assets.count
                self._animate('wake', count, WAKE_SECONDS, start=count - max(1, round(45 / self.assets.step)))
                self._present()
            elif self.motion is not None:
                self._start_timer()
            elif allow_intro and (due := self.wake_deadline()) is not None and time.monotonic() >= due:
                if self.waiting_intro:
                    self.after_refresh(0, allow_intro=True)
                    return True
                count = self.assets.count
                target = 0 if self.frame <= count / 2 else count
                self.position %= count
                distance = abs(target - self.position)
                speed, ceiling = (24, .85) if self._boot_return else (16, 2.4)
                self._animate('return', target, max(.45, min(ceiling, distance * self.assets.step / (speed * 5))))
        return before != (self.frame, self.variant, self.color, self.ok, self._boot_needs_live_frame)

    def _frame_key(self):
        return round(self.position) % self.assets.count, bool(self.light()), self.color, self.cache_path

    def _present(self, *, scrub=False):
        if not self.ok or self.image is None or self.boot_frozen:
            return
        key = self._frame_key()
        shown = self.shown.key if self.shown is not None and not self._boot_needs_live_frame else None
        if self.pressed:
            # Sample the latest drag pose once per render tick. Decoding here
            # avoids competing with a speculative reader on the single core.
            if not scrub:
                if shown != key:
                    self._start_timer()
                return
            decoded = self.frames.read_contact(key) if shown != key else None
        else:
            decoded = self._request_frame(key, shown)
        if self.frames.failure is not None:
            self._fail(self.frames.failure)
            return
        if decoded is not None:
            if decoded.error is None:
                self._publish(decoded)
            elif decoded.key == key:
                self._fail(decoded.error)
        if self.ok and (self._boot_needs_live_frame or self.shown.key != key):
            self._start_timer()

    def _request_frame(self, key, shown):
        frame, count, direction = key[0], self.assets.count, self.direction
        offsets = ()
        if direction and self.motion is not None and self.can_cache():
            offsets = (self.lookahead * direction, direction)
        neighbours = tuple(((frame + offset) % count, *key[1:]) for offset in offsets)
        span = (direction * (frame - self.frame)) % count

        def between(candidate):
            distance = (direction * (candidate - self.frame)) % count
            return shown is not None and shown[1:] == key[1:] and 0 < distance < span < count / 2

        return self.frames.request(key, shown, neighbours, between)

    def _publish(self, decoded):
        a = self.assets
        bank = 1 - self.bank
        frame, light, color, _ = decoded.key
        base, *sources = self.sources[bank]
        base.show(self.image, decoded.base, a.width, a.height)
        for i, child in enumerate(self.overlays):
            if child is None:
                continue
            if self.boot_frozen or not any(layer[0] == i for layer in decoded.layers):
                child.add_flag(lv.OBJ_FLAG.HIDDEN)
        if not self.boot_frozen:
            for i, (x, y, w, h), pixels in decoded.layers:
                child = self.overlays[i]
                if i == 1:
                    child.set_style_image_recolor_opa(0 if dark_tube(color) else 255, 0)
                    child.set_style_image_recolor(lv.color_hex(color), 0)
                sources[i].show(child, pixels, w, h)
                child.set_pos(x, y)
                child.remove_flag(lv.OBJ_FLAG.HIDDEN)
            self._boot_needs_live_frame = False
        self.bank, self.frame, self.variant = bank, frame, light
        self.from_cache = decoded.baked
        self.shown = decoded
        if a.has_display:
            self._display_key = None
            self._present_display()
        self.display.get_refr_timer().ready()

    def _start_timer(self):
        if self.timer is None:
            period = FRAME_MS if self.pressed or self.motion is not None else DECODE_POLL_MS
            self.timer = lv.timer_create(self._step, period, None)
            if self.timer is not None:
                self.timer.ready()

    def _stop_timer(self):
        if self.timer is not None:
            self.timer.delete()
            self.timer = None

    def _aim(self, position, dt):
        delta = position - self.position
        if delta:
            self.direction = 1 if delta > 0 else -1
            self.lookahead = max(1, min(4, round(abs(delta) * FRAME_MS / (1000 * max(.001, dt)))))
            self.position = position

    def _animate(self, phase, end, duration, start=None):
        if start is not None:
            self.position = start
        self.motion = phase, self.position, end, time.monotonic(), duration
        if self.timer is not None:
            self.timer.set_period(FRAME_MS)
        self._start_timer()

    def _step(self, _timer):
        if self.boot_frozen:
            return
        if not self.ok or ((self.motion is not None or self.pressed) and not self.can_animate()):
            self.suspend()
            return
        if self.motion is not None:
            phase, start, end, t0, duration = self.motion
            now = time.monotonic()
            elapsed = min(duration, now - t0)
            t = elapsed / duration
            if phase == 'boot':
                if t < 1.0:
                    return
                self._aim(start + 1, duration)
                if self.position < end:
                    self.motion = phase, self.position, end, now, duration
                else:
                    self.motion = None
                    self._boot_return = bool(round(self.position) % self.assets.count)
                    self.return_due = now + BOOT_RETURN_DELAY
            else:
                if phase == 'coast':
                    # For coasting, the third motion field is initial velocity in frames/s.
                    position = start - end * math.expm1(-FRICTION * elapsed) / FRICTION
                else:
                    ease = (settle_ease if phase == 'settle' else flick_ease
                            if phase == 'wake' or (phase == 'intro' and self.intro_mode == 'reveal')
                            else ease_in_out)
                    position = start + (end - start) * ease(t)
                self._aim(position, FRAME_MS / 1000)
                if t == 1.0:
                    self.motion = None
                    if phase == 'return':
                        self._boot_return = False
                    elif phase == 'coast':
                        self._settle()
        self._present(scrub=self.pressed)
        if self.ok and self.motion is None:
            if not self._boot_needs_live_frame and self.shown.key == self._frame_key():
                self._stop_timer()
            elif not self.pressed and self.timer is not None:
                self.timer.set_period(DECODE_POLL_MS)

    def _settle(self):
        target = round(self.position)
        if self.position != target:
            self._animate('settle', target, SETTLE_SECONDS)

    def _touch_event(self, event):
        if self.image is None or self.boot_frozen:
            return
        code = event.get_code()
        ev = lv.EVENT_CODE
        if code == ev.PRESSED.value:
            if self.guard() or not self.can_animate():
                return
            self.interaction(True)
            self._stop_timer()
            self.frames.cancel()
            lv._lvgl.lv_indev_get_point(self.touch._pointer, self.point)
            self.press_x = self.point.x
            self.origin = self.position = float(self.frame)
            self.pressed = True
            self.scrubbing = False
            self.samples.clear()
            self.samples.append((time.monotonic(), self.press_x))
            self._present()
        elif self.pressed and code in (ev.PRESSING.value, ev.RELEASED.value, ev.PRESS_LOST.value):
            self._drag(code)

    def _drag(self, code):
        now = time.monotonic()
        ev = lv.EVENT_CODE
        lv._lvgl.lv_indev_get_point(self.touch._pointer, self.point)
        x = self.point.x
        if not self.scrubbing:
            if code != ev.PRESSING.value:
                self.pressed = False
                self.return_due = now + RETURN_DELAY
                return
            if abs(x - self.press_x) < DRAG_SLOP:
                return
            self.scrubbing = True
        if code != ev.PRESS_LOST.value and x != self.samples[-1][1]:
            then, previous_x = self.samples[-1]
            delta = x - previous_x
            if len(self.samples) > 1 and delta * (previous_x - self.samples[-2][1]) < 0:
                self.samples.clear()
                self.samples.append((then, previous_x))
            self.samples.append((now, x))
            while len(self.samples) > 2 and self.samples[0][0] < now - VELOCITY_WINDOW:
                self.samples.popleft()
            self._aim(self.origin + (x - self.press_x) * DEGREES_PER_PIXEL / self.assets.step, now - then)
            self._present()
        if code == ev.PRESSING.value:
            return
        self.pressed = self.scrubbing = False
        self.return_due = now + RETURN_DELAY
        first, first_x = self.samples[0]
        last, last_x = self.samples[-1]
        velocity = (last_x - first_x) * DEGREES_PER_PIXEL / max(.001, last - first)
        speed = min(MAX_COAST_SPEED, abs(velocity))
        if (code == ev.RELEASED.value and now - last <= FLICK_STALE_MS / 1000
                and speed > MIN_COAST_SPEED):
            duration = math.log(speed / MIN_COAST_SPEED) / FRICTION
            self._animate('coast', math.copysign(speed, velocity) / self.assets.step, duration)
        else:
            self._settle()
        self._present()
