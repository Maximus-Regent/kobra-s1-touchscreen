"""Emulate the app's runtime compositing (base frame, empty-bay patches, additive tinted spool masks).

blender -b --python composite.py -- --frame 0 --variant light_on \
    --colors "#F2F2EE,#9EA6B4,#212721,none" --out preview.png [--sheet-cols 12]
    [--dir ../device/kobra_printer_master --filament "#E53935"]       printer-only hero + loaded filament
    [--dir ../device/ace_master --colors ... --led 2:#FFFFFF]         ACE Pro still + lit tray LED
An empty slot is '' or 'none'. Also used for the Home-screen mockup hero and contact sheets.
Printer layout: base, then (if --filament) frames[i].filament[variant].patch NORMAL + .mask ADDITIVE.
ACE still (manifest without frames): base, empty runs, slot masks, then the --led slot's LED mask ADDITIVE.

8-bit maths copied from LVGL 9 (Rinkhals fork b9fafb8, lv_draw_sw_blend_to_rgb888.c), bit-exact with the panel:
  mix(src, dst, m) = dst if m == 0;  src if m >= 253;  (src*m + dst*(255-m)) >> 8 otherwise
  1. base frame
  2. empty slots, split into runs of adjacent slot numbers ({1,3,4} -> '1', '34'): each run's RGBA patch,
     NORMAL blend: mix(rgb, dst, alpha)
  3. loaded slots: ARGB8888 mask recoloured to the slot colour, ADDITIVE:
     mix(min(255, dst + colour), dst, (mask*255) >> 8)   (the sum saturates BEFORE coverage is applied)
Reads the PNG masters (device/kobra_combo_master: 8-bit grey masks) or legacy RGBA masks.
"""
import sys, os, json, argparse
import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--dir", default=os.path.join(HERE, "..", "device", "kobra_combo_master"))
    p.add_argument("--frame", default="0", help="index, comma list, or 'all'")
    p.add_argument("--variant", default="light_on")
    p.add_argument("--colors", default=None)
    p.add_argument("--out", required=True)
    p.add_argument("--sheet-cols", type=int, default=0, help=">0: tile frames into a contact sheet")
    p.add_argument("--filament", default=None, help="printer layout: loaded filament colour (none = base)")
    p.add_argument("--led", default=None, help="ACE still: 'slot:#RRGGBB' tray LED to light")
    return p.parse_known_args(argv)[0]


def read_u8(path):
    cfg = oiio.ImageSpec()
    cfg.attribute("oiio:UnassociatedAlpha", 1)   # RGBA masters are straight alpha; don't premultiply on read
    a = oiio.ImageBuf(path, 0, 0, cfg).get_pixels(oiio.UINT8)
    if a.shape[2] == 3:
        a = np.concatenate([a, np.full(a.shape[:2] + (1,), 255, np.uint8)], 2)
    return a


def write_u8(path, a):
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)
    o = oiio.ImageOutput.create(path)
    o.open(path, spec)
    o.write_image(np.ascontiguousarray(a))
    o.close()


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def mask_u8(path):
    a = oiio.ImageBuf(path).get_pixels(oiio.UINT8)
    if a.ndim == 2:
        return a
    return a[..., 3] if a.shape[2] == 4 else a[..., 0]


def mix(src, dst, m):
    out = (src * m + dst * (255 - m)) >> 8
    return np.where(m == 0, dst, np.where(m >= 253, src, out))


def runs(empty):
    out, cur = [], ""
    for s in (1, 2, 3, 4):
        if s in empty:
            cur += str(s)
        elif cur:
            out.append(cur)
            cur = ""
    return out + ([cur] if cur else [])


def additive(base, d, m, col):
    mk = mask_u8(os.path.join(d, m["file"])).astype(np.int32)[..., None]
    c = hex_rgb(col).astype(np.int32)[None, None, :]
    y, x, h, w = m["y"], m["x"], m["h"], m["w"]
    dst = base[y:y + h, x:x + w]
    base[y:y + h, x:x + w] = mix(np.minimum(255, dst + c), dst, (mk * 255) >> 8)


def normal(base, d, p):
    px = read_u8(os.path.join(d, p["file"])).astype(np.int32)
    y, x, h, w = p["y"], p["x"], p["h"], p["w"]
    base[y:y + h, x:x + w] = mix(px[..., :3], base[y:y + h, x:x + w], px[..., 3:4])


def compose(d, man, idx, variant, colors, filament=None, led=None):
    """colors[i] = '#RRGGBB', or '' / 'none' for an empty slot (its bay is drawn without a spool)."""
    f = man["frames"][idx] if "frames" in man else man      # the ACE still has its layers at the top level
    base = read_u8(os.path.join(d, f[variant] if "frames" in man else f["base"]))[..., :3].astype(np.int32)
    lay = f.get("filament", {}).get(variant)
    if lay is not None:
        if filament and filament.strip().lower() not in ("", "none"):
            if lay.get("patch"):
                normal(base, d, lay["patch"])
            if lay.get("mask"):
                additive(base, d, lay["mask"], filament)
        return np.clip(base, 0, 255).astype(np.uint8)
    empty = {i + 1 for i, c in enumerate(colors) if not c.strip() or c.strip().lower() == "none"}
    for r in runs(empty):
        p = f.get("empty_patches", {}).get(r)
        if not p:
            continue
        px = read_u8(os.path.join(d, p["file"])).astype(np.int32)
        y, x, h, w = p["y"], p["x"], p["h"], p["w"]
        base[y:y + h, x:x + w] = mix(px[..., :3], base[y:y + h, x:x + w], px[..., 3:4])
    for s, m in f.get("spool_masks", {}).items():
        if int(s) in empty:
            continue
        additive(base, d, m, colors[int(s) - 1].strip())
    if led:
        s, col = led.split(":")
        m = f.get("leds", {}).get(s)
        if m:
            additive(base, d, m, col)
    return np.clip(base, 0, 255).astype(np.uint8)


def main():
    a = args()
    man = json.load(open(os.path.join(a.dir, "manifest.json")))
    dflt = man.get("spool_tint", {}).get("default_colors") or {"1": "#F2F2EE", "2": "#9EA6B4", "3": "#212721",
                                                                "4": "none"}
    colors = (a.colors or ",".join(dflt[k] for k in ("1", "2", "3", "4"))).split(",")
    if "frames" not in man:
        idxs = [0]
    else:
        idxs = list(range(len(man["frames"]))) if a.frame == "all" else [int(x) for x in a.frame.split(",")]
    imgs = [compose(a.dir, man, i, a.variant, colors, a.filament, a.led) for i in idxs]
    if a.sheet_cols > 0:
        h, w = imgs[0].shape[:2]
        cols = a.sheet_cols
        rows = (len(imgs) + cols - 1) // cols
        sheet = np.zeros((rows * h, cols * w, 3), np.uint8)
        for k, im in enumerate(imgs):
            r, c = divmod(k, cols)
            sheet[r * h:(r + 1) * h, c * w:(c + 1) * w] = im
        write_u8(a.out, sheet)
    else:
        write_u8(a.out, imgs[0])
    print("[composite] wrote", a.out)


main()
