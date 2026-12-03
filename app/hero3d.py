"""Bounded-memory LVGL turntable for the Kobra Home screen."""
from collections import deque
import json
import logging
import math
import os
from pathlib import Path
import subprocess
import threading
import time
import zlib
from pixel_memory import buffer as pixel_buffer, fill, inflate

import lvgl as lv
from hero_layout import BOOT_FRAME_PERIOD, HOME_HERO_RECT
from filament_color import dark_tube
from ui_motion import FRAME_MS, FLICK, FLICK_SAMPLE_MS, SETTLE

try:
    from hero_tint import (asset_key, available_kib, MIN_AVAILABLE_KIB, RUN_MIN_AVAILABLE_KIB,
                           worker_command, worker_plan)
except ImportError:  # An installation with only the turntable can still draw live filament.
    asset_key = None

log = logging.getLogger(__name__)
NATIVE_TINT = Path(__file__).with_name('hero_tint_worker')
LAYERS = ('patch', 'mask')
DISPLAY_TEXTURE = [200, 120]
DISPLAY_MAX_PIXELS = 128 * 128
DISPLAY_CACHE_BYTES = 192 * 1024
DRAG_SLOP = 8
PIXELS_PER_FRAME = 7
RETURN_DELAY = 6.0
BOOT_RETURN_DELAY = .3
INTRO_SECONDS = 4.2
REVEAL_SECONDS = 2.0
INTRO_WAIT = 1.5
QUIET_REFRESH = .033
WAKE_SECONDS = 1.1
FLICK_SECONDS, flick_ease = FLICK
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
        self.width, self.height = manifest['width'], manifest['height']
        self.count, self.step = manifest['frame_count'], float(manifest['step_deg'])
        if (not 0 < self.width <= 336 or not 0 < self.height <= 428 or not 2 <= self.count <= 360
                or not math.isclose(self.count * self.step, 360, abs_tol=.5)):
            raise ValueError('invalid turntable dimensions or angle interval')
        fmt = manifest['format'].lower()
        if fmt not in ('xrgb8888', 'xrgb8888-zlib'):
            raise ValueError(f'unsupported frame format {fmt}')
        self.compressed = fmt.endswith('-zlib')
        self.size = self.width * self.height * 4
        self.frame_cf = lv.COLOR_FORMAT.XRGB8888
        self.layer_sizes = [0] * len(LAYERS)
        self.encoded_size = 0
        self.frames = []
        screen = manifest.get('display')
        has_screen = (isinstance(screen, dict) and screen.get('texture') == DISPLAY_TEXTURE
                      and screen.get('blend') == 'additive' and screen.get('uv_bits') == 8)
        self.display_layers = [] if has_screen else None
        self.display_pixels = 0
        stats = {}
        packed = 'pack_id' in manifest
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
                    or w * h > DISPLAY_MAX_PIXELS or tuple(uv[key] for key in ('x', 'y', 'w', 'h')) != rect):
                raise ValueError('invalid display bounds')
            files = []
            for layer, bpp in ((gain, 1), (uv, 2)):
                path, size = file(layer['file'], layer.get('bytes'))
                expected = w * h * bpp
                if size > expected + 4096:
                    raise ValueError('oversized display payload')
                compressed = path.endswith(('.z', '.zlib')) or size != expected
                if compressed:
                    self.encoded_size = max(self.encoded_size, size)
                files.append((path, size, compressed))
            self.display_pixels = max(self.display_pixels, w * h)
            return rect, files

        rows = sorted(manifest['frames'], key=lambda row: row['index'])
        if [row['index'] for row in rows] != list(range(self.count)):
            raise ValueError('frame indices must be contiguous')
        for row in rows:
            if 'spool_masks' in row or 'empty_patches' in row:
                raise ValueError('Home requires the printer-only asset pack')
            base = []
            filament = []
            n = row['index']
            for variant in ('light_off', 'light_on'):
                ext = 'z' if self.compressed else 'raw'
                path, size = file(row.get(variant, f'{variant}/f{n:03d}.{ext}'),
                                  row.get('bytes', {}).get(variant),
                                  None if self.compressed else self.size)
                if self.compressed:
                    if size > self.size + 4096:
                        raise ValueError(f'oversized compressed frame {path}')
                    self.encoded_size = max(self.encoded_size, size)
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
                    self.encoded_size = max(self.encoded_size, size)
                    self.layer_sizes[i] = max(self.layer_sizes[i], w * h * 4)
                    layers.append((path, x, y, w, h, size))
                filament.append(layers)
            self.frames.append((base, filament))
            if has_screen:
                entries = []
                for variant in ('light_off', 'light_on'):
                    try:
                        entry = (row.get('display') or {}).get(variant)
                        entries.append(display_layer(entry) if entry else None)
                    except (OSError, TypeError, ValueError, KeyError, AttributeError) as exc:
                        log.warning('Home display frame %d %s unavailable: %s', n, variant, exc)
                        entries.append(None)
                self.display_layers.append(entries)
        self.identity = asset_key(manifest, stats) if asset_key is not None else None


def _read_into(path, view, size):
    with open(path, 'rb', buffering=0) as source:
        if source.readinto(view[:size]) != size or source.read(1):
            raise ValueError(f'asset length changed: {path}')


def _advise_intro(files, cache_dir, active):
    if cache_dir is not None and (cache_dir.parent / 'complete').is_file():
        files = ((cache_dir / f'f{index:03d}.z') for index, _ in files)
    else:
        files = (path for _, path in files)
    for path in files:
        if active():
            return
        try:
            with open(path, 'rb', buffering=0) as handle:
                os.posix_fadvise(handle.fileno(), 0, 0, os.POSIX_FADV_WILLNEED)
        except OSError:
            pass


class _Buffer:
    def __init__(self, size, cf):
        self.data = pixel_buffer(size)
        self.dark_mask = False
        self.view = memoryview(self.data)
        self.pointer = lv.ffi.from_buffer('uint8_t[]', self.data)
        self.dsc = lv.ffi.new('lv_image_dsc_t *')
        self.dsc.header.magic = 0x19  # LV_IMAGE_HEADER_MAGIC
        self.dsc.header.cf = cf.value
        self.dsc.data = self.pointer

    def load(self, path, size, width, height, stride, inflater=None):
        _read_into(path, inflater.encoded if inflater is not None else self.view, size)
        if inflater is not None:
            inflater.decode(size, self)
        self.describe(width, height, stride)

    def load_alpha(self, path, size, width, height, inflater, alpha, dark_color=None):
        _read_into(path, inflater.encoded, size)
        count = width * height
        if dark_color is None and self.dark_mask:
            fill(self.view, b'\xff')
        self.expand_alpha(inflater, size, alpha, count)
        if dark_color is not None:
            self.add_tube_rim(alpha.view, width, height, dark_color)
        self.dark_mask = dark_color is not None
        self.describe(width, height, width * 4)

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

    def load_patch(self, path, size, width, height, inflater, *, bare=False):
        _read_into(path, inflater.encoded, size)
        pixels = width * height
        inflater.decode(size, self, pixels * 4)
        if bare:
            # Keep the strand patch's coverage and darken the empty tube.
            self.view[0:pixels * 4:4] = b'\x20' * pixels
            self.view[1:pixels * 4:4] = b'\x1b' * pixels
            self.view[2:pixels * 4:4] = b'\x16' * pixels
        self.describe(width, height, width * 4)

    def expand_alpha(self, inflater, size, alpha, pixels):
        inflater.decode(size, alpha, pixels)
        self.view[3:4 * pixels:4] = alpha.view[:pixels]

    def describe(self, width, height, stride):
        if lv.image_cache_is_enabled():
            lv._lvgl.lv_image_cache_drop(self.dsc)
        self.dsc.header.w = width
        self.dsc.header.h = height
        self.dsc.header.stride = stride
        self.dsc.data_size = stride * height

    def show(self, image):
        # The binding's image.set_src wrapper only accepts a file path.
        lv._lvgl.lv_image_set_src(image._pointer, self.dsc)
        image.invalidate()


class _Inflater:
    def __init__(self, capacity):
        self.encoded = memoryview(pixel_buffer(capacity))
        self.native = None
        try:
            import ctypes as c

            z = c.CDLL('libz.so.1').uncompress2
            z.argtypes = [c.c_void_p, c.POINTER(c.c_ulong), c.c_void_p, c.POINTER(c.c_ulong)]
            z.restype = c.c_int
            self.address = c.addressof(c.c_uint8.from_buffer(self.encoded))
            self.in_size, self.out_size = c.c_ulong(), c.c_ulong()
            self.in_length, self.out_length = c.byref(self.in_size), c.byref(self.out_size)
            self.native = z
        except (ImportError, OSError, AttributeError):
            pass

    def decode(self, size, dest, expected=None):
        capacity = len(dest.data) if expected is None else expected
        if self.native is not None:
            self.in_size.value, self.out_size.value = size, capacity
            address = int(lv.ffi.cast('uintptr_t', dest.pointer))
            status = self.native(address, self.out_length, self.address, self.in_length)
            if status or self.out_size.value != capacity or self.in_size.value != size:
                raise ValueError('invalid compressed frame')
        else:
            chunks = (self.encoded[start:min(start + 32768, size)] for start in range(0, size, 32768))
            inflate(chunks, dest.view[:capacity])


class Hero3D:
    def __init__(self, app_dir, display, touch, light, can_animate, guard, cache_dir=None, is_printing=None,
                 *, widget_event, delete_widgets, lean=lambda: False):
        self.ok = False
        self.display = display
        self.widget_event = widget_event
        self.delete_widgets = delete_widgets
        self.touch = touch
        self.light = light
        self.can_animate = can_animate
        self.lean = lean
        self.guard = guard
        self.is_printing = is_printing or (lambda: not self.can_animate())
        self.cache_dir = Path(cache_dir or (Path(os.environ.get('KOBRA_CACHE') or Path(app_dir) / 'cache') / 'hero'))
        self.cache_worker = None
        self.worker_sig = None
        self.worker_stopping = False
        self.worker_retry = 0.0
        self.cache_sig = None
        self.cache_path = None
        self.cache_bad = set()
        self.from_cache = False
        self.image = None
        self.overlays = []
        self.display_status = None
        self.on_display_visibility = None
        self._display_image = self._display_buffers = self._display_key = None
        self._display_layer_key = None
        self._display_unavailable = False
        self._display_payloads = None
        self._display_payload_bytes = 0
        self.position = 0.0             # fractional frame index, equivalent to angle / step_deg
        self.frame = 0
        self.variant = False
        self.bank = 0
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
        self.point = lv.point()
        try:
            root = Path(os.environ.get('KOBRA_HERO_DIR', str(Path(app_dir) / 'hero' / 'kobra_printer')))
            self.assets = a = _Assets(root)
            capacity = max(a.encoded_size, a.size + 4096) if a.identity and a.compressed else a.encoded_size
            self.inflater = _Inflater(capacity) if capacity else None
            self.base = [_Buffer(a.size, a.frame_cf) for _ in range(2)]
            self.layers = [[_Buffer(size, lv.COLOR_FORMAT.ARGB8888) if size else None
                            for size in a.layer_sizes] for _ in range(2)]
            self.mask_alpha = None
            if a.layer_sizes[1]:
                self.mask_alpha = _Buffer(a.layer_sizes[1] // 4, lv.COLOR_FORMAT.A8)
                for _, mask in self.layers:
                    fill(mask.view, b'\xff')
            # Attach reads the rest frame for the light state that will actually be shown.
            self.ok = True
        except (OSError, ValueError, TypeError, KeyError, zlib.error, AttributeError) as exc:
            log.warning('Home hero disabled: %s', exc)

    @property
    def phase(self):
        return 'drag' if self.pressed else self.motion[0] if self.motion else 'idle'

    @property
    def tracking(self):
        return self.pressed and self.touch.get_state() == lv.INDEV_STATE.PRESSED.value

    def _read_base(self, frame, light, bank):
        a = self.assets
        path, size = a.frames[frame][0][light]
        self.base[bank].load(path, size, a.width, a.height, a.width * 4, self.inflater if a.compressed else None)

    def _fail(self, exc):
        if self.ok:
            log.warning('Home hero disabled: %s', exc)
        self.ok = False
        self._stop_worker()
        self.suspend()

    def set_color(self, color):
        if self._set_color(color) and self.image is not None:
            self._present(force=True)

    def _set_color(self, color):
        if color == self.color:
            return False
        self.color = color
        dark = dark_tube(color)
        self.cache_sig = f'{color:06x}' if color is not None and not dark else None
        self.cache_bad.clear()
        self._locate_cache()
        if color is not None and self.image is not None and self.overlays[1] is not None:
            self.overlays[1].set_style_image_recolor_opa(0 if dark else 255, 0)
            self.overlays[1].set_style_image_recolor(lv.color_hex(color), 0)
        return True

    def _locate_cache(self):
        self.cache_path = None
        if not self.ok or not self.cache_sig or not self.assets.identity or not self.assets.compressed:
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
        if not self.assets.identity or not self.assets.compressed:
            return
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
                if not self._tint_memory(RUN_MIN_AVAILABLE_KIB):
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
        if not self._tint_memory(MIN_AVAILABLE_KIB):
            return
        from tempfile import TemporaryFile

        try:
            with TemporaryFile() as plan:
                worker_plan(self.assets, plan)
                if not self._tint_memory(MIN_AVAILABLE_KIB):
                    return
                self.cache_worker = subprocess.Popen(
                    worker_command(NATIVE_TINT, self.assets, self.cache_dir, self.cache_sig, os.getpid()),
                    stdin=plan, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            self.worker_sig = self.cache_sig
            self.worker_stopping = False
        except OSError as exc:
            log.warning('Could not start hero tint worker: %s', exc)
            self.worker_retry = time.monotonic() + 10

    @staticmethod
    def _tint_memory(threshold):
        try:
            return available_kib() >= threshold
        except OSError:
            return False

    def _cached_frame(self, frame, light):
        if self.cache_path is None:
            return None
        path = self.cache_path / ('light_on' if light else 'light_off') / f'f{frame:03d}.z'
        if path in self.cache_bad:
            return None
        try:
            size = path.stat().st_size
        except OSError:
            return None
        return (path, size) if 0 < size <= len(self.inflater.encoded) else None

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

        bank = 1 - self.bank
        try:
            self._read_base(index, False, bank)
        except (OSError, ValueError, zlib.error):
            return False
        if hashlib.sha256(self.base[bank].view).hexdigest() != receipt.digest:
            return False
        self.suspend()
        self.bank, self.frame, self.variant = bank, index, False
        self.position = float(index)
        self.boot_frozen = True
        self._boot_needs_live_frame = True
        self.intro_pending = None
        self.from_cache = False
        if self.image is not None:
            self._present(force=True)
        if self.on_display_visibility is not None:
            self.on_display_visibility(False)
        return True

    def release_boot_frame(self, resume=False):
        if not self.boot_frozen:
            return
        self.boot_frozen = False
        self._boot_return = False
        self.position = float(self.frame)
        self.return_due = time.monotonic() + RETURN_DELAY
        if self.on_display_visibility is not None:
            self.on_display_visibility(self.shows_display_status)
        if resume and self.image is not None and self.can_animate():
            self._animate('boot', self.position + 3, BOOT_FRAME_PERIOD)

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
        for i, size in enumerate(self.assets.layer_sizes):
            if not size:
                self.overlays.append(None)
                continue
            child = self._image_child()
            child.set_style_image_recolor_opa(255 if i == 1 and not dark_tube(self.color) else 0, 0)
            child.set_blend_mode(lv.BLEND_MODE.ADDITIVE if i == 1 else lv.BLEND_MODE.NORMAL)
            if i == 1 and self.color is not None:
                child.set_style_image_recolor(lv.color_hex(self.color), 0)
            self.overlays.append(child)
        if not self._present(force=True):
            self.delete_widgets(self.image)
            return False
        for code in (events.PRESSED, events.PRESSING, events.RELEASED, events.PRESS_LOST):
            self.widget_event(self.image, self._touch_event, code)
        if not self.lean():
            self.resume()
        return True

    def resume(self):
        if self.intro_pending == 'intro' and self.intro_deadline is None:
            self.intro_deadline = time.monotonic() + INTRO_WAIT
            self._prefetch_intro()

    def _prefetch_intro(self):
        if not hasattr(os, 'posix_fadvise') or not hasattr(os, 'POSIX_FADV_WILLNEED'):
            return
        count = self.assets.count
        start = max(1, count - 24) if self.intro_mode == 'reveal' else 1
        files = tuple((i, self.assets.frames[i][0][self.variant][0]) for i in range(start, count))
        variant = 'light_on' if self.variant else 'light_off'
        cache_dir = self.cache_path / variant if self.cache_path is not None else None
        threading.Thread(target=_advise_intro, args=(files, cache_dir, self.is_printing), daemon=True).start()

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
            self._animate('intro', count, REVEAL_SECONDS, start=max(1, count - 24))
            if self._present():
                lv.refr_now(self.display)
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
        if self._display_buffers is not None:
            self._display_buffers[0].close()
            lv._lvgl.lv_image_cache_drop(self._display_buffers[-1].dsc)
        self._display_image = self._display_buffers = self._display_key = None
        self._display_layer_key = None
        self._display_unavailable = False
        self._display_payloads = None
        self._display_payload_bytes = 0

    def release_frames(self):
        """Drop storage once the retired Home root has detached its images."""
        if self.image is not None:
            return
        for frame in (*self.base, *self.layers[0], *self.layers[1]):
            if frame is not None:
                lv._lvgl.lv_image_cache_drop(frame.dsc)
        self.base = []
        self.layers = [[], []]
        self.mask_alpha = self.inflater = None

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

    def _load_display_payload(self, file, buffer, size):
        payloads = self._display_payloads
        payload = payloads.pop(file, None)
        if payload is not None:
            payloads[file] = payload
            buffer.view[:size] = payload
            return
        path, packed, compressed = file
        if compressed:
            _read_into(path, self.inflater.encoded, packed)
            self.inflater.decode(packed, buffer, size)
        else:
            _read_into(path, buffer.view, packed)
        while self._display_payload_bytes + size > DISPLAY_CACHE_BYTES:
            oldest = next(iter(payloads))
            self._display_payload_bytes -= len(payloads.pop(oldest))
        payloads[file] = bytes(buffer.view[:size])
        self._display_payload_bytes += size

    def _present_display(self):
        assets = self.assets
        key = self.frame, self.variant, self.display_status
        if key == self._display_key:
            return
        self._display_key = key
        layer = (assets.display_layers[self.frame][self.variant]
                 if self.display_status is not None and assets.display_layers else None)
        if layer is None or self._display_unavailable:
            self._show_display_tile(False)
            return
        try:
            if self._display_buffers is None:
                from hero_display import FaceTexture

                library = os.environ.get('KOBRA_HERO_DISPLAY_LIB') or Path(__file__).with_name('libhero_display.so')
                face = FaceTexture(native=library)
                pixels = assets.display_pixels
                cf = lv.COLOR_FORMAT
                self._display_buffers = (face, _Buffer(pixels, cf.A8), _Buffer(pixels * 2, cf.A8),
                                         _Buffer(pixels * 4, cf.ARGB8888))
                self._display_payloads = {}
            face, gain, uv, tile = self._display_buffers
            (x, y, w, h), files = layer
            if key[:2] != self._display_layer_key:
                self._display_layer_key = None
                for file, buffer, bpp in zip(files, (gain, uv), (1, 2)):
                    self._load_display_payload(file, buffer, w * h * bpp)
                self._display_layer_key = key[:2]
            face.prepare(self.display_status)
            face.gather(tile.data, gain.data, uv.data, w * h)
        except (ImportError, OSError, ValueError, TypeError, KeyError, zlib.error, AttributeError) as exc:
            log.warning('Home display unavailable: %s', exc)
            self._display_unavailable = self._display_buffers is None
            self._show_display_tile(False)
            return
        child = self._display_image
        if child is None:
            child = self._display_image = self._image_child()
            child.set_blend_mode(lv.BLEND_MODE.ADDITIVE)
        tile.describe(w, h, w * 4)
        tile.show(child)
        child.set_pos(x, y)
        self._show_display_tile(True)

    def suspend(self):
        self._stop_timer()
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
                and self.motion is None and not self.pressed):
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
        if (lean and self.color == color and self.variant == bool(self.light()) and
                not self._boot_needs_live_frame and not (front and self.frame)):
            return False
        before = self.frame, self.variant, self.color, self.ok, self._boot_needs_live_frame
        enabled = not lean and not front and self.can_animate()
        if not enabled and (self.motion or self.pressed or self.timer is not None):
            self.suspend()
        if front:
            self.position = 0.0
        changed_color = self._set_color(color)
        if self._present(force=changed_color) and enabled:
            if allow_intro and self.intro_pending == 'wake':
                self.intro_pending = None
                count = self.assets.count
                self._animate('wake', count, WAKE_SECONDS, start=count - 9)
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
                self._animate('return', target, max(.45, min(ceiling, distance / speed)))
        return before != (self.frame, self.variant, self.color, self.ok, self._boot_needs_live_frame)

    def _present(self, force=False):
        if not self.ok or self.image is None:
            return False
        if self.boot_frozen:
            self.base[self.bank].show(self.image)
            for child in self.overlays:
                if child is not None:
                    child.add_flag(lv.OBJ_FLAG.HIDDEN)
            self._show_display_tile(False)
            self._display_key = None
            return True
        a = self.assets
        frame = round(self.position) % a.count
        light = bool(self.light())
        cached = self._cached_frame(frame, light)
        if (not force and not self._boot_needs_live_frame
                and (frame, light, cached is not None) == (self.frame, self.variant, self.from_cache)):
            return True
        bank = 1 - self.bank
        patch, mask = a.frames[frame][1][light]
        layers = (patch, mask if self.color is not None else None)
        if cached is not None:
            path, size = cached
            try:
                self.base[bank].load(path, size, a.width, a.height, a.width * 4, self.inflater)
            except (OSError, ValueError, zlib.error):
                self.cache_bad.add(path)
                cached = None
        try:
            if cached is None:
                self._read_base(frame, light, bank)
                for i, entry in enumerate(layers):
                    if entry is not None:
                        path, _, _, w, h, size = entry
                        layer = self.layers[bank][i]
                        if i == 1:
                            dark_color = self.color if dark_tube(self.color) else None
                            layer.load_alpha(path, size, w, h, self.inflater, self.mask_alpha, dark_color)
                        else:
                            layer.load_patch(path, size, w, h, self.inflater, bare=self.color is None)
        except (OSError, ValueError, zlib.error) as exc:
            self._fail(exc)
            return False
        self.base[bank].show(self.image)
        for i, child in enumerate(self.overlays):
            if child is None:
                continue
            entry = layers[i]
            if cached is None and entry is not None:
                self.layers[bank][i].show(child)
                child.set_pos(entry[1], entry[2])
                child.remove_flag(lv.OBJ_FLAG.HIDDEN)
            else:
                child.add_flag(lv.OBJ_FLAG.HIDDEN)
        self.bank, self.frame, self.variant = bank, frame, light
        self.from_cache = cached is not None
        self._boot_needs_live_frame = False
        if a.display_layers is not None:
            self._present_display()
        return True

    def _start_timer(self):
        if self.timer is None:
            self.timer = lv.timer_create(self._step, FRAME_MS, None)
            if self.timer is not None:
                self.timer.ready()

    def _stop_timer(self):
        if self.timer is not None:
            self.timer.delete()
            self.timer = None

    def _animate(self, phase, end, duration, start=None):
        if start is not None:
            self.position = start
        self.motion = (phase, self.position, end, time.monotonic(), duration)
        self._start_timer()

    def _step(self, _timer):
        if self.boot_frozen:
            return
        if not self.ok or not self.can_animate():
            self.suspend()
            return
        boot_finished = False
        if self.motion is not None:
            phase, start, end, t0, duration = self.motion
            now = time.monotonic()
            t = min(1.0, (now - t0) / duration)
            if phase == 'boot':
                if t < 1.0:
                    return
                self.position = start + 1
                if self.position < end:
                    self.motion = (phase, self.position, end, now, duration)
                else:
                    self.position %= self.assets.count
                    self.motion = None
                    self._stop_timer()
                    boot_finished = True
            else:
                if phase in ('flick', 'wake') or (phase == 'intro' and self.intro_mode == 'reveal'):
                    p = flick_ease(t)
                elif phase == 'settle':
                    p = settle_ease(t)
                else:
                    p = 4 * t ** 3 if t < .5 else 1 - 4 * (1 - t) ** 3
                self.position = start + (end - start) * p
                if t == 1.0:
                    self.position = end % self.assets.count
                    self.motion = None
                    if phase == 'return':
                        self._boot_return = False
                    if phase == 'flick':
                        self._settle()
                    else:
                        self._stop_timer()
        else:
            self._stop_timer()  # A new PRESSING coordinate schedules the next scrub frame.
        prior = (self.frame, self.variant)
        if self._present() and prior != (self.frame, self.variant):
            lv.refr_now(self.display)
        if boot_finished:
            self._boot_return = bool(self.frame)
            self.return_due = time.monotonic() + BOOT_RETURN_DELAY

    def _settle(self):
        target = round(self.position)
        if self.position != target:
            self._animate('settle', target, SETTLE_SECONDS)
        else:
            self._stop_timer()

    def _touch_event(self, event):
        if self.boot_frozen:
            return
        code = event.get_code()
        ev = lv.EVENT_CODE
        if code == ev.PRESSED.value:
            if self.guard() or not self.can_animate():
                return
            self.interaction(True)
            self.touch.get_point(self.point)
            self.press_x = self.point._pointer[0].x
            self.pressed = True
            self.scrubbing = False
            self.samples.clear()
        elif self.pressed and code in (ev.PRESSING.value, ev.RELEASED.value, ev.PRESS_LOST.value):
            self._drag(code)

    def _drag(self, code):
        now = time.monotonic()
        self.touch.get_point(self.point)
        x = self.point._pointer[0].x
        if not self.scrubbing:
            if code != lv.EVENT_CODE.PRESSING.value:
                self.pressed = False
                self.return_due = now + RETURN_DELAY
                return
            if abs(x - self.press_x) < DRAG_SLOP:
                return
            self.scrubbing = True
            self.origin = self.position
            self.press_x = x
        self.samples.append((now, x))
        while len(self.samples) > 2 and self.samples[1][0] <= now - VELOCITY_WINDOW:
            self.samples.popleft()
        position = self.origin + (x - self.press_x) / PIXELS_PER_FRAME
        if position != self.position:
            self.position = position
            self._start_timer()
        if code == lv.EVENT_CODE.PRESSING.value:
            return
        self.pressed = False
        self.scrubbing = False
        self.return_due = now + RETURN_DELAY
        t0, x0 = self.samples[0]
        velocity = (x - x0) / (PIXELS_PER_FRAME * max(.001, now - t0))
        limit = 1.5 * self.assets.count
        coast = max(-limit, min(limit, velocity * FLICK_SECONDS / 3))
        if code == lv.EVENT_CODE.RELEASED.value and abs(coast) >= .5:
            self._animate('flick', self.position + coast, FLICK_SECONDS)
        else:
            self._settle()
            self._present()
