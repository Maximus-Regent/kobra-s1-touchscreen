"""disp_states.py MASTER OUT.png FACES_DIR frames...: every status face composited through the display layer,
rows = states, columns = frame x variant; each cell = 1:1 crop (left) + 3x (right)."""
import json, sys, zlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
root, out, fdir = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
frames = [int(x) for x in sys.argv[4:]]
man = json.loads((root / "manifest.json").read_text())
TW, TH = man["display"]["texture"]
STATES = ["ready", "printing", "paused", "heating", "error", "runout", "offline"]
def sample(tex, u, v):
    x = u * (TW - 1) / 255.0; y = v * (TH - 1) / 255.0
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    x1 = np.minimum(x0 + 1, TW - 1); y1 = np.minimum(y0 + 1, TH - 1)
    fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    return (tex[y0, x0] * (1 - fx) + tex[y0, x1] * fx) * (1 - fy) + (tex[y1, x0] * (1 - fx) + tex[y1, x1] * fx) * fy
def load(p):
    b = (root / p).read_bytes()
    return zlib.decompress(b) if p.endswith(".z") else b
cells = {}
for fi in frames:
    fr = next(f for f in man["frames"] if f["index"] == fi)
    for v in ("light_on", "light_off"):
        d = fr["display"][v]; g = d["gain"]
        base = np.asarray(Image.open(root / fr[v]).convert("RGB")).astype(np.int32)
        gain = np.asarray(Image.open(root / g["file"]).convert("L")).astype(np.int32)
        uv = np.frombuffer(load(d["uv"]["file"]), np.uint8).reshape(g["h"], g["w"], 2).astype(np.float64)
        for s in STATES:
            tex = np.asarray(Image.open(fdir / f"{s}.png").convert("RGB")).astype(np.float64)
            img = base.copy()
            t = np.floor(sample(tex, uv[..., 0], uv[..., 1]) + 0.5).astype(np.int32)
            reg = img[g["y"]:g["y"] + g["h"], g["x"]:g["x"] + g["w"]]
            reg[:] = np.minimum(255, reg + (gain[..., None] * t + 127) // 255)
            x0, y0 = max(0, g["x"] - 10), max(0, g["y"] - 8)
            x1, y1 = min(base.shape[1], g["x"] + g["w"] + 10), min(base.shape[0], g["y"] + g["h"] + 8)
            c = Image.fromarray(img[y0:y1, x0:x1].astype(np.uint8))
            cells[(s, fi, v)] = c
cw = max(c.width for c in cells.values()); ch = max(c.height for c in cells.values())
cols = [(fi, v) for fi in frames for v in ("light_on", "light_off")]
CW, CH = cw * 4 + 12, ch * 3 + 6
S = Image.new("RGB", (70 + len(cols) * CW, 16 + len(STATES) * CH), (28, 28, 32)); d = ImageDraw.Draw(S)
for j, (fi, v) in enumerate(cols):
    d.text((70 + j * CW, 2), f"f{fi:03d} {v[6:]}  (1:1 | 3x)", fill=(220, 220, 220))
for i, s in enumerate(STATES):
    d.text((4, 16 + i * CH + ch), s, fill=(220, 220, 220))
    for j, (fi, v) in enumerate(cols):
        c = cells[(s, fi, v)]; x, y = 70 + j * CW, 16 + i * CH
        S.paste(c, (x, y)); S.paste(c.resize((c.width * 3, c.height * 3), Image.NEAREST), (x + cw + 4, y))
S.save(out); print("saved", out, S.size)
