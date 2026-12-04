"""Layout helpers for Start print."""

from ui_motion import ScrollSurface
from ui_type import (BG, CW, G, R_CARD, S, S2, TX2, WARN, box, color_name, icon, lh,
                     lv, name_layout, name_text, scroll_clip, text, ty)


PREVIEW_H = 152
CHOICE_Y = 240
CHOICE_PITCH = 72


def draw_pending_choices(parent, waiting):
    if not waiting:
        return
    width = (CW - G) // 2
    for row in range(2):
        for column in range(2):
            box(parent, column * (width + G), row * CHOICE_PITCH, width, 64,
                bg=BG, r=R_CARD, border=S2, bw=2)
    text(parent, 'Reading filament requirements…', 16, ty(32, 'caption'), 'caption', TX2,
         width=width - 32)


def draw_slot_colors(parent, width, top, row, gate, material):
    loaded = 'Slot %d · %s %s' % (row['g'] + 1, color_name(gate['c']), material)
    file_color = color_name(row['color'])
    caption = 'File: %s · shared slot' if row['status'] == 'shared' else 'File color · %s'
    text(parent, loaded, 48, top, 'label', width=width - 88)
    text(parent, caption % file_color, 48, top + lh('label'), 'caption', WARN, width=width - 88)


def start_title(parent, name, directory, width, tap, reveal):
    lines = 1 if directory else 2
    layout = name_layout(name, 'title', width, lines)
    show_info = bool(directory or layout[2])
    if show_info:
        width -= 72
        layout = name_layout(name, 'title', width, lines)
    name_text(parent, name, 0, 0, 'title', width, lines, layout=layout)
    if directory:
        context = name_layout(directory, 'caption', width, 1, identify=True)
        name_text(parent, directory, 0, lh('title'), 'caption', width, 1, TX2, layout=context)
    if show_info:
        control = box(parent, width + 8, 0, 64, 64, bg=S, r=R_CARD)
        icon(control, 'info', 20, 20)
        tap(control, reveal, S2)


def filename_scroll(panel, path, motion):
    text(panel, 'Full file path' if '/' in path else 'Full filename', 24, 18, 'title')
    plain = path.isascii() and path.isprintable()
    height = 143 if plain else 144
    viewport = scroll_clip(panel, 24, 208 - height, 592, height)
    content = box(viewport, 0, 0, 592, height)
    if plain:
        label = text(content, path, 0, 0, 'body', width=592)
        label.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
        label.set_height(lv.SIZE_CONTENT)
        label.update_layout()
    else:
        label = name_text(content, path, 0, 0, 'body', 592, None)
    scroll = ScrollSurface(viewport, content, 'y', height)
    scroll.resize(motion, max(height, label.get_y() + label.get_height()))
    return scroll
