"""Layout shared by the Controls tabs and Move states."""

from ui_type import BODY_Y, IC, IC_S, R_CTL, R_IN, S, S2, TOP_H, TX, TX2, TX3, WARN, X0
from ui_type import box, icon, measure, text, ty


def controls_tabs(parent, select, tap):
    hit_width, hit_height = 176, 64
    face_width, face_height = 172, 40
    hit_y = BODY_Y - (hit_height - TOP_H) // 2
    face_y = (hit_height - face_height) // 2
    box(parent, X0, BODY_Y, 2 * hit_width, TOP_H, bg=S, r=R_CTL)
    tabs = {}
    for i, (key, label, glyph) in enumerate((('heat', 'Temperature', 'heat'), ('move', 'Move', 'move'))):
        # Each parent clips its face's extended touch area at the seam.
        bounds = box(parent, X0 + i * hit_width, hit_y, hit_width, hit_height)
        face = box(bounds, 4 if i == 0 else 0, face_y, face_width, face_height, bg=S, r=R_IN)
        ix = (face_width - IC_S - 8 - measure(label, 'label')) // 2
        mark = icon(face, IC[glyph], ix, 8, IC_S, TX3)
        caption = text(face, label, ix + IC_S + 8, ty(face_height // 2, 'label') + 1, 'label', TX3)
        tap(face, lambda key=key: select(key), S2, ext=face_y)
        tabs[key] = face, mark, caption
    return tabs


def move_status(parent, x, width, printing, busy, homed):
    missing = [axis for axis in 'XYZ' if axis.lower() not in homed]
    detail = ''
    if printing:
        title, color = 'Locked during print', TX2
    elif busy:
        title, color, detail = 'Homing…', WARN, 'Wait before jogging'
    elif missing:
        if len(missing) == 1:
            title = f'{missing[0]} isn’t homed'
        elif len(missing) == 2:
            title = f"{' and '.join(missing)} aren’t homed"
        else:
            title = 'Not homed'
        color, detail = WARN, 'Tap Home all'
    else:
        title, color = 'Homed: XYZ', TX
    text(parent, title, x, 8, 'body_s', color, width=width)
    if detail:
        text(parent, detail, x, 32, 'caption', TX2, width=width)
    text(parent, 'Steps in mm', x, 56, 'caption', TX3, width=width)
