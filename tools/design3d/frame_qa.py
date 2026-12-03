"""QA of the 72-frame master set (design lead).  python3 frame_qa.py <master_dir> <out_dir>

- every frame edge (row 0, last row, col 0, last col) must be exactly #000 (no visible box on the black UI)
- model bounding box per frame -> tightest margins (nothing clipped)
- mean luminance per frame + |frame - neighbour| to catch flicker/pops between adjacent angles
- light_on vs light_off differ only where the chamber light reaches (sanity)
- contact sheets (composited with the printer's slot colours, LVGL additive maths) for both variants
- printer layout: the contact sheets carry a loaded red filament (FIL), every frame must have its filament
  layers, and the composite's max channel / last lit row are reported (budget: <= 216, or 219 once dithered to 6-bit levels; row <= 417)
"""
import sys, os, json
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heroimg

M, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
man = json.load(open(os.path.join(M, "manifest.json")))
SL = {1: 0xFFFFFF, 2: 0x9EA6B4, 3: 0x212721, 4: 0x0086D6}
FIL = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0xE53935      # printer layout: the loaded filament
PRINTER = man.get("layout") == "printer"
frames = sorted(man["frames"], key=lambda f: f["index"])


def comp(fr, variant):
    base = np.asarray(Image.open(os.path.join(M, fr[variant])).convert("RGB"))
    return base, heroimg.expected(M, fr["index"], variant, SL, (), man, filament=FIL if PRINTER else None)


bad_edges, lum, margins, sheets = [], {"light_on": [], "light_off": []}, [], {"light_on": [], "light_off": []}
peak, last_row, no_fil = 0, 0, []
prev = {}
jumps = {"light_on": [], "light_off": []}
for fr in frames:
    for v in ("light_on", "light_off"):
        base, c = comp(fr, v)
        g = base.max(axis=2)
        e = max(g[0].max(), g[-1].max(), g[:, 0].max(), g[:, -1].max())
        if e:
            bad_edges.append((fr["index"], v, int(e)))
        lum[v].append(float(base.mean()))
        peak = max(peak, int(c.max()))
        rows_lit = np.nonzero(c.max(axis=(1, 2)) > 0)[0]
        last_row = max(last_row, int(rows_lit.max()) if len(rows_lit) else 0)
        if PRINTER and not fr.get("filament", {}).get(v, {}).get("mask"):
            no_fil.append((fr["index"], v))
        if v == "light_on":
            ys, xs = np.nonzero(g > 2)
            margins.append((fr["index"], int(xs.min()), int(g.shape[1] - 1 - xs.max()), int(ys.min())))
        if v in prev:
            jumps[v].append(float(np.abs(base.astype(int) - prev[v].astype(int)).mean()))
        prev[v] = base
        sheets[v].append(Image.fromarray(c).resize((80, 107), Image.LANCZOS))

print("frames", len(frames), " edge violations", len(bad_edges), bad_edges[:5])
BUDGET = 219 if man.get("dither6") else 216   # 216 sits on 6-bit level 54, encoded (54<<2)|(54>>4) = 219
print(f"composite max channel {peak} (budget {BUDGET}), last lit row {last_row} (budget 417)")
if PRINTER:
    print("frames without a filament mask:", len(no_fil), no_fil[:8])
mx = min(margins, key=lambda m: min(m[1], m[2]))
print("tightest side margin: frame %d left %d right %d px;  tightest top margin %d px (frame %d)" % (
    mx[0], mx[1], mx[2], min(m[3] for m in margins), min(margins, key=lambda m: m[3])[0]))
for v in lum:
    L = np.array(lum[v])
    J = np.array(jumps[v])
    print(f"{v}: mean lum {L.min():.1f}..{L.max():.1f}; adjacent-frame mean|diff| median {np.median(J):.2f} "
          f"max {J.max():.2f} (frames {int(J.argmax())}->{int(J.argmax()) + 1})")
for v, ims in sheets.items():
    cols = 12
    rows = (len(ims) + cols - 1) // cols
    s = Image.new("RGB", (cols * 80, rows * 107))
    for i, im in enumerate(ims):
        s.paste(im, ((i % cols) * 80, (i // cols) * 107))
    s.save(os.path.join(OUT, f"contact_{v}.png"))
print("sheets ->", OUT)
