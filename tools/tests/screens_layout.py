"""Inspect the visible LVGL tree and top-bar ink in the screenshot matrix."""

from dataclasses import dataclass
from itertools import combinations

from PIL import Image, ImageDraw

from screens_composition import observe_composition
from screens_ink import Ink, TextInk, dimensions, intersect


MIN_TEXT = 18
MIN_TOUCH = 64
MIN_GAP = 16


@dataclass
class Widget:
    path: tuple
    name: str
    rect: tuple
    kind: str
    mask: Ink | None = None


class Layout:
    def __init__(self, lv, main):
        self.lv, self.main = lv, main
        self.area = lv.area()
        self.image_draw = lv.ffi.new('lv_draw_image_dsc_t *')
        self.box_draw = lv.ffi.new('lv_draw_rect_dsc_t *')
        self.sources = {}
        self.fonts = {}
        self.ink = TextInk(lv, self.fonts)
        self.controls = set()
        self.overlap_exemptions = {}
        self.bars = {}
        self.observe_widgets()
        observe_composition(self, main)

    def observe_widgets(self):
        lv, main = self.lv, self.main
        set_text = lv.label.set_text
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

    def draw_rect(self, obj, rect):
        ext = self.ink.ext_draw_size(obj)
        x0, y0, x1, y1 = rect
        return x0 - ext, y0 - ext, x1 + ext, y1 + ext

    def visible(self, obj, clip):
        if obj.has_flag(self.lv.OBJ_FLAG.HIDDEN):
            return
        rect = self.rect(obj)
        yield obj, rect, clip
        # LVGL lets children draw through the parent's extended draw area.
        if obj.has_flag(self.lv.OBJ_FLAG.OVERFLOW_VISIBLE):
            rect = self.draw_rect(obj, rect)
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

    def label(self, obj, clip, flag, *, check_glyphs=False):
        lv = self.lv
        value = obj.get_text()
        expected = self.sources.get(obj._pointer, value)
        if value != expected:
            flag('truncation', expected, f'{expected!r} rendered as {value!r}')
        rect = self.rect(obj, content=True)
        mode = obj.get_long_mode()
        wrap = mode in (lv.LABEL_LONG_MODE.WRAP.value, lv.LABEL_LONG_MODE.DOTS.value)
        ink = self.ink.measure(obj, value, expected, rect, wrap)
        draw = self.ink.draw
        if draw.opa <= 2:
            return None
        if check_glyphs and self.ink.missing:
            codes = ', '.join(f'U+{cp:04X}' for cp in sorted(self.ink.missing))
            flag('missing glyph', expected, f'{expected!r} has unavailable glyphs {codes}', len(self.ink.missing))
        face = draw.font
        font_size = self.fonts.get(face, face.line_height)
        if font_size < MIN_TEXT:
            flag('text size', expected, f'{expected!r} uses {font_size} px (min {MIN_TEXT})', MIN_TEXT - font_size)
        width, height = dimensions(rect)
        size = self.ink.size
        if size.x > width or size.y > height:
            flag('text fit', expected, f'{expected!r} needs {size.x}×{size.y} px, has {width}×{height}',
                 max(size.x - width, size.y - height))
        if ink is not None:
            own_clip = self.draw_rect(obj, self.rect(obj)) if wrap else rect
            clip = intersect(own_clip, clip)
            x0, y0, x1, y1 = ink.rect
            edges = zip(('left', 'top', 'right', 'bottom'),
                        (clip[0] - x0, clip[1] - y0, x1 - clip[2], y1 - clip[3]))
            clipped = {edge: pixels for edge, pixels in edges if pixels > 0}
            if clipped:
                detail = ', '.join(f'{pixels} px {edge}' for edge, pixels in clipped.items())
                flag('text clipping', expected, f'{expected!r} clips at its visible container ({detail})',
                     max(clipped.values()), clipped=clipped)
        return ink, clip

    def is_control(self, obj):
        return obj._pointer in self.controls or isinstance(obj, self.lv.button)

    def hit_box(self, obj, clip):
        lv = self.lv
        if obj.has_state(lv.STATE.DISABLED) or not obj.has_flag(lv.OBJ_FLAG.CLICKABLE):
            return None
        if not self.is_control(obj):
            return None
        obj.get_click_area(self.area)
        bounds = self.area._pointer[0]
        return intersect((bounds.x1, bounds.y1, bounds.x2 + 1, bounds.y2 + 1), clip)

    def control_name(self, obj, rect):
        name = ' / '.join(child.get_text() for child in self.children(obj) if self.is_text(child))
        return name or f'control at ({rect[0]}, {rect[1]})'

    def touch(self, name, hit_box, flag):
        width, height = dimensions(hit_box)
        if min(width, height) < MIN_TOUCH:
            flag('touch target', name, f'{name!r} has {width}×{height} px (min {MIN_TOUCH}×{MIN_TOUCH})',
                 MIN_TOUCH - min(width, height))

    def image_mask(self, obj, src, rect):
        """Use the source alpha on the untransformed in-memory icons and images."""
        lv = self.lv
        if lv._lvgl.lv_image_src_get_type(src) != lv.IMAGE_SRC.VARIABLE.value:
            return None
        source = lv.ffi.cast('const lv_image_dsc_t *', src)
        header = source.header
        size = header.w, header.h
        if (dimensions(rect) != size or obj.get_rotation() or obj.get_offset_x() or obj.get_offset_y()
                or obj.get_scale_x() != 256 or obj.get_scale_y() != 256):
            return None
        if header.cf not in (lv.COLOR_FORMAT.A8.value, lv.COLOR_FORMAT.ARGB8888.value):
            return None
        pixels = bytes(lv.ffi.buffer(source.data, source.data_size))
        if header.cf == lv.COLOR_FORMAT.A8.value:
            alpha = Image.frombytes('L', size, pixels, 'raw', 'L', header.stride, 1)
        else:
            alpha = Image.frombytes('RGBA', size, pixels, 'raw', 'BGRA', header.stride, 1).getchannel('A')
        return alpha.point([0] + [255] * 255, '1')

    def painted(self, obj, path, rect, clip):
        lv, mask = self.lv, None
        lib = lv._lvgl
        if isinstance(obj, lv.image):
            lib.lv_draw_image_dsc_init(self.image_draw)
            lib.lv_obj_init_draw_image_dsc(obj._pointer, 0, self.image_draw)
            src = obj.get_src()
            if src == lv.ffi.NULL or self.image_draw.opa <= 2:
                return None
            kind = 'image'
            mask = self.image_mask(obj, src, rect)
        elif type(obj) is lv.obj:
            draw = self.box_draw
            lib.lv_draw_rect_dsc_init(draw)
            lib.lv_obj_init_draw_rect_dsc(obj._pointer, 0, draw)
            border = draw.border_width if draw.border_opa > 2 else 0
            if draw.bg_opa <= 2 and not border:
                return None
            kind = 'decorative box'
            if draw.radius or draw.bg_opa <= 2:
                width, height = dimensions(rect)
                radius = min(draw.radius, width // 2, height // 2)
                mask = Image.new('1', (width, height))
                ImageDraw.Draw(mask).rounded_rectangle(
                    (0, 0, width - 1, height - 1), radius, fill=int(draw.bg_opa > 2),
                    outline=int(draw.bg_opa > 2 or bool(border)), width=border or 1)
        else:
            return None
        if mask is not None:
            if mask.getbbox() is None:
                return None
            mask = Ink([(rect, mask)])
        return Widget(path, f'{kind} at ({rect[0]}, {rect[1]})', intersect(rect, clip), kind, mask)

    def allow_overlap(self, first, second, reason, *, within=None):
        """Allow two live widgets to overlap, optionally only inside a live region.

        within() returns absolute LVGL bounds at audit time, after layout settles.
        """
        assert reason.strip() and len(reason.splitlines()) == 1, 'Provide one line explaining the overlap'
        pair = frozenset((first._pointer, second._pointer))
        if pair in self.overlap_exemptions:
            return
        self.overlap_exemptions[pair] = reason, within
        for obj in (first, second):
            self.main.widget_event(obj, lambda _: self.overlap_exemptions.pop(pair, None),
                                   self.lv.EVENT_CODE.DELETE)

    def overlap(self, first, second, flag, *, cross_layer=False):
        a, b = first.path[-1], second.path[-1]
        if a == b:
            return
        # Contents are expected on their own control or background. An image
        # can itself be obscured by its contents, so still test that pair.
        if ((a in second.path and first.kind != 'image') or
                (b in first.path and second.kind != 'image')):
            return
        common = intersect(first.rect, second.rect)
        if min(dimensions(common)) <= 0:
            return
        exemption = self.overlap_exemptions.get(frozenset((a, b)))
        if exemption and exemption[1] is None:
            return
        if first.mask is not None:
            common = first.mask.overlap_rect(second.mask, common)
        elif second.mask is not None:
            common = second.mask.overlap_rect(None, common)
        if common is None or (exemption and intersect(common, exemption[1]()) == common):
            return
        names = sorted((first.name, second.name))
        flag('layer overlap' if cross_layer else 'widget overlap', ' / '.join(names),
             f'{first.name!r} {first.kind} overlaps {second.name!r} {second.kind} at {common}',
             min(dimensions(common)))

    def overlaps(self, entries, flag):
        for first, second in combinations(entries, 2):
            if not first.kind == second.kind == 'decorative box':
                self.overlap(first, second, flag)

    def layer_overlaps(self, entries, controls, flag):
        """A non-modal layer may cover decoration but must leave screen targets clear."""
        layer_controls = {entry.path[-1]: entry.rect for entry in entries if entry.kind == 'hit box'}
        for entry in entries:
            # Report a layer control once if its hit box already includes this painted child.
            if entry.kind != 'hit box' and any(
                    key in layer_controls and intersect(entry.rect, layer_controls[key]) == entry.rect
                    for key in entry.path[:-1]):
                continue
            for control in controls:
                self.overlap(entry, control, flag, cross_layer=True)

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

    def check(self, app, image, *, check_glyphs=False):
        findings = []
        observed = []

        def flag(check, subject, detail, severity=1, **context):
            findings.append(dict(check=check, subject=subject, detail=detail, severity=severity, **context))

        layer = self.lv.layer_top()
        modal = app.modal_open()
        screen_controls = []
        for root in (app.scr, layer):
            root.update_layout()
            entries = []
            paths = {}
            for obj, rect, clip in self.visible(root, self.rect(root)):
                parent = obj.get_parent()
                path = paths.get(parent._pointer, ()) if parent is not None else ()
                path += (obj._pointer,)
                paths[obj._pointer] = path
                if min(dimensions(intersect(rect, clip))) <= 0:
                    continue
                if self.is_text(obj):
                    observed.append(obj.get_text())
                    measured = self.label(obj, clip, flag, check_glyphs=check_glyphs)
                    if measured is not None:
                        ink, text_clip = measured
                        if ink is not None:
                            entries.append(Widget(path, obj.get_text(), intersect(ink.rect, text_clip), 'ink', ink))
                # The modal catches touches before the background can receive them.
                hit_box = self.hit_box(obj, clip) if root is layer or not modal else None
                if hit_box:
                    name = self.control_name(obj, rect)
                    self.touch(name, hit_box, flag)
                    entries.append(Widget(path, name, hit_box, 'hit box'))
                # The screen backdrop owns its children. A painted top-layer
                # root can obscure unrelated targets on the screen below it.
                elif ((root is layer or (obj is not root and not self.is_control(obj))) and
                      (paint := self.painted(obj, path, rect, clip))):
                    entries.append(paint)
            self.overlaps(entries, flag)
            if root is not layer:
                screen_controls = [entry for entry in entries if entry.kind == 'hit box']
            elif not modal:
                self.layer_overlaps(entries, screen_controls, flag)
        gap = self.topbar(app, image, flag)
        return observed, findings, {'labels': len(observed), 'topbar_gap_px': gap}
