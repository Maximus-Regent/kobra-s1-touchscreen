"""Inspect the visible LVGL tree and top-bar ink in the screenshot matrix."""


MIN_TEXT = 18
MIN_TOUCH = 64
MIN_GAP = 16


def intersect(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def dimensions(rect):
    return rect[2] - rect[0], rect[3] - rect[1]


class Layout:
    def __init__(self, lv, main):
        self.lv, self.main = lv, main
        self.size = lv.point()
        self.area = lv.area()
        self.glyph = lv.ffi.new('lv_font_glyph_dsc_t *')
        self.sources = {}
        self.styles = {}
        self.fonts = {}
        self.click_ext = {}
        self.controls = set()
        self.bars = {}
        self.observe_widgets()

    def observe_widgets(self):
        lv, main = self.lv, self.main
        set_text = lv.label.set_text
        set_click_ext = lv.obj.set_ext_click_area
        widget_event = main.widget_event
        hold = main.hold
        topbar = main.App.topbar

        def remember(table, obj, value):
            pointer = obj._pointer
            if pointer not in table:
                main.widget_event(obj, lambda _: table.pop(pointer, None), lv.EVENT_CODE.DELETE)
            table[pointer] = value

        def recorded_text(obj, value):
            remember(self.sources, obj, value)
            return set_text(obj, value)

        def recorded_click_ext(obj, value):
            remember(self.click_ext, obj, value)
            return set_click_ext(obj, value)

        def record_style(name):
            setter = getattr(lv.obj, 'set_style_text_' + name)

            def set_style(obj, value, selector):
                if selector == 0:
                    style = self.styles.get(obj._pointer, {})
                    style[name] = value
                    remember(self.styles, obj, style)
                return setter(obj, value, selector)
            return set_style

        def record_control(obj):
            pointer = obj._pointer
            if pointer not in self.controls:
                self.controls.add(pointer)
                widget_event(obj, lambda _: self.controls.discard(pointer), lv.EVENT_CODE.DELETE)

        def recorded_hold(obj, *args, **kwargs):
            record_control(obj)
            return hold(obj, *args, **kwargs)

        def recorded_event(obj, fn, code):
            if code == lv.EVENT_CODE.CLICKED and isinstance(obj, lv.obj):
                record_control(obj)
            return widget_event(obj, fn, code)

        def recorded_bar(app, *args, **kwargs):
            status = topbar(app, *args, **kwargs)
            parent = kwargs.get('parent') or app.scr
            root = app.scr._pointer
            self.bars[root] = parent, status
            main.widget_event(app.scr, lambda _: self.bars.pop(root, None), lv.EVENT_CODE.DELETE)
            return status

        def record_font(make_font):
            def create(path, size, *args):
                face = make_font(path, size, *args)
                self.fonts[face._pointer] = size
                return face
            return create

        # LVGL's DOTS can mutate the label buffer. Keep the exact input text as in the Round 5 checks.
        lv.label.set_text = recorded_text
        lv.obj.set_ext_click_area = recorded_click_ext
        # Stock host LVGL does not export the inline typed style getters.
        for name in ('font', 'letter_space', 'line_space', 'align'):
            setattr(lv.obj, 'set_style_text_' + name, record_style(name))
        main.widget_event = recorded_event
        main.hold = recorded_hold
        main.App.topbar = recorded_bar
        for name in ('tiny_ttf_create_file', 'tiny_ttf_create_file_ex', 'tiny_ttf_create_data',
                     'tiny_ttf_create_data_ex'):
            if hasattr(lv, name):
                setattr(lv, name, record_font(getattr(lv, name)))

    def children(self, obj):
        return (obj.get_child(index) for index in range(obj.get_child_count()))

    def rect(self, obj, *, content=False):
        (obj.get_content_coords if content else obj.get_coords)(self.area)
        coords = self.area._pointer[0]
        return coords.x1, coords.y1, coords.x2 + 1, coords.y2 + 1

    def visible(self, obj, clip):
        if obj.has_flag(self.lv.OBJ_FLAG.HIDDEN):
            return
        rect = self.rect(obj)
        yield obj, rect, clip
        if not obj.has_flag(self.lv.OBJ_FLAG.OVERFLOW_VISIBLE):
            clip = intersect(rect, clip)
        if min(dimensions(clip)) > 0:
            for child in self.children(obj):
                yield from self.visible(child, clip)

    def is_text(self, obj):
        if not isinstance(obj, self.lv.label):
            return False
        # The fallback Lucide glyphs are private-use characters in a label.
        value = obj.get_text().strip()
        return bool(value) and not all(0xe000 <= ord(char) <= 0xf8ff for char in value)

    def glyph_descent(self, available):
        glyph = self.glyph
        descent = -glyph.ofs_y
        if descent <= available or glyph.resolved_font not in self.fonts or not glyph.box_w:
            return descent
        # Tiny TTF allocates a padded A8 bitmap. Only ink below the clip counts.
        lv = self.lv
        bitmap = lv._lvgl.lv_font_get_glyph_bitmap(glyph, lv.ffi.NULL)
        if bitmap == lv.ffi.NULL:
            return descent
        try:
            buf = lv.ffi.cast('const lv_draw_buf_t *', bitmap)
            for row in range(glyph.box_h - 1, -1, -1):
                pixels = lv.ffi.buffer(buf.data + row * buf.header.stride, glyph.box_w)
                if any(bytes(pixels)):
                    return descent - (glyph.box_h - 1 - row)
            return 0
        finally:
            lv._lvgl.lv_font_glyph_release_draw_data(glyph)

    def label(self, obj, clip, flag):
        lv = self.lv
        value = obj.get_text()
        expected = self.sources.get(obj._pointer, value)
        if value != expected:
            flag('truncation', expected, f'{expected!r} rendered as {value!r}')
        style = {}
        parent = obj
        while parent is not None:
            for key, setting in self.styles.get(parent._pointer, {}).items():
                style.setdefault(key, setting)
            parent = parent.get_parent()
        face = style.get('font')
        if face is None:
            face = lv.font()
            face._pointer = lv.ffi.addressof(lv._lvgl, 'lv_font_montserrat_14')
            font_size = 14
        else:
            font_size = self.fonts.get(face._pointer, face._pointer.line_height)
        if font_size < MIN_TEXT:
            flag('text size', expected, f'{expected!r} uses {font_size} px (min {MIN_TEXT})', MIN_TEXT - font_size)
        # Measure the intended string even when DOTS modified the visible buffer.
        x0, y0, x1, y1 = self.rect(obj, content=True)
        width, height = x1 - x0, y1 - y0
        mode = obj.get_long_mode()
        wrap = mode in (lv.LABEL_LONG_MODE.WRAP.value, lv.LABEL_LONG_MODE.DOTS.value)
        lv.text_get_size(self.size, expected, face, style.get('letter_space', 0),
                         style.get('line_space', 0), width,
                         lv.TEXT_FLAG.NONE if wrap else lv.TEXT_FLAG.EXPAND)
        size = self.size._pointer[0]
        if size.x > width or size.y > height:
            flag('text fit', expected, f'{expected!r} needs {size.x}×{size.y} px, has {width}×{height}',
                 max(size.x - width, size.y - height))

        # Match Round 5's ink bounds so a font's empty ascender/descender space can overhang a container.
        above, below = 0, 0
        last_baseline = y0 + size.y - face._pointer.base_line
        for char in set(expected) - {'\n', ' '}:
            if lv._lvgl.lv_font_get_glyph_dsc(face._pointer, self.glyph, ord(char), 0):
                above = max(above, self.glyph.box_h + self.glyph.ofs_y)
                below = max(below, self.glyph_descent(clip[3] - last_baseline))
        alignment = style.get('align')
        if alignment == lv.TEXT_ALIGN.RIGHT:
            x0 += width - size.x
        elif alignment == lv.TEXT_ALIGN.CENTER:
            x0 += (width - size.x) // 2
        top = y0 + face._pointer.line_height - face._pointer.base_line - above
        bottom = last_baseline + below
        over = max(clip[0] - x0, x0 + size.x - clip[2], clip[1] - top, bottom - clip[3])
        if over > 0:
            flag('text clipping', expected, f'{expected!r} exceeds its visible container by {over} px', over)

    def touch(self, obj, rect, clip, flag):
        lv, pointer = self.lv, obj._pointer
        if obj.has_state(lv.STATE.DISABLED) or not obj.has_flag(lv.OBJ_FLAG.CLICKABLE):
            return
        if pointer not in self.controls:
            return
        x0, y0, x1, y1 = rect
        ext = self.click_ext.get(pointer, 0)
        width, height = dimensions(intersect((x0 - ext, y0 - ext, x1 + ext, y1 + ext), clip))
        if min(width, height) < MIN_TOUCH:
            name = ' / '.join(child.get_text() for child in self.children(obj) if self.is_text(child))
            name = name or f'control at ({x0}, {y0})'
            flag('touch target', name, f'{name!r} has {width}×{height} px (min {MIN_TOUCH}×{MIN_TOUCH})',
                 MIN_TOUCH - min(width, height))

    def topbar(self, app, image, flag):
        if app.scr._pointer not in self.bars:
            return None
        parent, status = self.bars[app.scr._pointer]
        lv = self.lv
        if parent.has_flag(lv.OBJ_FLAG.HIDDEN):
            return None
        top, bottom = self.main.TOP_Y, self.main.TOP_Y + self.main.TOP_H
        threshold = 12 if app.modal_open() else 60
        luminous = image.convert('L').point(lambda value: 255 if value > threshold else 0)
        banner = None
        if app.toast_obj is not None and not app.toast_modal:
            banner = self.rect(app.toast_obj)
        items = []
        dots = []
        status_keys = {obj._pointer for obj in (status or ())}
        status_bounds = []
        for obj in self.children(parent):
            x0, y0, x1, y1 = self.rect(obj)
            if (obj.has_flag(lv.OBJ_FLAG.HIDDEN) or y0 < top or y0 >= bottom or y1 > bottom + 6):
                continue
            if banner and banner[0] <= x0 < x1 <= banner[2]:
                continue
            name = obj.get_text() if self.is_text(obj) else ''
            if obj.has_flag(lv.OBJ_FLAG.CLICKABLE) or obj.get_child_count():
                name = next((child.get_text() for child in self.children(obj) if self.is_text(child)), 'pill')
                items.append((x0, x1, name))
                continue
            crop = luminous.crop((x0, y0, x1, min(y1, bottom)))
            if banner:
                lo, hi = max(0, banner[0] - x0), min(crop.width, banner[2] - x0)
                if lo < hi:
                    crop.paste(0, (lo, 0, hi, crop.height))
            ink = crop.getbbox()
            if ink is None:
                continue
            left, right = x0 + ink[0], x0 + ink[2]
            if obj._pointer in status_keys or (status and x0 == self.rect(status[0])[0]):
                status_bounds.append((left, right))
            elif name.endswith('°'):
                # The nozzle/bed icon and its reading count as a single item.
                icon = max((entry for entry in dots if entry[0] < left), default=None)
                if icon is not None:
                    dots.remove(icon)
                    left = icon[0]
                items.append((left, right, 'temperature'))
            elif not name:
                dots.append((left, right, 'icon'))
            else:
                items.append((left, right, name))
        items.extend(dots)
        if status_bounds:
            items.append((min(left for left, _ in status_bounds), max(right for _, right in status_bounds), 'status'))
        if banner:
            items.append((banner[0], banner[2], 'toast'))
        items.sort()
        gaps = []
        for (_, left_end, left), (right_start, _, right) in zip(items, items[1:]):
            gap = right_start - left_end
            gaps.append(gap)
            if gap < MIN_GAP:
                flag('top-bar spacing', f'{left} → {right}', f'{left!r} to {right!r}: {gap} px (min {MIN_GAP})',
                     MIN_GAP - gap)
        return min(gaps, default=None)

    def check(self, app, image):
        findings = []
        observed = []

        def flag(check, subject, detail, severity=1):
            findings.append(dict(check=check, subject=subject, detail=detail, severity=severity))

        layer = self.lv.layer_top()
        for root in (app.scr, layer):
            root.update_layout()
            for obj, rect, clip in self.visible(root, self.rect(root)):
                if min(dimensions(intersect(rect, clip))) <= 0:
                    continue
                if self.is_text(obj):
                    observed.append(obj.get_text())
                    self.label(obj, clip, flag)
                # The modal catches touches before the background can receive them.
                if root is layer or not app.modal_open():
                    self.touch(obj, rect, clip, flag)
        gap = self.topbar(app, image, flag)
        return observed, findings, {'labels': len(observed), 'topbar_gap_px': gap}
