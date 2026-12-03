"""Reference vs render sheet for the printer-only hero and the ACE Pro still (design lead).
python3 refsheet.py <model3d_dir> <out.png>

Each row: an official photo (left) next to our render at a matching angle (right), both scaled to the same
height.  The renders are the real deliverables (stills at 2x, the ACE still composited with the photo's
spool colours using LVGL's exact maths), not special beauty renders.
"""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ace_preview

M, OUT = sys.argv[1], sys.argv[2]
R = os.path.join(M, "renders")
REF = os.path.join(M, "refs", "official")
ROW_H = 520
GAP = 16
try:
    FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
except OSError:
    FONT = ImageFont.load_default()


def fit(im, h):
    im = im.convert("RGB")
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


def ace_still(colours, led=None, led_col=0xFFFFFF):
    d = os.path.join(M, "device", "ace_master")
    man = json.load(open(os.path.join(d, "manifest.json")))
    return Image.fromarray(ace_preview.compose(d, man, colours, led, led_col))


rows = [
    ("S1, 3/4 front right (official)", Image.open(os.path.join(REF, "s1_front_right_official_1000px.jpg")),
     "ours: printer_hero_front_right_2x (white filament loaded)",
     Image.open(os.path.join(R, "printer_hero_front_right_2x.png"))),
    ("S1 rear, filament hub (official)", Image.open(os.path.join(REF, "s1_rear_with_filament_hub_official_827px.png")),
     "ours: printer_hero_rear_right_2x",
     Image.open(os.path.join(R, "printer_hero_rear_right_2x.png"))),
    ("ACE Pro, front, loaded (official, cropped)",
     Image.open(os.path.join(REF, "acepro_front_loaded_official_1500px.jpg")).crop((180, 590, 1320, 1310)),
     "ours: the Filament-screen still, 1x (368x280) shown at 2x",
     ace_still([0xB82A1E, 0xCFAE12, 0xA3A6AA, 0x27B03A])),
]
tiles = []
for la, a, lb, b in rows:
    a, b = fit(a, ROW_H), fit(b, ROW_H)
    w = a.width + GAP + b.width
    t = Image.new("RGB", (w, ROW_H + 32), (18, 19, 22))
    t.paste(a, (0, 32))
    t.paste(b, (a.width + GAP, 32))
    d = ImageDraw.Draw(t)
    d.text((4, 6), la, fill=(200, 204, 210), font=FONT)
    d.text((a.width + GAP + 4, 6), lb, fill=(200, 204, 210), font=FONT)
    tiles.append(t)
W = max(t.width for t in tiles)
sheet = Image.new("RGB", (W, sum(t.height for t in tiles) + GAP * (len(tiles) - 1)), (18, 19, 22))
y = 0
for t in tiles:
    sheet.paste(t, (0, y))
    y += t.height + GAP
sheet.save(OUT)
print(OUT, sheet.size)
