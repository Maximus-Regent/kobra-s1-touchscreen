"""Assert layout and pixel evidence from the headless LVGL framebuffer."""


def install(lv):
    recorded = {}
    init = lv.label.__init__

    def new_label(label, *args, **kwargs):
        init(label, *args, **kwargs)
        recorded[label._pointer] = {}

    lv.label.__init__ = new_label

    def record(method):
        original = getattr(lv.label, method)

        def remember(label, value, *args):
            recorded.setdefault(label._pointer, {})[method] = value
            return original(label, value, *args)

        setattr(lv.label, method, remember)

    for method in ('set_text', 'set_style_text_font', 'set_style_text_letter_space',
                   'set_style_text_line_space', 'set_style_text_align'):
        record(method)
    return recorded


def visible_labels(lv, obj):
    if obj.has_flag(lv.OBJ_FLAG.HIDDEN):
        return
    if isinstance(obj, lv.label):
        yield obj
    for i in range(obj.get_child_count()):
        yield from visible_labels(lv, obj.get_child(i))


def verify_text(app, lv, intended):
    count = 0
    screen, top = app.scr, lv.layer_top()
    screen.update_layout()
    top.update_layout()
    area = lv.area()
    glyph = lv.ffi.new('lv_font_glyph_dsc_t *')
    extents = {}
    for root in (screen, top):
        for label in visible_labels(lv, root):
            value = label.get_text()
            style = intended.get(label._pointer, {})
            expected = style.get('set_text', value)
            assert value == expected, f'LVGL truncated {expected!r} to {value!r}'
            if not value.strip():
                continue
            count += 1
            width, height = label.get_content_width(), label.get_content_height()
            mode = label.get_long_mode()
            flag = lv.TEXT_FLAG.EXPAND if mode == lv.LABEL_LONG_MODE.CLIP.value else lv.TEXT_FLAG.NONE
            size = lv.point()
            face = style['set_style_text_font']
            lv.text_get_size(size, value, face, style.get('set_style_text_letter_space', 0),
                             style.get('set_style_text_line_space', 0), width, flag)
            need = size._pointer[0]
            assert need.x <= width and need.y <= height, f'{value!r} needs {need.x}×{need.y}; has {width}×{height}'
            label.get_coords(area)
            x, y = area._pointer[0].x1, area._pointer[0].y1
            align = style.get('set_style_text_align')
            if align == lv.TEXT_ALIGN.RIGHT:
                x += width - need.x
            elif align == lv.TEXT_ALIGN.CENTER:
                x += (width - need.x) // 2
            for char in set(value) - {'\n', ' '}:
                key = face._pointer, char
                if key not in extents:
                    found = lv._lvgl.lv_font_get_glyph_dsc(face._pointer, glyph, ord(char), 0)
                    extents[key] = (glyph.box_h + glyph.ofs_y, -glyph.ofs_y) if found else (0, 0)
            bounds = [extents[face._pointer, char] for char in value if char not in '\n ']
            ink_top = y + face._pointer.line_height - face._pointer.base_line - max(up for up, _ in bounds)
            ink_bottom = y + need.y - face._pointer.base_line + max(down for _, down in bounds)
            parent = label.get_parent()
            while parent is not None:
                parent.get_coords(area)
                box = area._pointer[0]
                children = [parent.get_child(i) for i in range(parent.get_child_count())]
                label_column = 0 < len(children) <= 2 and all(isinstance(child, lv.label) for child in children)
                if not label_column:
                    assert box.x1 <= x and x + need.x <= box.x2 + 1 and box.y1 <= ink_top and ink_bottom <= box.y2 + 1, (
                        f'{value!r} exceeds the bounds of its container', (x, ink_top, x + need.x, ink_bottom),
                        (box.x1, box.y1, box.x2, box.y2))
                parent = parent.get_parent()
    return count


def topbar_gap(app, lv, image):
    """Measure ink by logical item. A reading and its icon count as one item."""
    import main

    if app.booting() and app.view[0] == 'offline':
        return None
    app.scr.update_layout()
    level = lv.layer_top()
    level.update_layout()
    has_rail = app.view[0] == 'browse' and app.scr.get_child(0).get_x() == 8
    x0 = 120 if has_rail else 16
    left = []
    waiting_dot = None
    for i in range(app.scr.get_child_count()):
        item = app.scr.get_child(i)
        x, y, w, h = item.get_x(), item.get_y(), item.get_width(), item.get_height()
        if not (x0 <= x < 352 and 8 <= y < 56):
            continue
        if w == h == 10:
            waiting_dot = x
            continue
        name = item.get_text() if isinstance(item, lv.label) else 'left pill'
        if waiting_dot is not None:
            w = main.measure(name, 'body_s') + 1
        left.append((name, x if waiting_dot is None else waiting_dot, x + w, y == 8 and h == 48))
        waiting_dot = None
    assert waiting_dot is None
    groups = [*left, ('nozzle', 352, 428, False), ('bed', 444, 520, False)]
    if app.view[0] != 'offline':
        groups += [('clock', 544, 656, False), ('Light', 672, 784, True)]
    threshold = 12 if app.overlay is not None else 60
    for i in range(level.get_child_count()):
        item = level.get_child(i)
        if item.has_flag(lv.OBJ_FLAG.HIDDEN):
            continue
        if item.get_width() == 800 and item.get_height() == 480:
            threshold = 12
        if item.get_y() == 8 and item.get_height() == 48:
            start, end = item.get_x(), item.get_x() + item.get_width()
            groups = [g for g in groups if not (start <= g[1] and (g[2] <= end or g[0] == 'clock'))]
            groups.append(('banner', start, end, True))
    luma = image.convert('L')
    columns = {x for x in range(x0, 800) if any(luma.getpixel((x, y)) > threshold for y in range(8, 56))}
    edges = []
    for name, lo, hi, pill in sorted(groups, key=lambda group: group[1]):
        ink = [x for x in columns if lo <= x < hi]
        assert ink, f'no top-bar ink for {name}'
        columns.difference_update(ink)
        edges.append((name, lo if pill else min(ink), hi if pill else max(ink) + 1))
    assert not columns, f'top-bar ink outside allocated items at x={sorted(columns)}'
    gaps = [(r[1] - l[2], l[0], r[0]) for l, r in zip(edges, edges[1:])]
    result = min(gaps)
    assert result[0] >= 16, f'top-bar clearance {result[0]} px between {result[1:]} at {edges}'
    return result[0]


def verify_layout(app, lv, image, name, intended):
    try:
        count = verify_text(app, lv, intended)
        gap = topbar_gap(app, lv, image)
    except AssertionError as failure:
        raise AssertionError(f'{name}: {failure}') from failure
    print(f'layout {name}: {count} labels, zero truncation; '
          f'top-bar gap {gap if gap is not None else "no top bar at boot"}', flush=True)
