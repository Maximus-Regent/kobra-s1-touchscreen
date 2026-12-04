"""Layout helpers for Start print."""

from ui_motion import ScrollSurface
from ui_type import (BG, CW, G, R_CARD, S, S2, TX2, WARN, balance_lines, box, color_name, icon, lh, lv, measure,
                     name_text, scroll_clip, text, text_font, ty)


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


def start_title(parent, name, width, tap, reveal):
    face = text_font(name, 'title')
    truncated = len(balance_lines(name, width, lambda row: measure(row, 'title', face))) > 2
    name_text(parent, name, 0, 0, 'title', width - 72 if truncated else width, 2)
    if truncated:
        control = box(parent, width - 64, 0, 64, 64, bg=S, r=R_CARD)
        icon(control, 'info', 20, 20)
        tap(control, reveal, S2)


def filename_scroll(panel, name, motion):
    text(panel, 'Full filename', 24, 18, 'title')
    viewport = scroll_clip(panel, 24, 65, 592, 143)
    content = box(viewport, 0, 0, 592, 143)
    label = text(content, name, 0, 0, 'body', width=592)
    label.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
    label.set_height(lv.SIZE_CONTENT)
    label.update_layout()
    scroll = ScrollSurface(viewport, content, 'y', 143)
    scroll.resize(motion, max(143, label.get_y() + label.get_height()))
    return scroll
