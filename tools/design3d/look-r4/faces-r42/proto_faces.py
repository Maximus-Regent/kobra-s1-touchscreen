"""proto_faces.py HOME OUT_DIR pen track_hex print_hex heat_hex [caps]: sample printing/heating faces only."""
import sys, importlib.util
from pathlib import Path
from PIL import Image, ImageDraw
home, out = Path(sys.argv[1]), Path(sys.argv[2])
pen_px, track, pcol, hcol = int(sys.argv[3]), int(sys.argv[4], 16), int(sys.argv[5], 16), int(sys.argv[6], 16)
caps = len(sys.argv) > 7 and sys.argv[7] == 'caps'
spec = importlib.util.spec_from_file_location('bsf', home / 'build-status-faces.py'); b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
import math
def arc(percent):
    image, draw = b.canvas(); S = b.SCALE
    x0, y0, x1, y1 = 7, 14, 90, 97
    pen = pen_px * S
    ring = b.xy(x0, y0, x1, y1)
    if percent == 100: draw.ellipse(ring, outline=255, width=pen)
    elif percent:
        draw.arc(ring, -90, -90 + percent * 3.6, fill=255, width=pen)
        if caps:
            cx, cy, r = (x0 + x1) / 2 * S, (y0 + y1) / 2 * S, ((x1 - x0) / 2 - pen_px / 2) * S
            for ang in (-90, -90 + percent * 3.6):
                a = math.radians(ang); px, py = cx + r * math.cos(a), cy + r * math.sin(a)
                draw.ellipse((px - pen / 2, py - pen / 2, px + pen / 2, py + pen / 2), fill=255)
    if percent:
        draw.rectangle((0, 114 * S, b.WIDTH * S * percent // 100 - 1, b.HEIGHT * S - 1), fill=255)
    return b.downsample(image)
pf = b.fitting_font([f'{v}%' for v in range(101)]); tf = b.fitting_font([f'{v}°' for v in range(351)])
out.mkdir(parents=True, exist_ok=True)
dc = lambda v: b.display_color(v, 255)
track_m = arc(100)
for state, col, label, prog in (('printing', pcol, b.label_mask('42%', pf), 42), ('heating', hcol, b.label_mask('210°', tf), 88)):
    f = Image.new('RGB', b.SIZE, (0, 0, 0))
    f.paste(dc(track), mask=track_m); f.paste(dc(col), mask=arc(prog)); f.paste(dc(0xffffff), mask=label)
    f.save(out / f'{state}.png')
print('ok', out)
