"""Measure label ink with the same glyphs and line breaks as host LVGL."""

from cffi import FFI
from PIL import Image, ImageChops


def intersect(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def dimensions(rect):
    return rect[2] - rect[0], rect[3] - rect[1]


class Ink:
    def __init__(self, glyphs):
        left, top, right, bottom = zip(*(bounds for bounds, _ in glyphs))
        self.rect = min(left), min(top), max(right), max(bottom)
        x, y, _, _ = self.rect
        self.mask = Image.new('1', dimensions(self.rect))
        for (gx, gy, _, _), mask in glyphs:
            self.mask.paste(1, (gx - x, gy - y, gx - x + mask.width, gy - y + mask.height), mask)

    def crop(self, rect):
        x, y, _, _ = self.rect
        x0, y0, x1, y1 = rect
        return self.mask.crop((x0 - x, y0 - y, x1 - x, y1 - y))

    def overlap_rect(self, other, rect):
        mask = self.crop(rect)
        if other is not None:
            mask = ImageChops.logical_and(mask, other.crop(rect))
        bounds = mask.getbbox()
        if bounds is None:
            return None
        x0, y0, x1, y1 = bounds
        return rect[0] + x0, rect[1] + y0, rect[0] + x1, rect[1] + y1


def is_text_marker(char):
    # LVGL skips these layout markers, including on fonts that define a glyph for them.
    return (char < 0x20 or char in (0x061C, 0x115F, 0x1160, 0xFEFF, 0xF8FF) or
            0x180B <= char <= 0x180E or 0x200B <= char <= 0x200F or
            0x2028 <= char <= 0x202F or 0x205F <= char <= 0x206F)


class TextInk:
    def __init__(self, lv, fonts):
        self.lv, self.fonts = lv, fonts
        self.draw = lv.ffi.new('lv_draw_label_dsc_t *')
        self.glyph = lv.ffi.new('lv_font_glyph_dsc_t *')
        self.size = lv.ffi.new('lv_point_t *')
        self.masks = {}
        self.missing = set()
        # scripts/build-host-lvgl.sh checks both private signatures against the pinned headers.
        self.ffi = FFI()
        self.ffi.cdef('uint32_t lv_text_get_next_line(const char *, uint32_t, const void *, '
                      'int32_t, int32_t, int32_t *, int);'
                      'int32_t lv_obj_get_ext_draw_size(const void *);')
        self.lib = self.ffi.dlopen(lv._library_path)
        breaker_type = self.ffi.typeof('uint32_t (*)(const char *, uint32_t, const void *, '
                                      'int32_t, int32_t, int32_t *, int)')
        if self.ffi.typeof(self.lib.lv_text_get_next_line) != breaker_type:
            raise RuntimeError('LVGL line breaker cdef differs from the pinned host signature')

    def native_pointer(self, pointer):
        return self.ffi.cast('const void *', int(self.lv.ffi.cast('uintptr_t', pointer)))

    def ext_draw_size(self, obj):
        return self.lib.lv_obj_get_ext_draw_size(self.native_pointer(obj._pointer))

    def glyph_mask(self):
        lv, glyph = self.lv, self.glyph
        w, h = glyph.box_w, glyph.box_h
        tiny_ttf = glyph.format == lv.FONT_GLYPH_FORMAT.A8.value
        pixel_format = lv.COLOR_FORMAT.A8.value
        if tiny_ttf:
            scratch = lv.ffi.NULL  # Tiny TTF owns its cached draw buffer.
        else:
            # LVGL expands the built-in Montserrat font from packed A4 into A8.
            assert glyph.format == lv.FONT_GLYPH_FORMAT.A4.value, glyph.format
            scratch = lv._lvgl.lv_draw_buf_create(w, h, pixel_format, 0)
            assert scratch != lv.ffi.NULL, 'could not allocate glyph buffer'
        try:
            bitmap = lv._lvgl.lv_font_get_glyph_bitmap(glyph, scratch)
            assert bitmap != lv.ffi.NULL, 'could not read glyph bitmap'
            buf = lv.ffi.cast('const lv_draw_buf_t *', bitmap)
            assert buf.header.cf == pixel_format, buf.header.cf
            assert buf.header.w == w and buf.header.h == h, (w, h, buf.header.w, buf.header.h)
            stride = buf.header.stride
            assert stride >= w and buf.data_size >= stride * h, (w, h, stride, buf.data_size)
            pixels = bytes(lv.ffi.buffer(buf.data, stride * h))
            return Image.frombytes('L', (w, h), pixels, 'raw', 'L', stride, 1)
        finally:
            lv._lvgl.lv_font_glyph_release_draw_data(glyph)
            if scratch != lv.ffi.NULL:
                lv._lvgl.lv_draw_buf_destroy(scratch)

    def measure(self, obj, value, expected, rect, wrap):
        self.missing.clear()
        lv, lib, draw = self.lv, self.lv._lvgl, self.draw
        lib.lv_draw_label_dsc_init(draw)
        lib.lv_obj_init_draw_label_dsc(obj._pointer, 0, draw)
        if draw.opa <= 2:  # LV_OPA_MIN
            return None
        face = draw.font
        flags = lv.TEXT_FLAG.NONE.value if wrap else lv.TEXT_FLAG.EXPAND.value
        x, y, right, _ = rect
        width = right - x
        lib.lv_text_get_size(self.size, expected.encode(), face, draw.letter_space, draw.line_space, width, flags)
        baseline = y + face.line_height - face.base_line
        source = value.encode()
        text = self.ffi.new('char[]', source)
        font = self.native_pointer(face)
        align = lib.lv_obj_calculate_style_text_align(obj._pointer, 0, source)
        offset = 0
        glyphs = []
        while offset < len(source):
            count = self.lib.lv_text_get_next_line(text + offset, len(source) - offset, font,
                                                   draw.letter_space, width, self.ffi.NULL, flags)
            assert count > 0, 'LVGL line breaker did not consume text'
            end = offset + count
            # LVGL's width and advance routines look at the following codepoint for kerning.
            following = source[end:end + 4].decode(errors='ignore')[:1]
            pen = x
            if align != lv.TEXT_ALIGN.LEFT.value:
                space = width - lib.lv_text_get_width_with_flags(source[offset:], count, face,
                                                                 draw.letter_space, flags)
                pen += int(space / 2) if align == lv.TEXT_ALIGN.CENTER.value else space
            letters = list(map(ord, source[offset:end].decode() + (following or '\0')))
            for char, next_char in zip(letters, letters[1:]):
                advance = lib.lv_font_get_glyph_width(face, char, next_char)
                glyph = self.glyph
                found = not is_text_marker(char) and lib.lv_font_get_glyph_dsc(face, glyph, char, 0)
                if not is_text_marker(char) and (not found or glyph.is_placeholder):
                    self.missing.add(char)
                if found and not glyph.is_placeholder and glyph.box_h > 0 and glyph.box_w > 0:
                    # The app retains each loaded face for the life of the renderer.
                    key = glyph.resolved_font, glyph.gid.index, draw.opa
                    if key not in self.masks:
                        mask = self.glyph_mask()
                        # Ignore alpha that LVGL's software blender treats as transparent.
                        minimum = 1 if draw.opa >= 253 else (256 + draw.opa - 1) // draw.opa
                        mask = mask.point([255 if alpha >= minimum else 0 for alpha in range(256)], '1')
                        bounds = mask.getbbox()
                        self.masks[key] = (bounds, mask.crop(bounds)) if bounds else None
                    if cached := self.masks[key]:
                        (x0, y0, x1, y1), mask = cached
                        gx = pen + glyph.ofs_x
                        gy = baseline - glyph.box_h - glyph.ofs_y
                        glyphs.append(((gx + x0, gy + y0, gx + x1, gy + y1), mask))
                if advance:
                    pen += advance + draw.letter_space
            offset = end
            baseline += face.line_height + draw.line_space
        return Ink(glyphs) if glyphs else None
