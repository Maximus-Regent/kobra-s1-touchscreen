"""Defer ACE updates and redraw only the affected part of one opaque image."""

from functools import lru_cache
import json
import logging
import os
from pathlib import Path
import zlib
from pixel_memory import buffer as pixel_buffer, fill, inflate

import lvgl as lv


PACK_SIZES = ((368, 280), (384, 296))
SLOTS = ('1', '2', '3', '4')
EMPTY_RUNS = ('1', '2', '3', '4', '12', '23', '34', '123', '234', '1234')
XRGB = lv.COLOR_FORMAT.XRGB8888.value
ARGB = lv.COLOR_FORMAT.ARGB8888.value
WARM_BYTES = 544 * 1024
# Allow for the zlib stream and Python decode chunks while filling the entry.
WARM_RESERVE_KIB = WARM_BYTES // 1024 + 96
ffi, C = lv.ffi, lv._lvgl
log = logging.getLogger(__name__)
_CANVAS_PARK = ffi.new('uint8_t[4]')


@lru_cache(maxsize=32)
def _spool_tint(color):
    red, green, blue = (color >> 16) & 255, (color >> 8) & 255, color & 255
    # HSL lightness is (max + min) / 510. At exactly 0.30 the tint is unchanged.
    if max(red, green, blue) + min(red, green, blue) >= 153:
        return color
    return (min(255, red + 0x2C) << 16) | (min(255, green + 0x2E) << 8) | min(255, blue + 0x32)


@lru_cache(maxsize=32)
def _warn_unavailable(pack_dir, reason):
    log.warning('ACE image unavailable in %s: %s', pack_dir, reason)


def _inflate(path, size, decoded_size):
    data = pixel_buffer(decoded_size) if decoded_size >= 65536 else bytearray(decoded_size)
    try:
        with path.open('rb') as stream:
            if os.fstat(stream.fileno()).st_size != size:
                raise ValueError('wrong file size')
            inflate(iter(lambda: stream.read(32768), b''), data)
    except (ValueError, zlib.error) as exc:
        raise ValueError(f'{path.name}: {exc}') from exc
    return data


def _image_dsc(pointer, width, height, color_format):
    dsc = ffi.new('lv_image_dsc_t *')
    dsc.header.magic = 0x19  # LV_IMAGE_HEADER_MAGIC
    dsc.header.cf = color_format
    dsc.header.w, dsc.header.h, dsc.header.stride = width, height, width * 4
    dsc.data_size, dsc.data = width * height * 4, pointer
    return dsc


class _Pack:
    def __init__(self, path):
        self.path = Path(path)
        with (self.path / 'manifest.json').open('rb') as stream:
            manifest = json.loads(stream.read(65537))
        self.width, self.height = manifest['width'], manifest['height']
        if (type(self.width) is not int or type(self.height) is not int or
                (self.width, self.height) not in PACK_SIZES or
                (manifest['format'], manifest['mask_format'], manifest['patch_format']) !=
                ('xrgb8888-zlib', 'a8-zlib', 'argb8888-zlib')):
            raise ValueError('incompatible ACE image pack')
        self.stride = self.width * 4
        self.base = self._asset(manifest['base'], manifest['base_bytes'])
        self.patches = self._layers(manifest['empty_patches'], EMPTY_RUNS)
        self.spools = self._layers(manifest['spool_masks'], SLOTS)
        self.leds = self._layers(manifest['leds'], SLOTS)
        self.overlay_bounds = _union((*self.patches.values(), *self.spools.values(), *self.leds.values()))
        bays = [tuple(manifest['bays'][slot][k] for k in ('x0', 'y0', 'x1', 'y1')) for slot in SLOTS]
        for x0, y0, x1, y1 in bays:
            if (any(type(n) is not int for n in (x0, y0, x1, y1)) or
                    not (0 <= x0 < x1 < self.width and 0 <= y0 < y1 < self.height)):
                raise ValueError('bay outside ACE image')
        if any(left[2] >= right[0] for left, right in zip(bays, bays[1:])):
            raise ValueError('overlapping ACE bays')
        edges = [bays[0][0], *((left[2] + right[0]) // 2 for left, right in zip(bays, bays[1:])), bays[-1][2] + 1]
        self.bays = tuple((edges[i], bay[1], edges[i + 1], bay[3] + 1) for i, bay in enumerate(bays))

    def _asset(self, name, size):
        name = Path(name)
        if (name.is_absolute() or '..' in name.parts or type(size) is not int or
                not 0 < size <= self.stride * self.height + 1024):
            raise ValueError('invalid ACE asset path or size')
        return self.path / name, size

    def _layers(self, group, keys):
        layers = {}
        for key in keys:
            item = group[key]
            x, y, w, h = (item[k] for k in ('x', 'y', 'w', 'h'))
            if (any(type(n) is not int for n in (x, y, w, h)) or
                    not (0 <= x < x + w <= self.width and 0 <= y < y + h <= self.height)):
                raise ValueError(f'ACE layer {key} outside image')
            layers[key] = (self._asset(item['file'], item['bytes']), x, y, w, h)
        return layers


def _rect(entry):
    _, x, y, w, h = entry
    return x, y, x + w, y + h


def _union(entries):
    x, y, right, bottom = zip(*map(_rect, entries))
    return min(x), min(y), max(right), max(bottom)


def _copy_rect(base, stride, x, y, width, height, data=None):
    row_bytes = width * 4
    if data is None:
        size = row_bytes * height
        data = pixel_buffer(size) if size >= 65536 else bytearray(size)
    base, target = memoryview(base), memoryview(data)
    for row in range(height):
        source = (row + y) * stride + x * 4
        start = row * row_bytes
        target[start:start + row_bytes] = base[source:source + row_bytes]
    return data


def _pack_dir():
    return os.environ.get('KOBRA_ACE_DIR') or str(Path(__file__).parent / 'assets' / 'ace')


def _load_masks(entries):
    return {entry[0][0]: _inflate(*entry[0], entry[3] * entry[4]) for entry in entries}


class _WarmPack:
    """One unbound set of decoded inputs, transferred to the first ACE frame."""

    def __init__(self, budget):
        self.budget = budget
        self.decoded = None
        self.cost_kib = 0
        self.unavailable = False
        budget.register_cache('ACE warm inputs', order=12, cost_kib=lambda: self.cost_kib, shed=self.shed)

    def shed(self, _level):
        self.decoded = None
        self.cost_kib = 0

    def prepare(self):
        if self.decoded is not None or self.unavailable:
            return False
        if not self.budget.can_grow(WARM_RESERVE_KIB):
            return False
        directory = _pack_dir()
        try:
            pack = _Pack(directory)
            entries = (*pack.spools.values(), *pack.leds.values())
            base_size = pack.stride * pack.height
            size = base_size + sum(entry[3] * entry[4] for entry in entries)
            if size > WARM_BYTES:
                self.unavailable = True
                return False
            base = _inflate(*pack.base, base_size)
            masks = _load_masks(entries)
        except (OSError, ValueError, TypeError, KeyError, OverflowError, MemoryError):
            # Let the foreground load handle retries and report pack errors.
            self.unavailable = True
            return False
        self.decoded = pack, base, masks
        self.cost_kib = (size + 1023) // 1024
        return True

    def take(self, directory):
        if self.decoded is not None and self.decoded[0].path == Path(directory):
            decoded = self.decoded
            self.shed(None)
            return decoded
        return None, None, {}


def warm_ace(app, key, now):
    """Run one small growth job before constructing hidden browse roots."""
    if key in app.screens or app.frame_pending is not None or now < app.idle_work_deadline():
        return False
    cache = getattr(app, 'ace_warm_pack', None)
    if cache is None:
        cache = app.ace_warm_pack = _WarmPack(app.memory_budget)
    return cache.prepare()


def _runs(colours):
    return ''.join(slot if color is None else ' ' for slot, color in zip(SLOTS, colours)).split()


def _draw(canvas, layer, entry, left, top, color=None, alpha=None):
    asset, x, y, width, height = entry
    count = width * height
    if color is None:
        pixels = _inflate(*asset, count * 4)
    else:
        size = count * 4
        pixels = pixel_buffer(size) if size >= 65536 else bytearray(size)
        fill(pixels, b'\xff')
        memoryview(pixels)[3::4] = alpha
    pointer = ffi.from_buffer('uint8_t[]', pixels)
    source = _image_dsc(pointer, width, height, ARGB)
    draw = ffi.new('lv_draw_image_dsc_t *')
    C.lv_draw_image_dsc_init(draw)
    draw.src = source
    if color is not None:
        draw.blend_mode = lv.BLEND_MODE.ADDITIVE.value
        draw.recolor = lv.color_hex(color)
        draw.recolor_opa = 255
    area = ffi.new('lv_area_t *', (x - left, y - top, x + width - 1 - left, y + height - 1 - top))
    C.lv_canvas_init_layer(canvas, layer)
    C.lv_draw_image(layer, draw, area)
    # Finish before releasing this layer's source descriptor and pixels.
    C.lv_canvas_finish_layer(canvas, layer)
    C.lv_image_cache_drop(source)


@ffi.callback('void(lv_timer_t *)')
def _present_timer(timer):
    widget = ffi.from_handle(C.lv_timer_get_user_data(timer))
    widget.present_pending(flush_input=True)


class AceWidget:
    """ACE Pro image and 1-based bay selection. x and y are screen offsets.

    on_present receives half-open bounds in ACE-local coordinates.
    """

    def __init__(self, parent, x, y, pack_dir, on_select=None, *, widget_event, delete_widgets, on_present=None,
                 bind_target=None, warm=None):
        self.x, self.y = x, y
        self.delete_widgets = delete_widgets
        self._pack_dir = str(pack_dir) if pack_dir is not None else _pack_dir()
        self.on_select = on_select
        self.on_present = on_present
        self._state = self._target = self._timer = self._canvas = None
        self._base, self._masks = b'', {}
        self._pack = self._data = self._dsc = self._pointer = None
        self._warm_base = None
        self.image = lv.image(parent)
        self.image.remove_style_all()
        self.image.set_pos(x, y)
        self.image.remove_flag(lv.OBJ_FLAG.SCROLLABLE | lv.OBJ_FLAG.CLICKABLE)
        self.image.add_flag(lv.OBJ_FLAG.HIDDEN)
        self._targets = []
        self._handle = ffi.new_handle(self)
        widget_event(self.image, self._release, lv.EVENT_CODE.DELETE)
        if warm is not None:
            self._pack, self._warm_base, self._masks = warm.take(self._pack_dir)
        try:
            if self._pack is None:
                self._pack = _Pack(self._pack_dir)
        except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
            _warn_unavailable(self._pack_dir, str(exc))
        if self._pack is not None and on_select is not None:
            for slot, (x0, y0, x1, y1) in enumerate(self._pack.bays, 1):
                target = lv.obj(self.image)
                target.remove_style_all()
                target.remove_flag(lv.OBJ_FLAG.SCROLLABLE | lv.OBJ_FLAG.PRESS_LOCK)
                target.set_pos(x0, y0)
                target.set_size(x1 - x0, y1 - y0)
                if bind_target is None:
                    widget_event(target, lambda _, slot=slot: self._select(slot), lv.EVENT_CODE.CLICKED)
                else:
                    bind_target(target, lambda slot=slot: self._select(slot))
                self._targets.append(target)
        self.set_interactive(True)

    def _select(self, slot):
        if self._interactive:
            self.on_select(slot)

    def bay_at(self, px, py):
        if self._pack is None:
            return None
        px, py = px - self.x, py - self.y
        for slot, (x0, y0, x1, y1) in enumerate(self._pack.bays, 1):
            if x0 <= px < x1 and y0 <= py < y1:
                return slot
        return None

    def set_interactive(self, enabled):
        self._interactive = bool(enabled and self.on_select is not None)
        flag = C.lv_obj_add_flag if self._interactive else C.lv_obj_remove_flag
        for target in self._targets:
            flag(target._pointer, lv.OBJ_FLAG.CLICKABLE.value)

    @property
    def pending(self):
        return self._timer is not None

    def selection_only(self, colours, selected):
        """Classify the transition against the frame the user can currently see."""
        return self._state is not None and self._state[0] == tuple(colours) and self._state[1] != selected

    def set_state(self, colours, selected, led_colour, *, defer=False):
        """Return whether pixels changed synchronously, or an update was queued."""
        colours = tuple(colours)
        state = (colours, selected, led_colour)
        if self.image is None or self._pack is None:
            return False
        if len(colours) != len(SLOTS) or selected not in (None, 1, 2, 3, 4):
            raise ValueError('ACE state requires 4 colours and a slot (1–4 or None)')
        if state == self._target:
            return self.present_pending() if not defer and self._timer is not None else False
        self._target = state
        if not defer:
            return self.present_pending()
        if self._timer is None:
            self._timer = C.lv_timer_create(_present_timer, 1, self._handle)
            if self._timer == ffi.NULL:
                self._timer = None
                self._target = self._state
                _warn_unavailable(self._pack_dir, 'could not allocate ACE update timer')
                return False
        return True

    def _cancel_timer(self):
        if self._timer is not None:
            C.lv_timer_delete(self._timer)
            self._timer = None

    def present_pending(self, flush_input=False):
        """Present a queued state. Idle prebuild calls this on an inactive screen."""
        self._cancel_timer()
        if self.image is None or self._target is None or self._target == self._state:
            return False
        state = self._target
        if flush_input and self._state is not None:
            image = self.image._pointer
            display = C.lv_obj_get_display(image)
            if C.lv_display_get_screen_active(display) == C.lv_obj_get_screen(image):
                # The ring and actions have already been invalidated by the input callback.
                # Flush them before spending time on the composite.
                C.lv_refr_now(display)
        try:
            rects = self._compose(*state)
        except (OSError, ValueError, AttributeError) as exc:
            changed = self._state is not None
            self.image.add_flag(lv.OBJ_FLAG.HIDDEN)
            C.lv_image_set_src(self.image._pointer, ffi.NULL)
            self._drop_frame()
            _warn_unavailable(self._pack_dir, str(exc))
            if changed and self.on_present is not None:
                self.on_present((0, 0, self._pack.width, self._pack.height))
            return changed
        if self._state is None:
            C.lv_image_set_src(self.image._pointer, self._dsc)
            self.image.remove_flag(lv.OBJ_FLAG.HIDDEN)
        elif rects:
            C.lv_image_cache_drop(self._dsc)
            pos = ffi.new('lv_area_t *')
            C.lv_obj_get_coords(self.image._pointer, pos)
            area = ffi.new('lv_area_t *')
            for x, y, right, bottom in rects:
                area.x1, area.y1 = pos.x1 + x, pos.y1 + y
                area.x2, area.y2 = pos.x1 + right - 1, pos.y1 + bottom - 1
                C.lv_obj_invalidate_area(self.image._pointer, area)
        self._state = state
        if self.on_present is not None:
            for rect in rects:
                self.on_present(rect)
        return bool(rects)

    def _dirty(self, colours, selected, led_colour, runs):
        pack = self._pack
        if self._state is None:
            return ((0, 0, pack.width, pack.height),)
        old_colours, old_slot, old_led = self._state
        entries = [pack.spools[slot] for slot, old, new in zip(SLOTS, old_colours, colours) if old != new]
        entries.extend(pack.patches[key] for key in set(_runs(old_colours)).symmetric_difference(runs))
        if (old_slot, old_led) != (selected, led_colour):
            leds = [pack.leds[str(slot)] for slot in (old_slot, selected) if slot is not None]
            if not entries and len(leds) == 2:
                x, y, right, bottom = _union(leds)
                _, ax, ay, aw, ah = leds[0]
                _, bx, by, bw, bh = leds[1]
                # Keep overlapping LEDs and small gaps in one clip.
                if ((ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay) and
                        2 * (right - x) * (bottom - y) >= 3 * (aw * ah + bw * bh)):
                    return tuple(map(_rect, leds))
            entries.extend(leds)
        return (_union(entries),) if entries else ()

    def _compose(self, colours, selected, led_colour):
        pack = self._pack
        runs = _runs(colours)
        rects = self._dirty(colours, selected, led_colour, runs)
        if not rects:
            return ()
        if not self._masks:
            self._masks = _load_masks((*pack.spools.values(), *pack.leds.values()))
        entries = [(pack.patches[run], None) for run in runs]
        entries.extend((pack.spools[slot], _spool_tint(color))
                       for slot, color in zip(SLOTS, colours) if color is not None)
        if selected is not None:
            entries.append((pack.leds[str(selected)], led_colour))
        if len(rects) == 2:
            size = 4 * max((right - x) * (bottom - y) for x, y, right, bottom in rects)
            scratch = pixel_buffer(size) if size >= 65536 else bytearray(size)
        else:
            scratch = None
        for rect in rects:
            self._compose_clip(rect, entries, scratch)
        return rects

    def _compose_clip(self, rect, entries, scratch):
        pack = self._pack
        x, y, right, bottom = rect
        width, height = right - x, bottom - y
        row_bytes = width * 4
        stride = pack.stride
        offsets = range(y * stride + x * 4, bottom * stride + x * 4, stride)
        origin_x, origin_y, edge_x, edge_y = pack.overlay_bounds
        base_width = edge_x - origin_x
        if self._data is None:
            base = self._warm_base
            self._warm_base = None
            if base is None:
                base = _inflate(*pack.base, stride * pack.height)
            if not self._base:
                self._base = _copy_rect(base, stride, origin_x, origin_y, base_width, edge_y - origin_y)
            staging = base
        else:
            # All later dirty regions are contained in the pack's overlay bounds.
            staging = _copy_rect(self._base, base_width * 4, x - origin_x, y - origin_y, width, height, scratch)
        pointer = ffi.from_buffer('uint8_t[]', staging)
        if self._canvas is None:
            holder = lv.canvas(self.image)
            if holder._pointer == ffi.NULL:
                raise ValueError('could not allocate ACE draw canvas')
            holder.add_flag(lv.OBJ_FLAG.HIDDEN)
            self._canvas = holder
        canvas = self._canvas._pointer
        try:
            C.lv_canvas_set_buffer(canvas, pointer, width, height, XRGB)
            layer = ffi.new('lv_layer_t *')
            for entry, color in entries:
                lx, ly, lr, lb = _rect(entry)
                if lx < right and lr > x and ly < bottom and lb > y:
                    _draw(canvas, layer, entry, x, y, color, self._masks.get(entry[0][0]))
        finally:
            # Keep the hidden canvas valid without retaining the staging pixels.
            C.lv_canvas_set_buffer(canvas, _CANVAS_PARK, 1, 1, XRGB)
        if self._data is None:
            self._data, self._pointer = staging, pointer
            self._dsc = _image_dsc(pointer, pack.width, pack.height, XRGB)
        else:
            visible, pixels = memoryview(self._data), memoryview(staging)
            for row, offset in enumerate(offsets):
                start = row * row_bytes
                visible[offset:offset + row_bytes] = pixels[start:start + row_bytes]

    def _drop_frame(self):
        if self._dsc is not None:
            C.lv_image_cache_drop(self._dsc)
        self._data = self._dsc = self._pointer = None
        self._state = None

    def _release(self, _event):
        self._cancel_timer()
        self._drop_frame()
        self._warm_base = None
        self._base, self._masks = b'', {}
        self.image = self._canvas = None
        self._targets.clear()
        self._handle = self.on_select = self.on_present = None

    def destroy(self):
        if self.image is not None:
            self.delete_widgets(self.image)
