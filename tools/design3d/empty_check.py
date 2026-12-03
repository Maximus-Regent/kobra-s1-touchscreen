"""Empty-bay QA (design lead).  python3 empty_check.py <master_dir> <out.png> [frame ...]
Rows: all loaded | 4 empty | 1,3 empty | 2 empty | 1,2 empty | all empty, for each frame, 2x nearest crops of the ACE."""
import sys, os
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heroimg

M, OUT = sys.argv[1], sys.argv[2]
frames = [int(f) for f in sys.argv[3:]] or [0]
COL = {1: 0xFFFFFF, 2: 0x9EA6B4, 3: 0x212721, 4: 0x0086D6}
CASES = [(), (4,), (1, 3), (2,), (1, 2), (1, 2, 3, 4)]
man = heroimg.manifest(M)
tiles = []
for f in frames:
    row = []
    fr = next(x for x in man["frames"] if x["index"] == f)
    ps = list(fr.get("empty_patches", {}).values()) + list(fr.get("spool_masks", {}).values())
    x0 = max(0, min(p["x"] for p in ps) - 8); y0 = max(0, min(p["y"] for p in ps) - 8)
    x1 = min(320, max(p["x"] + p["w"] for p in ps) + 8); y1 = min(428, max(p["y"] + p["h"] for p in ps) + 8)
    for e in CASES:
        im = heroimg.expected(M, f, "light_on", COL, e, man)[y0:y1, x0:x1]
        row.append(Image.fromarray(im).resize(((x1 - x0) * 2, (y1 - y0) * 2), Image.NEAREST))
    tiles.append(row)
w = max(sum(t.width for t in r) + 4 * len(r) for r in tiles)
h = sum(max(t.height for t in r) + 4 for r in tiles)
s = Image.new("RGB", (w, h), (40, 40, 40))
yy = 0
for r in tiles:
    xx = 0
    for t in r:
        s.paste(t, (xx, yy)); xx += t.width + 4
    yy += max(t.height for t in r) + 4
s.save(OUT)
print("->", OUT, s.size)
