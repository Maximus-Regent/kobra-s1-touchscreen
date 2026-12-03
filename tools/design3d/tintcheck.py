"""Verify the runtime spool tint: composite(base + colour x mask, LVGL-style additive, 8-bit) vs. a true
render with the real filament colours.  python3 tintcheck.py <master_dir> <true_still.png> <frame> <out.png>
[--empty 4] [--lvgl]"""
import sys, json, os
import numpy as np
from PIL import Image

D, TRUE, FR, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
LVGL = "--lvgl" in sys.argv   # LVGL 9 ARGB8888 ADDITIVE: mix(min(255, dst + c), dst, a) (saturates before coverage)
empty = {int(x) for x in (sys.argv[sys.argv.index("--empty") + 1].split(",") if "--empty" in sys.argv else [])}
SLOTS = {1: 0xF2F2EE, 2: 0x9EA6B4, 3: 0x212721, 4: 0x0086D6}
man = json.load(open(os.path.join(D, "manifest.json")))
fr = next(f for f in man["frames"] if f["index"] == FR)


def composite(variant="light_on"):
    base = np.asarray(Image.open(os.path.join(D, fr[variant])).convert("RGB")).astype(np.int32)
    out = base.copy()
    for s, m in fr.get("spool_masks", {}).items():
        s = int(s)
        if s in empty:
            continue
        a = np.asarray(Image.open(os.path.join(D, m["file"])).convert("L")).astype(np.int32)
        c = np.array([(SLOTS[s] >> 16) & 255, (SLOTS[s] >> 8) & 255, SLOTS[s] & 255])
        y, x = m["y"], m["x"]
        h, w = a.shape
        # LVGL additive: dst + src*opa/255 per channel, saturating (src = recolour, opa = mask alpha)
        d = out[y:y + h, x:x + w]
        if LVGL:
            out[y:y + h, x:x + w] = d + (a[..., None] * (np.minimum(255, d + c[None, None, :]) - d) + 127) // 255
        else:
            out[y:y + h, x:x + w] = np.minimum(255, d + (c[None, None, :] * a[..., None] + 127) // 255)
    return base.astype(np.uint8), out.astype(np.uint8)


base, comp = composite()
true = np.asarray(Image.open(TRUE).convert("RGB"))
d = np.abs(comp.astype(int) - true.astype(int)).max(axis=2)
print("max diff", d.max(), "mean", d.mean().round(3), "p99", np.percentile(d, 99), "pixels>8:", int((d > 8).sum()))
amp = np.clip(d * 8, 0, 255).astype(np.uint8)
amp = np.stack([amp] * 3, -1)
row = np.concatenate([base, comp, true, amp], axis=1)
Image.fromarray(row).save(OUT)
# 4x zoom of the ACE bay region for halo inspection
ys = [m["y"] for m in fr["spool_masks"].values()]
xs = [m["x"] for m in fr["spool_masks"].values()]
y0 = max(0, min(ys) - 6)
y1 = min(base.shape[0], max(m["y"] + m["h"] for m in fr["spool_masks"].values()) + 6)
x0 = max(0, min(xs) - 6)
x1 = min(base.shape[1], max(m["x"] + m["w"] for m in fr["spool_masks"].values()) + 6)
z = np.concatenate([comp[y0:y1, x0:x1], true[y0:y1, x0:x1]], axis=0)
Image.fromarray(z).resize((z.shape[1] * 4, z.shape[0] * 4), Image.NEAREST).save(OUT.replace(".png", "_zoom.png"))
