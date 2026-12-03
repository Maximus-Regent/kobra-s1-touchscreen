"""Side-by-side comparison sheet: reference photo | our render, one row per view.

blender -b --python compare.py -- --renders wip/cmp_final --out ../renders/comparison_sheet.png
1. crops each reference to the printer (fractions in PAIRS) and each render to its non-black bbox,
2. writes them to renders/compare/ + compare.html,
3. screenshots the page with headless Chrome.
Reference photos are third-party: the sheet is for internal judging only (renders/ is fine to keep
locally; don't publish it).
"""
import os, sys, argparse, subprocess, html
from pathlib import Path
import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))
M3D = os.path.abspath(os.path.join(HERE, ".."))
CHROME = os.environ.get("CHROME") or {
    "win32": "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "darwin": "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
}.get(sys.platform, "google-chrome")

# (ref relative to refs/, ref crop x0,y0,x1,y1 as fractions, render name, label)
PAIRS = [
    ("official/s1combo_front_official_1000px.jpg", (0.24, 0.11, 0.76, 0.95), "cmp_front.png",
     "Front — official near-orthographic render"),
    ("official/s1combo_front_right_official_1900px.jpg", (0.32, 0.12, 0.66, 0.9), "cmp_fr.png",
     "Front-right 3/4 — official render"),
    ("community/s1combo_front_left34_hipsterpixel.jpg", (0.27, 0.0, 0.78, 0.98), "cmp_fl_real.png",
     "Front-left — real photo (Hipster Pixel review)"),
    ("community/s1combo_front_chamber_light_chinagadgets.jpg", (0.0, 0.0, 1.0, 1.0), "cmp_front.png",
     "Front, chamber light on — real photo (ChinaGadgets)"),
    ("official/s1combo_high_front_right_official_1900px.jpg", (0.56, 0.06, 0.9, 0.84), "cmp_high.png",
     "High front-right — official render"),
    ("community/s1combo_rear_straight_3dwithus.jpg", (0.0, 0.0, 1.0, 1.0), "cmp_rear.png",
     "Rear with PTFE loop — real photo (3DWithUs)"),
]


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--renders", default="wip/cmp_final")
    p.add_argument("--out", default=os.path.join(M3D, "renders", "comparison_sheet.png"))
    return p.parse_known_args(argv)[0]


def write(path, a):
    a = np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)
    o = oiio.ImageOutput.create(path)
    o.open(path, spec)
    o.write_image(np.ascontiguousarray(a))
    o.close()


def load(path):
    return oiio.ImageBuf(path).get_pixels(oiio.FLOAT)[..., :3]


def autocrop(a, thr=0.08, pad=0.04):
    m = a.max(axis=2) > thr
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    py, px = int((y1 - y0) * pad), int((x1 - x0) * pad)
    return a[max(0, y0 - py):y1 + py, max(0, x0 - px):x1 + px]


def main():
    a = args()
    od = os.path.join(M3D, "renders", "compare")
    os.makedirs(od, exist_ok=True)
    rows = []
    for i, (ref, fr, ren, label) in enumerate(PAIRS):
        rp = os.path.join(M3D, "refs", ref)
        np_ = os.path.join(M3D, "renders", a.renders, ren)
        if not (os.path.exists(rp) and os.path.exists(np_)):
            print("[compare] skip", label)
            continue
        r = load(rp)
        h, w = r.shape[:2]
        r = r[int(fr[1] * h):int(fr[3] * h), int(fr[0] * w):int(fr[2] * w)]
        write(os.path.join(od, f"ref_{i}.jpg"), r)
        write(os.path.join(od, f"ren_{i}.png"), autocrop(load(np_)))
        rows.append((i, label))
    cells = "".join(
        f'<div class="row"><div class="lab">{html.escape(l)}</div>'
        f'<div class="pair"><figure><img src="compare/ref_{i}.jpg"><figcaption>Reference</figcaption></figure>'
        f'<figure><img src="compare/ren_{i}.png"><figcaption class="o">Our model · Blender Cycles</figcaption></figure></div></div>'
        for i, l in rows)
    page = f"""<!doctype html><meta charset="utf-8"><style>
body{{margin:0;background:#0b0c0e;color:#e8e9eb;font:15px -apple-system,Helvetica,Arial,sans-serif;width:1200px}}
h1{{font-size:22px;margin:20px 24px 4px}} p{{margin:0 24px 14px;color:#9aa0a8}}
.row{{margin:0 24px 18px;background:#121418;border-radius:12px;padding:12px}}
.lab{{font-weight:650;margin:0 0 8px 4px}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
figure{{margin:0;background:#000;border-radius:8px;height:520px;display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden}}
img{{max-width:100%;max-height:490px;object-fit:contain}}
figcaption{{font-size:13px;color:#9aa0a8;margin-top:6px}} figcaption.o{{color:#f0b35a}}
</style><h1>Kobra S1 Combo — reference vs. model</h1>
<p>Left: official renders and real owner/review photos (third-party, internal use only). Right: our procedural Blender model, matched camera angles, studio-on-black lighting as used on the panel.</p>
{cells}"""
    hp = os.path.join(M3D, "renders", "compare.html")
    Path(hp).write_text(page, encoding="utf-8")
    height = 90 + len(rows) * 590
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size=1200,{height}", "--force-device-scale-factor=1",
                    "--virtual-time-budget=3000", f"--screenshot={Path(a.out).resolve()}",
                    Path(hp).as_uri()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   check=True)
    print("[compare] wrote", a.out)


main()
