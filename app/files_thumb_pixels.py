"""Largest embedded PNG to a native-size, opaque Files thumbnail."""

import ctypes as ct
from functools import lru_cache, partial
import logging
from math import isqrt
import os
import re
import time

from files_thumb_layout import BAND, HEIGHT, OUTSIDE, RADIUS, WELL, WIDTH, FallbackPaused, bind_symbol
from pixel_memory import buffer as pixel_buffer, fill


VISIBLE = re.compile(rb'[\x09-\xff]')
TRANSPARENT = re.compile(rb'\x00+')
PARTIAL = re.compile(rb'[\x01-\xfe]+')
DARK_LIMIT = 64
WELL_TARGET = 97  # About 3:1 for a neutral pixel against WELL.
TONE_SHOULDER = 192
LINEAR_MAX = 4096
LINEAR = tuple(round(LINEAR_MAX * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4))
               for v in (i / 255 for i in range(256)))
SRGB = bytes(round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055))
             for v in (i / LINEAR_MAX for i in range(LINEAR_MAX + 1)))
NATIVE_LINEAR = (ct.c_uint16 * len(LINEAR))(*LINEAR)
VENDOR_LIB = '/ac_lib/lib/third_lib'
FALLBACK_CPU_NS = 2_500_000_000
log = logging.getLogger('ui.files')


@lru_cache(maxsize=1)
def native_pixels():
    path = os.environ.get('KOBRA_THUMB_PIXELS_LIB') or os.path.join(
        os.path.dirname(__file__), 'libthumb_pixels.so')
    pointer, uint = ct.c_void_p, ct.c_uint
    try:
        lib = ct.CDLL(path)
        bind_symbol(lib, 'thumb_alpha', (pointer, pointer, uint), None)
        bind_symbol(lib, 'thumb_histogram', (pointer, uint, uint, uint, uint, uint,
                                             pointer, pointer, pointer), None)
        bind_symbol(lib, 'thumb_flatten', (pointer, pointer, uint, uint, uint, uint,
                                           pointer, ct.c_int), None)
        bind_symbol(lib, 'thumb_lift', (pointer, uint, pointer, pointer, pointer,
                                        pointer, uint, uint), None)
        bind_symbol(lib, 'thumb_area', (pointer, pointer) + (uint,) * 8, None)
    except (OSError, AttributeError):
        return None
    return lib


def _address(backing):
    # The caller holds the backing while C is using its address. Immutable
    # bytes are only accepted for source buffers.
    if isinstance(backing, bytes):
        return ct.cast(backing, ct.c_void_p).value
    try:
        return ct.addressof(ct.c_ubyte.from_buffer(backing))
    except (TypeError, ValueError):
        return None


class LanczosScaler:
    def __init__(self):
        self.scale = None
        if not os.path.isdir(VENDOR_LIB):
            return
        lookup = 'libavutil.so.57'
        try:
            self.util = ct.CDLL(os.path.join(VENDOR_LIB, lookup), mode=ct.RTLD_GLOBAL)
            pix_fmt = bind_symbol(self.util, 'av_get_pix_fmt', (ct.c_char_p,), ct.c_int)
            self.bgra = pix_fmt(b'bgra')
            if self.bgra < 0:
                raise AttributeError('av_get_pix_fmt did not recognize bgra', name='av_get_pix_fmt')
            lookup = 'libswscale.so.6'
            scale = ct.CDLL(os.path.join(VENDOR_LIB, lookup))
            context_args = (ct.c_int,) * 7 + (ct.c_void_p,) * 3
            try:
                self.create = bind_symbol(scale, 'sws_getContext', context_args, ct.c_void_p)
            except AttributeError:
                cached = bind_symbol(scale, 'sws_getCachedContext',
                                     (ct.c_void_p,) + context_args, ct.c_void_p)
                self.create = partial(cached, None)
                log.info('Files scaler using sws_getCachedContext')
            self.free = bind_symbol(scale, 'sws_freeContext', (ct.c_void_p,), None)
            planes, strides = ct.POINTER(ct.c_void_p), ct.POINTER(ct.c_int)
            self.resize = bind_symbol(scale, 'sws_scale',
                                      (ct.c_void_p, planes, strides, ct.c_int, ct.c_int, planes, strides),
                                      ct.c_int)
        except (OSError, AttributeError) as error:
            log.warning('Files scaler lookup %s failed (%s %r); area fallback limited to visible tiles',
                        getattr(error, 'name', None) or lookup, type(error).__name__, error, exc_info=True)
        else:
            self.scale = scale

    def downscale(self, pixels, sw, sh, w, h, *, visible=None):
        if self.scale is not None:
            try:
                return self._downscale_native(pixels, sw, sh, w, h)
            except (OSError, AttributeError, RuntimeError, ValueError) as error:
                self.scale = None
                log.warning('Files native scaler failed (%s %r); area fallback limited to visible tiles',
                            type(error).__name__, error, exc_info=True)
        if visible is None:
            return None
        deadline = time.thread_time_ns() + FALLBACK_CPU_NS

        def checkpoint():
            time.sleep(0)
            if not visible():
                raise FallbackPaused
            if time.thread_time_ns() >= deadline:
                raise TimeoutError('Files area scaler reached its per-tile CPU budget')

        checkpoint()
        return area_downscale(pixels, sw, sh, w, h, checkpoint=checkpoint)

    def _downscale_native(self, pixels, sw, sh, w, h):
        context = self.create(sw, sh, self.bgra, w, h, self.bgra, 0x200 | 0x40000, None, None, None)
        if not context:
            raise ValueError('sws_getContext could not allocate a Lanczos scaler')
        try:
            # libswscale may read a few padding bytes beyond the input rows.
            size = sw * sh * 4
            if len(pixels) < size + 64:
                padded = pixel_buffer(size + 64)
                padded[:size] = memoryview(pixels)[:size]
                pixels = padded
            source = (ct.c_byte * len(pixels)).from_buffer(pixels)
            backing = pixel_buffer(w * h * 4 + 64)
            output = (ct.c_byte * len(backing)).from_buffer(backing)
            src_planes = (ct.c_void_p * 4)(ct.addressof(source))
            dst_planes = (ct.c_void_p * 4)(ct.addressof(output))
            src_stride = (ct.c_int * 4)(sw * 4)
            dst_stride = (ct.c_int * 4)(w * 4)
            rows = self.resize(context, src_planes, src_stride, 0, sh, dst_planes, dst_stride)
            if rows != h:
                raise ValueError('sws_scale returned a partial image')
            return memoryview(backing)[:w * h * 4]
        finally:
            self.free(context)


def _area_axis(channel, width, height, size, *, horizontal, checkpoint, kernel=None):
    """Average the exact source coverage of each destination pixel along one axis."""
    original = width if horizontal else height
    if original == size:
        return channel
    count = size * (height if horizontal else width)
    output = pixel_buffer(count) if count >= 65536 else bytearray(count)
    pitch = size if horizontal else width
    if (kernel is not None and 0 < size < original <= 0xffffff and
            size * original <= 0xffffffff):
        function, address, step, component = kernel
        if address:
            dst = _address(output)
            rows = height if horizontal else size
            for start in range(0, rows, 16):
                if checkpoint is not None:
                    checkpoint()
                function(dst, address, width, height, size, step, component, horizontal,
                         start, min(rows, start + 16))
            return output
    stride = 1 if horizontal else width
    offsets = range(0, width * height, width) if horizontal else range(width)
    spans = []
    for index in range(size):
        first, skipped = divmod(index * original, size)
        last, tail = divmod((index + 1) * original, size)
        spans.append((first * stride, last * stride, size - skipped, tail))

    def average(offset, span):
        first, last, head, tail = span
        start, stop = offset + first, offset + last
        total = head * channel[start] + size * sum(channel[start + stride:stop:stride])
        if tail:
            total += tail * channel[stop]
        return (total + original // 2) // original

    if horizontal:
        rows = ((average(offset, span) for span in spans) for offset in offsets)
    else:
        rows = ((average(offset, span) for offset in offsets) for span in spans)
    for index, row in enumerate(rows):
        if checkpoint is not None and index % 16 == 0:
            checkpoint()
        output[index * pitch:(index + 1) * pitch] = bytes(row)
    return output


def area_downscale(pixels, sw, sh, w, h, *, checkpoint=None):
    """Bounded separable area filter for BGRA, with no optional libraries."""
    size = w * h * 4
    result = pixel_buffer(size) if size >= 65536 else bytearray(size)
    source = memoryview(pixels)
    target = memoryview(result)
    lib = native_pixels()
    address = (_address(pixels) if lib is not None and source.format == 'B' and
               0 < sw * sh * 4 <= min(len(source), 4 * 1024 * 1024) else None)
    horizontal = w * sh <= sw * h
    for component in range(4):
        channel = source[component:sw * sh * 4:4]
        kernel = (lib.thumb_area, address, 4, component) if address else None
        first = _area_axis(channel, sw, sh, w if horizontal else h, horizontal=horizontal,
                           checkpoint=checkpoint, kernel=kernel)
        if kernel is not None and first is not channel:
            kernel = (lib.thumb_area, _address(first), 1, 0)
        channel = _area_axis(first, w if horizontal else sw, sh if horizontal else h,
                             h if horizontal else w, horizontal=not horizontal,
                             checkpoint=checkpoint, kernel=kernel)
        target[component::4] = channel
    if checkpoint is not None:
        checkpoint()
    return result


_converter = None


def native_scaler():
    global _converter
    if _converter is None:
        _converter = LanczosScaler()
    return _converter


def convert(raw, sw, sh, *, width=WIDTH, height=HEIGHT, band=BAND, radius=RADIUS,
            background=WELL, outside=OUTSIDE, visible=None, checkpoint=None, mapped=False):
    def check():
        if checkpoint is not None and not checkpoint():
            raise FallbackPaused

    check()
    pixels = memoryview(raw).cast('B')
    lib = native_pixels()
    address = (_address(raw) if lib is not None and sw > 0 and sh > 0 and
               len(pixels) == sw * sh * 4 <= 4 * 1024 * 1024 else None)
    well, outside = _bgrx(background), _bgrx(outside)
    content_height = height - band
    # Scan only alpha for the crop. Compositing onto the final background
    # before resampling gives hidden RGB zero weight, including at soft edges.
    with pixel_buffer(sw * sh) as alpha:
        alpha_view = memoryview(alpha)
        try:
            if address:
                target = _address(alpha)
                for start in range(0, len(alpha), 4096):
                    check()
                    lib.thumb_alpha(target + start, address + start * 4, min(4096, len(alpha) - start))
            else:
                copy_alpha(alpha_view, pixels, check)
            bounds = _alpha_box(alpha_view, sw, check)
            first = VISIBLE.search(alpha).start() if address and bounds is not None else None
        finally:
            alpha_view.release()
    result = pixel_buffer(width * height * 4)
    fill(result, well)
    if bounds is not None:
        crop = _crop_box(bounds, sw, sh, width, content_height)
        native = (lib, address, first) if address else None
        flat, curve = _flatten(pixels, sw, crop, well, check, native=native)
        cw, ch = crop[2] - crop[0], crop[3] - crop[1]
        nw, nh = cw, ch
        if cw > width or ch > content_height:
            if cw * content_height >= ch * width:
                nw, nh = width, max(1, (ch * width + cw // 2) // cw)
            else:
                nw, nh = max(1, (cw * content_height + ch // 2) // ch), content_height
            check()
            flat = native_scaler().downscale(flat, cw, ch, nw, nh, visible=visible)
            if flat is None:
                return None
        check()
        if curve is not None:
            flat_address = _address(flat) if lib is not None else None
            if flat_address:
                size = nw * nh
                for start in range(0, size, 1024):
                    check()
                    lib.thumb_lift(flat_address + start * 4, min(1024, size - start), well, curve,
                                   NATIVE_LINEAR, SRGB, TONE_SHOULDER, LINEAR_MAX)
            else:
                _lift_dark(flat, nw * nh, well, curve, check)
        _canvas(result, flat, nw, nh, width, content_height)
    _corners(result, width, height, radius, outside)
    check()
    return result if mapped else bytes(result)


def _bgrx(value):
    return (_rgb(value) | 0xFF000000).to_bytes(4, "little")


def _rgb(value):
    if isinstance(value, str):
        value = int(value.removeprefix("#"), 16)
    if not isinstance(value, int) or not 0 <= value <= 0xFFFFFF:
        raise ValueError("expected an RRGGBB color")
    return value


def _alpha_box(alpha, width, check=lambda: None):
    first = VISIBLE.search(alpha)
    if first is None:
        return None
    y0 = first.start() // width
    y1 = len(alpha) // width
    while VISIBLE.search(alpha[(y1 - 1) * width:y1 * width]) is None:
        if y1 % 16 == 0:
            check()
        y1 -= 1
    x0, x1 = width, 0
    for y in range(y0, y1):
        if y % 16 == 0:
            check()
        row = y * width
        # A row view kept by a cancellation traceback would pin the
        # mapping while convert() tries to close it.
        edge = VISIBLE.search(alpha, row, row + width)
        if edge is not None:
            x0 = min(x0, edge.start() - row)
            x1 = max(x1, width - VISIBLE.search(bytes(alpha[row:row + width])[::-1]).start())
    return x0, y0, x1, y1


def _crop_box(box, sw, sh, w, h):
    x0, y0, x1, y1 = box
    pad = (6 * max(x1 - x0, y1 - y0) + 99) // 100
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(sw, x1 + pad), min(sh, y1 + pad)
    cw, ch = x1 - x0, y1 - y0
    if cw <= w and ch <= h:
        return x0, y0, x1, y1
    if cw * h < ch * w:
        extent = min(sw, (ch * w + h - 1) // h)
        x0 = min(max(0, (x0 + x1 - extent) // 2), sw - extent)
        x1 = x0 + extent
    elif cw * h > ch * w:
        extent = min(sh, (cw * h + w - 1) // w)
        y0 = min(max(0, (y0 + y1 - extent) // 2), sh - extent)
        y1 = y0 + extent
    return x0, y0, x1, y1


def copy_alpha(alpha, pixels, check=lambda: None):
    for start in range(0, len(alpha), 4096):
        check()
        end = min(start + 4096, len(alpha))
        alpha[start:end] = pixels[start * 4 + 3:end * 4:4]


def _luminance(b, g, r):
    return (722 * b + 7152 * g + 2126 * r) / 10000


def _shade(pixels, i):
    b, g, r = pixels[i], pixels[i + 1], pixels[i + 2]
    return b if b == g == r else SRGB[round(_luminance(LINEAR[b], LINEAR[g], LINEAR[r]))]


def _dark_curve(pixels, alpha, width, check):
    # Favor the opaque silhouette. For translucent plates, weight by coverage.
    opaque, covered = [0] * 256, [0] * 256
    stride = max(1, min(8, isqrt(len(alpha) // 1024)))
    columns = min(width, stride)
    for row, start in enumerate(range(0, len(alpha), stride * width)):
        check()
        # Vary the column phase so thin vertical features do not miss the grid.
        for index in range(start + row % columns, start + width, columns):
            a = alpha[index]
            if a >= 9:
                shade = _shade(pixels, index * 4)
                if a == 255:
                    opaque[shade] += 1
                else:
                    covered[shade] += a
    return _tone_curve(opaque if any(opaque) else covered,
                       lambda: _shade(pixels, VISIBLE.search(alpha).start() * 4))


def _tone_curve(histogram, first_shade):
    weight = sum(histogram)
    if not weight:
        # A tiny, sparse silhouette can fall between all sample positions.
        median = first_shade()
    else:
        halfway = (weight + 1) // 2
        for median, count in enumerate(histogram):
            halfway -= count
            if halfway <= 0:
                break
    if median >= DARK_LIMIT:
        return None

    # A monotone ramp maps the median toward the target and tapers to identity
    # at the shoulder. Shadows keep their ordering and highlights keep detail.
    span = TONE_SHOULDER - median
    lift = WELL_TARGET - median
    return bytes(value + (lift * max(0, TONE_SHOULDER - value) + span // 2) // span
                 for value in range(256))


def _flatten(pixels, source_width, box, well, check, *, native=None):
    x0, y0, x1, y1 = box
    pitch = source_width * 4
    row_bytes = (x1 - x0) * 4
    size = row_bytes * (y1 - y0)
    crop = pixel_buffer(size + 64)  # libswscale requires up to 64 bytes of end padding.
    if native is not None:
        lib, source, first = native
        source += y0 * pitch + x0 * 4
        width, height = x1 - x0, y1 - y0
        stride = max(1, min(8, isqrt(width * height // 1024)))
        samples = (height + stride - 1) // stride
        histogram = (ct.c_uint32 * 512)()
        for row in range(0, samples, 16):
            check()
            lib.thumb_histogram(source, pitch, width, stride, row, min(samples, row + 16),
                                histogram, NATIVE_LINEAR, SRGB)
        opaque = histogram[:256]
        curve = _tone_curve(opaque if any(opaque) else histogram[256:], lambda: _shade(pixels, first * 4))
        target = _address(crop)
        count = width * height
        for start in range(0, count, 4096):
            check()
            lib.thumb_flatten(target, source, pitch, width, start, min(4096, count - start), well,
                              curve is not None)
        return crop, curve
    view = memoryview(crop)
    for row, yy in enumerate(range(y0 * pitch, y1 * pitch, pitch)):
        if row % 16 == 0:
            check()
        view[row * row_bytes:(row + 1) * row_bytes] = pixels[yy + x0 * 4:yy + x1 * 4]
    with pixel_buffer(size // 4) as alpha:
        with memoryview(alpha) as alpha_view:
            copy_alpha(alpha_view, view[:size], check)
        curve = _dark_curve(crop, alpha, x1 - x0, check)
        transparent = well[:3] + (b'\0' if curve is not None else b'\xff')
        for run_number, run in enumerate(TRANSPARENT.finditer(alpha)):
            if run_number % 32 == 0:
                check()
            a, b = run.span()
            fill(view[a * 4:b * 4], transparent)
        wb, wg, wr = well[:3]
        for run_number, run in enumerate(PARTIAL.finditer(alpha)):
            if run_number % 32 == 0:
                check()
            start, stop = run.span()
            for i in range(start * 4, stop * 4, 4):
                if i % 4096 == 0:
                    check()
                a = crop[i + 3]
                inverse = 255 - a
                crop[i] = (a * crop[i] + inverse * wb + 127) // 255
                crop[i + 1] = (a * crop[i + 1] + inverse * wg + 127) // 255
                crop[i + 2] = (a * crop[i + 2] + inverse * wr + 127) // 255
    if curve is None:
        fill(view[3:size:4], b'\xff')
    return crop, curve


def _lift_dark(pixels, size, well, curve, check):
    # RGB was filtered against the well alongside independent alpha coverage.
    # Recover the covered colour, lift it, then composite it with the same coverage.
    bases = well[:3]

    @lru_cache(maxsize=256)
    def lift(b, g, r):
        if b == g == r:
            return bytes((curve[b],)) * 3
        blue, green, red = LINEAR[b], LINEAR[g], LINEAR[r]
        peak = max(blue, green, red)
        luma = _luminance(blue, green, red)
        shade = SRGB[round(luma)]
        if shade >= TONE_SHOULDER:
            return bytes((b, g, r))
        target = LINEAR[curve[shade]]
        # Scale linear RGB together. If the peak would clip, use the most
        # chroma that fits between target luma and white without rotating hue.
        gain = min(target / luma, (LINEAR_MAX - target) / (peak - luma))
        return bytes(SRGB[round(target + (channel - luma) * gain)] for channel in (blue, green, red))

    for i in range(0, size * 4, 4):
        if i % 4096 == 0:
            check()
        alpha = pixels[i + 3]
        if not alpha:
            pixels[i:i + 4] = well
            continue
        inverse = 255 - alpha
        if inverse:
            covered = [min(255, max(0, (pixels[i + channel] * 255 - inverse * base + alpha // 2) // alpha))
                       for channel, base in enumerate(bases)]
            colours = lift(*covered)
            for channel, base in enumerate(bases):
                pixels[i + channel] = (alpha * colours[channel] + inverse * base + 127) // 255
        else:
            pixels[i:i + 3] = lift(pixels[i], pixels[i + 1], pixels[i + 2])
        pixels[i + 3] = 255


def _canvas(canvas, pixels, sw, sh, w, h):
    left, top = (w - sw) // 2, (h - sh) // 2
    for row in range(sh):
        start = ((row + top) * w + left) * 4
        canvas[start:start + sw * 4] = pixels[row * sw * 4:(row + 1) * sw * 4]


def _corners(pixels, w, h, radius, outside):
    r = min(radius, w // 2, h // 2)
    offsets = (1, 3, 5, 7)
    limit = (8 * r) ** 2
    for y in range(r):
        for x in range(r):
            # Distances are expressed in eighths of a pixel.
            if (8 * (r - x)) ** 2 + (8 * (r - y)) ** 2 <= limit:
                continue
            coverage = sum(
                (8 * (r - x) - sx) ** 2 + (8 * (r - y) - sy) ** 2 <= limit
                for sx in offsets for sy in offsets
            )
            for xx, yy in ((x, y), (w - 1 - x, y), (x, h - 1 - y), (w - 1 - x, h - 1 - y)):
                i = (yy * w + xx) * 4
                for c in range(3):
                    pixels[i + c] = (coverage * pixels[i + c] + (16 - coverage) * outside[c] + 8) // 16


