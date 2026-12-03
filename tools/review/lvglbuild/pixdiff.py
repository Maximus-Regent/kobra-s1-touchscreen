# Compare tuned_* vs stock_* screenshots of the same step: max channel delta, changed pixels, bbox of changes.
import sys, glob, os
from PIL import Image, ImageChops
d = sys.argv[1]
rows = []
for t in sorted(glob.glob(os.path.join(d, "tuned_*.png"))):
    step = os.path.basename(t)[6:-4]
    s = os.path.join(d, "stock_" + step + ".png")
    if not os.path.exists(s):
        continue
    a, b = Image.open(t).convert("RGB"), Image.open(s).convert("RGB")
    diff = ImageChops.difference(a, b)
    px = diff.getdata()
    big = sum(1 for p in px if max(p) > 3)
    small = sum(1 for p in px if 0 < max(p) <= 3)
    mx = max(max(p) for p in px)
    mask = diff.convert("L").point(lambda v: 255 if v > 3 else 0)
    bbox = mask.getbbox()
    rows.append((step, mx, small, big, bbox))
    if big:
        diff.point(lambda v: min(255, v * 8)).save(os.path.join(d, "diff_" + step + ".png"))
print("%-12s %5s %9s %9s  %s" % ("step", "maxΔ", "px<=3", "px>3", "bbox(>3)"))
for r in rows:
    print("%-12s %5d %9d %9d  %s" % r)
