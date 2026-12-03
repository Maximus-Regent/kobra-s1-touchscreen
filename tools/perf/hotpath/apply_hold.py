"""Make the hold progress a fixed-size native LVGL indicator."""
from pathlib import Path
import sys


path = Path(sys.argv[1]) / 'main.py'
source = path.read_text(encoding='utf-8')
first = source.index('    fill = LinearFill(', source.index('\ndef hold('))
last = source.index('    def complete():', first)
source = source[:first] + '''    width = w - 2 * HOLD_INSET_PX
    underline = lv.bar(o)
    underline.remove_style_all()
    underline.add_flag(lv.OBJ_FLAG.IGNORE_LAYOUT)
    underline.remove_flag(lv.OBJ_FLAG.CLICKABLE | lv.OBJ_FLAG.SCROLLABLE)
    underline.set_pos(HOLD_INSET_PX - pad_left, h - HOLD_BOTTOM_PX)
    underline.set_size(width, HOLD_HEIGHT_PX)
    underline.set_range(0, width)
    indicator = 0x020000  # LV_PART_INDICATOR is shadowed in the generated PART enum.
    underline.set_style_bg_color(lv.color_hex(color), indicator)
    underline.set_style_bg_opa(255, indicator)
    underline.set_style_radius(HOLD_HEIGHT_PX // 2, indicator)
    armed = False
    displayed = 0
    action = safe(cb)

    def draw(t):
        nonlocal displayed
        width_px = max(HOLD_HEIGHT_PX, round(width * t))
        if width_px == displayed:
            return False
        displayed = width_px
        # A native value update invalidates the fixed four-pixel strip without layout.
        # In this LVGL revision the horizontal indicator includes its endpoint.
        underline.set_value(width_px - 1, 0)
        return True

    def up(_):
        nonlocal armed, displayed
        if not armed:
            return
        armed = False
        displayed = 0
        MOTION.stop(underline)
        underline.set_value(0, 0)
        MOTION.request_frame()

''' + source[last:]
source = source.replace('MOTION.start(fill.strip, draw, (secs, None), done=complete)',
                        'MOTION.start(underline, draw, (secs, None), done=complete)', 1)
path.write_text(source, encoding='utf-8', newline='\n')
