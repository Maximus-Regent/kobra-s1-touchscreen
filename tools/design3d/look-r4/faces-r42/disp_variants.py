"""disp_variants.py MASTER OUT.png frames=0,12,66 label=dir ...: printing+heating rows per variant through the display layer."""
import json, sys, zlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
root, out, frames = Path(sys.argv[1]), sys.argv[2], [int(x) for x in sys.argv[3].split(',')]
variants = [a.split('=', 1) for a in sys.argv[4:]]
man = json.loads((root / "manifest.json").read_text()); TW, TH = man["display"]["texture"]
def sample(tex, u, v):
    x = u * (TW - 1) / 255.0; y = v * (TH - 1) / 255.0
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    x1 = np.minimum(x0 + 1, TW - 1); y1 = np.minimum(y0 + 1, TH - 1)
    fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    return (tex[y0, x0] * (1 - fx) + tex[y0, x1] * fx) * (1 - fy) + (tex[y1, x0] * (1 - fx) + tex[y1, x1] * fx) * fy
def load(p):
    bb = (root / p).read_bytes(); return zlib.decompress(bb) if p.endswith(".z") else bb
rows = []
for lab, d in variants:
    for s in ('printing', 'heating'):
        tex = np.asarray(Image.open(Path(d) / f"{s}.png").convert("RGB")).astype(np.float64)
        cells = []
        for fi in frames:
            fr = next(f for f in man["frames"] if f["index"] == fi)
            for v in ("light_on", "light_off"):
                dd = fr["display"][v]; g = dd["gain"]
                base = np.asarray(Image.open(root / fr[v]).convert("RGB")).astype(np.int32)
                gain = np.asarray(Image.open(root / g["file"]).convert("L")).astype(np.int32)
                uv = np.frombuffer(load(dd["uv"]["file"]), np.uint8).reshape(g["h"], g["w"], 2).astype(np.float64)
                img = base.copy(); t = np.floor(sample(tex, uv[..., 0], uv[..., 1]) + 0.5).astype(np.int32)
                reg = img[g["y"]:g["y"] + g["h"], g["x"]:g["x"] + g["w"]]
                reg[:] = np.minimum(255, reg + (gain[..., None] * t + 127) // 255)
                x0, y0 = max(0, g["x"] - 8), max(0, g["y"] - 6)
                x1, y1 = min(base.shape[1], g["x"] + g["w"] + 8), min(base.shape[0], g["y"] + g["h"] + 6)
                cells.append(Image.fromarray(img[y0:y1, x0:x1].astype(np.uint8)))
        rows.append((f"{lab} {s}", cells))
cw = max(c.width for _, cs in rows for c in cs); ch = max(c.height for _, cs in rows for c in cs)
Z = 2
CW = cw * (1 + Z) + 10
S = Image.new("RGB", (150 + len(rows[0][1]) * CW, 16 + len(rows) * (ch * Z + 6)), (28, 28, 32)); dr = ImageDraw.Draw(S)
cols = [f"f{fi:03d} {v[6:]}" for fi in frames for v in ("light_on", "light_off")]
for j, c in enumerate(cols): dr.text((150 + j * CW, 2), c + f"  1:1 | {Z}x", fill=(220, 220, 220))
for i, (lab, cs) in enumerate(rows):
    y = 16 + i * (ch * Z + 6); dr.text((4, y + ch), lab, fill=(220, 220, 220))
    for j, c in enumerate(cs):
        x = 150 + j * CW; S.paste(c, (x, y)); S.paste(c.resize((c.width * Z, c.height * Z), Image.NEAREST), (x + cw + 4, y))
S.save(out); print("saved", out, S.size)
