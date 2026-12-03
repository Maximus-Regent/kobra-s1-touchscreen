"""Audit helpers for the device turntable: contact sheets, zooms, composite emulation, stats.
python3 audit.py <device_dir> <out_dir>
"""
import sys, os, json
import numpy as np
from PIL import Image

D = sys.argv[1]
O = sys.argv[2]
os.makedirs(O, exist_ok=True)
SLOTS = {1: (0xF2, 0xF2, 0xEE), 2: (0x9E, 0xA6, 0xB4), 3: (0x21, 0x27, 0x21), 4: (0x00, 0x86, 0xD6)}


def load(p):
    return np.asarray(Image.open(p).convert("RGB")).astype(np.int32)


def composite(i, variant="light_on"):
    base = load(f"{D}/{variant}/f{i:03d}.png").copy()
    for s, col in SLOTS.items():
        p = f"{D}/spool/s{s}_f{i:03d}.png"
        if not os.path.exists(p):
            continue
        # file name doesn't carry x,y without the manifest -> try manifest, else reconstruct from tmp
        man = MAN.get(i, {}).get(str(s))
        if not man:
            continue
        m = np.asarray(Image.open(p))[..., 3].astype(np.int32)
        x, y = man["x"], man["y"]
        h, w = m.shape
        reg = base[y:y + h, x:x + w]
        add = (np.array(col)[None, None, :] * m[..., None] + 127) // 255
        base[y:y + h, x:x + w] = np.minimum(255, reg + add)
    return base.astype(np.uint8)


MAN = {}
mp = f"{D}/manifest.json"
if os.path.exists(mp):
    for f in json.load(open(mp))["frames"]:
        MAN[f["index"]] = f.get("spool_masks", {})

frames = sorted(int(f[1:4]) for f in os.listdir(f"{D}/light_on") if f.endswith(".png"))
print("frames", len(frames), frames[:3], frames[-3:])

# contact sheet every 6th frame, both variants
sel = frames[::6]
tiles = []
for v in ("light_on", "light_off"):
    row = [load(f"{D}/{v}/f{i:03d}.png").astype(np.uint8) for i in sel if os.path.exists(f"{D}/{v}/f{i:03d}.png")]
    tiles.append(np.concatenate(row, axis=1))
w = max(t.shape[1] for t in tiles)
tiles = [np.pad(t, ((0, 0), (0, w - t.shape[1]), (0, 0))) for t in tiles]
Image.fromarray(np.concatenate(tiles, axis=0)).save(f"{O}/contact.png")

# stats: near-black non-zero pixels in background (banding/noise), max value along edges
for i in (0, 12, 24, 36):
    if i not in frames:
        continue
    a = load(f"{D}/light_on/f{i:03d}.png")
    mx = a.max(axis=2)
    nz = (mx > 0) & (mx < 8)
    print(f"f{i:03d}: zero={np.mean(mx==0):.3f} near-black(1..7)={nz.mean():.4f} uniq-levels-under-16={len(np.unique(mx[mx<16]))}")
# floor zone: bottom 40 rows histogram
a = load(f"{D}/light_on/f000.png")
fl = a[-60:].max(axis=2)
print("floor rows levels:", np.unique(fl, return_counts=True))

# zoom crops 4x nearest
def zoom(arr, box, k=4, name="z"):
    x0, y0, x1, y1 = box
    c = Image.fromarray(arr[y0:y1, x0:x1].astype(np.uint8))
    c = c.resize(((x1 - x0) * k, (y1 - y0) * k), Image.NEAREST)
    c.save(f"{O}/{name}.png")

a0 = load(f"{D}/light_on/f000.png")
H, W = a0.shape[:2]
zoom(a0, (0, 0, W // 2, H // 3), 3, "zoom_f000_topleft")
zoom(a0, (W // 2, H // 3, W, 2 * H // 3), 3, "zoom_f000_midright")
zoom(a0, (0, 2 * H // 3, W, H), 3, "zoom_f000_bottom")
if MAN:
    c = composite(0)
    Image.fromarray(c).save(f"{O}/composite_f000.png")
    zoom(c, (40, 0, 280, 120), 4, "zoom_composite_ace")
