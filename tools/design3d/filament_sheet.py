"""Filament-cue evidence for the printer-only hero (design lead).
python3 filament_sheet.py <printer_master> <frame> <out.png>

Rows: light_on, light_off.  Columns: nothing loaded, then the owner's slot colours and saturated colours.
Each cell: the whole hero at 1:1 (what the panel shows) above a 3x nearest-neighbour zoom of the strand's
region (the union of the frame's filament rects + margin).  All composites use LVGL 9's exact maths
(heroimg.expected), i.e. exactly what the runtime draws.
"""
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heroimg

M, F, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
man = heroimg.manifest(M)
fr = next(f for f in man["frames"] if f["index"] == F)
COLS = [("nothing loaded", None), ("white F2F2EE", 0xF2F2EE), ("grey 9EA6B4", 0x9EA6B4),
        ("charcoal 212721", 0x212721), ("red E53935", 0xE53935), ("green 2E7D32", 0x2E7D32),
        ("blue 0086D6", 0x0086D6), ("orange FF6A1A", 0xFF6A1A)]
rects = [r for v in fr.get("filament", {}).values() for r in v.values()]
x0 = max(0, min(r["x"] for r in rects) - 10)
y0 = max(0, min(r["y"] for r in rects) - 10)
x1 = min(man["width"], max(r["x"] + r["w"] for r in rects) + 10)
y1 = min(man["height"], max(r["y"] + r["h"] for r in rects) + 10)
Z = 3
zw, zh = (x1 - x0) * Z, (y1 - y0) * Z
cw = max(man["width"], zw)
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
except OSError:
    font = ImageFont.load_default()
cell_h = 24 + man["height"] + 8 + zh
sheet = Image.new("RGB", (len(COLS) * (cw + 12), 2 * (cell_h + 28)), (24, 25, 28))
d = ImageDraw.Draw(sheet)
for r, v in enumerate(("light_on", "light_off")):
    oy = r * (cell_h + 28)
    d.text((4, oy + 4), v, fill=(220, 220, 220), font=font)
    for c, (label, col) in enumerate(COLS):
        im = heroimg.expected(M, F, v, filament=col, man=man)
        ox = c * (cw + 12)
        d.text((ox + 4, oy + 24), label, fill=(200, 204, 210), font=font)
        sheet.paste(Image.fromarray(im), (ox, oy + 48))
        z = Image.fromarray(im[y0:y1, x0:x1]).resize((zw, zh), Image.NEAREST)
        sheet.paste(z, (ox, oy + 48 + man["height"] + 8))
sheet.save(OUT)
print(OUT, sheet.size, "zoom rect", (x0, y0, x1, y1))
