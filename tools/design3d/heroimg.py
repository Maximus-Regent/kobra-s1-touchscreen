"""Shared exact-LVGL hero compositing (design lead).  Used by evidence.py, frame_qa.py, empty_check.py.

expected(master_dir, frame_index, variant, colours, empty) -> HxWx3 uint8, what LVGL 9 draws:
  1. base frame (light_on / light_off)
  2. empty bays: the empty slots split into runs of adjacent slot numbers ({1,3,4} -> "1", "34");
     each run's RGBA patch is drawn as an ARGB8888 image, blend NORMAL, opa 255
  3. tint masks of the loaded slots: ARGB8888 image (RGB 0xFF, A = mask), image_recolor = slot colour,
     recolor_opa 255, blend ADDITIVE
Printer layout (Home hero, no ACE): instead of 2-3, if a filament is loaded (filament = 0xRRGGBB, None = none)
  2'. frames[i].filament[variant].patch  (RGBA, NORMAL: the strand loaded with black filament)
  3'. frames[i].filament[variant].mask   (ADDITIVE, recolour = the filament colour)

Maths copied from LVGL 9 (Rinkhals fork b9fafb8, src/draw/sw/blend/lv_draw_sw_blend_to_rgb888.c), which the
panel and the host renderer both run (XRGB8888 is blended by the rgb888 code with px size 4):
  lv_color_24_24_mix(src, dst, mix): mix == 0 -> dst;  mix >= 253 (LV_OPA_MAX) -> src;
                                     else (src*mix + dst*(255-mix)) >> 8
  NORMAL, opa 255, no mask:   mix = alpha
  ADDITIVE (non-normal path): mix = LV_OPA_MIX2(alpha, opa) = (alpha*255) >> 8,  src = min(255, dst + colour)
  recolor_opa >= 253 replaces the RGB by the recolour exactly.
"""
import os, json
import numpy as np
from PIL import Image


def runs(empty):
    out, cur = [], ""
    for s in (1, 2, 3, 4):
        if s in empty:
            cur += str(s)
        elif cur:
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return out


def _load(path, mode):
    return np.asarray(Image.open(path).convert(mode)).astype(np.int32)


def mix24(src, dst, mix):
    """lv_color_24_24_mix, vectorised (int arrays; mix broadcastable HxWx1)."""
    out = (src * mix + dst * (255 - mix)) >> 8
    out = np.where(mix >= 253, src, out)
    return np.where(mix == 0, dst, out)


def normal_blend(dst, rgba):
    return mix24(rgba[..., :3], dst, rgba[..., 3:4])


def additive(dst, a, c):
    return mix24(np.minimum(255, dst + c), dst, (a * 255) >> 8)


def manifest(master):
    return json.load(open(os.path.join(master, "manifest.json")))


def expected(master, frame, variant="light_on", colours=None, empty=(), man=None, filament=None):
    man = man or manifest(master)
    fr = next(f for f in man["frames"] if f["index"] == frame)
    out = _load(os.path.join(master, fr[variant]), "RGB")
    empty = set(empty)
    for r in runs(empty):
        p = fr.get("empty_patches", {}).get(r)
        if p is None:
            continue
        y, x, h, w = p["y"], p["x"], p["h"], p["w"]
        out[y:y + h, x:x + w] = normal_blend(out[y:y + h, x:x + w], _load(os.path.join(master, p["file"]), "RGBA"))
    for s, m in fr.get("spool_masks", {}).items():
        if int(s) in empty or not colours or colours.get(int(s)) is None:
            continue
        a = _load(os.path.join(master, m["file"]), "L")[..., None]
        col = colours[int(s)]
        c = np.array([(col >> k) & 255 for k in (16, 8, 0)])[None, None, :]
        y, x, h, w = m["y"], m["x"], m["h"], m["w"]
        out[y:y + h, x:x + w] = additive(out[y:y + h, x:x + w], a, c)
    lay = fr.get("filament", {}).get(variant)
    if lay and filament is not None:
        p = lay.get("patch")
        if p:
            y, x, h, w = p["y"], p["x"], p["h"], p["w"]
            out[y:y + h, x:x + w] = normal_blend(out[y:y + h, x:x + w], _load(os.path.join(master, p["file"]), "RGBA"))
        m = lay.get("mask")
        if m:
            a = _load(os.path.join(master, m["file"]), "L")[..., None]
            c = np.array([(filament >> k) & 255 for k in (16, 8, 0)])[None, None, :]
            y, x, h, w = m["y"], m["x"], m["h"], m["w"]
            out[y:y + h, x:x + w] = additive(out[y:y + h, x:x + w], a, c)
    return out.astype(np.uint8)
