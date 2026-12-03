"""Render the on-device turntable: base frames (chamber light on/off) + per-slot filament tint masks.

blender -b -P render_device.py -- [--blend kobra_s1_combo.blend] [--w 304 --h 404] [--step 5]
        [--samples 192] [--mask-samples 48] [--out ../device/kobra_combo] [--frames 0,1,2] [--only base,off,mask]

How the runtime tint works (see README "Spool colours at runtime"):
  base frame  = render with every filament albedo = 0 (black)     -> light_on/fNNN.png, light_off/fNNN.png
  slot mask s = display(render with slot s albedo = 1) - display(base)   (grey, >= 0)
  on screen   = base + slot_colour(sRGB) * mask_s    (LVGL: draw the mask PNG with image_recolor =
                slot colour, recolor_opa 255, blend_mode ADDITIVE)
For a power-law display curve display(c*x) = display(c)*display(x), so this is near-exact where the
base under the spool is dark (it is: the spool region is black in the base frame except lid glints).
"""
import sys, os, json, math, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--blend", default=os.path.join(HERE, "kobra_s1_combo.blend"))
    p.add_argument("--w", type=int, default=304)
    p.add_argument("--h", type=int, default=404)
    p.add_argument("--step", type=float, default=5.0)
    p.add_argument("--hero", type=float, default=-28.0, help="turntable angle of frame 0")
    p.add_argument("--elev", type=float, default=11.0)
    p.add_argument("--samples", type=int, default=192)
    p.add_argument("--mask-samples", type=int, default=48)
    p.add_argument("--out", default=os.path.join(HERE, "..", "device", "kobra_combo"))
    p.add_argument("--frames", default=None)
    p.add_argument("--only", default="base,off,mask")
    p.add_argument("--margin", type=float, default=0.03)
    p.add_argument("--floor-px", type=int, default=16, help="px reserved under the feet for the reflection")
    return p.parse_known_args(argv)[0]


A = args()
bpy.ops.wm.open_mainfile(filepath=A.blend)
from kobra import rig, materials, common as C

sc = bpy.context.scene
# loose floor cords inflate the turntable bounds and read as clutter at 300 px: hide them
for _ob in bpy.data.objects:
    if "PowerCord" in _ob.name:
        _ob.hide_render = True
rig.setup_render(A.w, A.h, A.samples)
sc.render.dither_intensity = 0.0  # dither noise costs ~30 % PNG size; the panel bg is flat black anyway
sc.render.image_settings.compression = 100
cam = sc.camera
cd = cam.data
OUT = os.path.abspath(A.out)
TMP = os.path.join(OUT, "_tmp")
os.makedirs(TMP, exist_ok=True)

N = int(round(360 / A.step))
ANGLES = [A.hero + i * A.step for i in range(N)]


# ---------------------------------------------------------------- framing
def model_points():
    pts = []
    for ob in bpy.data.objects:
        if ob.type not in ("MESH", "CURVE", "FONT") or ob.hide_render:
            continue
        if ob.name == "Floor" or C.collection("RIG") in ob.users_collection:
            continue
        for c in ob.bound_box:
            pts.append(ob.matrix_world @ Vector(c))
    return pts


def fit_camera():
    """Pick focal length + vertical shift so the model fits every turntable angle,
    floor contact sitting floor_px above the bottom edge."""
    rig.setup_camera(elev_deg=A.elev, focal=85, target=(0, 0, 0.36), dist=3.4)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    lo_x = lo_y = 1e9
    hi_x = hi_y = -1e9
    floor_y = 1e9
    for ang in range(0, 360, 10):
        rig.set_turntable(ang)
        bpy.context.view_layer.update()
        for p in model_points():
            v = world_to_camera_view(sc, cam, p)
            lo_x, hi_x = min(lo_x, v.x), max(hi_x, v.x)
            lo_y, hi_y = min(lo_y, v.y), max(hi_y, v.y)
    # vertical extent (normalised 0..1 at focal 85) -> scale focal to fit
    aspect = A.w / A.h
    span_y = hi_y - lo_y
    span_x = (hi_x - lo_x) * aspect  # in units of frame height
    avail_y = 1 - 2 * A.margin - A.floor_px / A.h
    avail_x = (1 - 2 * A.margin) * aspect
    k = min(avail_y / span_y, avail_x / span_x)
    cd.lens = 85 * k
    # recentre: shift so bottom sits at floor_px
    bpy.context.view_layer.update()
    lo_y2 = 1e9
    hi_y2 = -1e9
    for ang in range(0, 360, 10):
        rig.set_turntable(ang)
        bpy.context.view_layer.update()
        for p in model_points():
            v = world_to_camera_view(sc, cam, p)
            lo_y2, hi_y2 = min(lo_y2, v.y), max(hi_y2, v.y)
    want_lo = A.floor_px / A.h + A.margin * 0.5
    cd.shift_y += (lo_y2 - want_lo)  # shift is in units of the larger sensor side (height here)
    print(f"[fit] lens={cd.lens:.1f} shift_y={cd.shift_y:.3f} spans x={span_x:.3f} y={span_y:.3f}")


# ---------------------------------------------------------------- passes
FIL = [bpy.data.materials.get(f"Filament_S{s}") for s in (1, 2, 3, 4)]


def filament_albedo(per_slot):
    for s, m in enumerate(FIL, start=1):
        b = m.node_tree.nodes.get("Principled BSDF")
        v = per_slot.get(s, 0.0)
        b.inputs["Base Color"].default_value = (v, v, v, 1)
        # keep the spec/coat identical between passes so glints cancel in the difference
    return


def render_to(path, samples):
    sc.cycles.samples = samples
    sc.render.filepath = path
    sc.render.image_settings.color_depth = "16" if path.endswith("_16.png") else "8"
    bpy.ops.render.render(write_still=True)


def crush_black(path, thr=3):
    """Force near-black background to exact #000 (so the frame sits seamlessly on the panel's
    true black) and recompress. Pixels with every channel <= thr become 0."""
    import OpenImageIO as oiio
    a = oiio.ImageBuf(path).get_pixels(oiio.UINT8)[..., :3].copy()
    a[a.max(axis=2) <= thr] = 0
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], 3, oiio.UINT8)
    spec.attribute("png:compressionLevel", 9)
    o = oiio.ImageOutput.create(path)
    o.open(path, spec)
    o.write_image(np.ascontiguousarray(a))
    o.close()


def load(path):
    import OpenImageIO as oiio
    b = oiio.ImageBuf(path)
    return b.get_pixels(oiio.FLOAT)[..., :3]


def save_rgba(path, rgba):
    import OpenImageIO as oiio
    h, w = rgba.shape[:2]
    spec = oiio.ImageSpec(w, h, 4, oiio.UINT8)
    spec.attribute("png:compressionLevel", 9)
    out = oiio.ImageOutput.create(path)
    out.open(path, spec)
    out.write_image((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8))
    out.close()


def main():
    fit_camera()
    only = set(A.only.split(","))
    frames = range(N) if A.frames is None else [int(x) for x in A.frames.split(",")]
    for d in ("light_on", "light_off", "spool"):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    masks = {}
    for i in frames:
        ang = ANGLES[i]
        rig.set_turntable(ang)
        tag = f"f{i:03d}"
        if "base" in only or "mask" in only:
            materials.set_chamber_light(True)
            filament_albedo({})
            render_to(os.path.join(OUT, "light_on", tag + ".png"), A.samples)
            crush_black(os.path.join(OUT, "light_on", tag + ".png"))
        if "off" in only:
            materials.set_chamber_light(False)
            filament_albedo({})
            render_to(os.path.join(OUT, "light_off", tag + ".png"), A.samples)
            crush_black(os.path.join(OUT, "light_off", tag + ".png"))
            materials.set_chamber_light(True)
        if "mask" in only:
            # base for the difference at the SAME sample count/seed as the slot passes
            filament_albedo({})
            sc.cycles.seed = 7
            render_to(os.path.join(TMP, "b0_16.png"), A.mask_samples)
            b0 = load(os.path.join(TMP, "b0_16.png"))
            masks[tag] = {}
            for s in (1, 2, 3, 4):
                filament_albedo({s: 1.0})
                render_to(os.path.join(TMP, f"s{s}_16.png"), A.mask_samples)
                d = load(os.path.join(TMP, f"s{s}_16.png")) - b0
                m = np.clip(d.mean(axis=2), 0, 1)
                m[m < 2 / 255] = 0
                ys, xs = np.where(m > 0)
                if len(xs) < 12:
                    masks[tag][s] = None
                    continue
                x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
                crop = m[y0:y1, x0:x1]
                rgba = np.ones((y1 - y0, x1 - x0, 4), np.float32)
                rgba[..., 3] = crop
                # OIIO rows are top-down, same as screen coordinates
                name = f"s{s}_{tag}.png"
                save_rgba(os.path.join(OUT, "spool", name), rgba)
                masks[tag][s] = {"file": f"spool/{name}", "x": int(x0), "y": int(y0),
                                 "w": int(x1 - x0), "h": int(y1 - y0)}
            sc.cycles.seed = 0
            filament_albedo({})
        print(f"[device] frame {i}/{N} angle {ang:.1f}")
    # manifest (merge with an existing one so partial re-renders keep other frames)
    mpath = os.path.join(OUT, "manifest.json")
    old = json.load(open(mpath)) if os.path.exists(mpath) else {}
    oldf = {f["index"]: f for f in old.get("frames", [])}
    for i in frames:
        f = oldf.get(i, {"index": i})
        f["angle_deg"] = round(ANGLES[i] % 360, 2)
        f["light_on"] = f"light_on/f{i:03d}.png"
        f["light_off"] = f"light_off/f{i:03d}.png"
        tag = f"f{i:03d}"
        if tag in masks:
            f["spool_masks"] = {str(s): v for s, v in masks[tag].items() if v}
        oldf[i] = f
    man = {
        "name": "Anycubic Kobra S1 Combo turntable",
        "width": A.w, "height": A.h, "background": "#000000",
        "frame_count": N, "step_deg": A.step, "hero_angle_deg": A.hero % 360,
        "angle_convention": "turntable angle; 0 = printer front faces the viewer, positive = the printer's left side turns into view",
        "frame0": "hero 3/4 view (frame index i shows angle hero + i*step)",
        "variants": {"light_on": "chamber light on", "light_off": "chamber light off"},
        "spool_tint": {
            "slots": [1, 2, 3, 4],
            "how": "draw base frame, then for each slot draw spool mask PNG at (x,y) with image_recolor=slot colour, image_recolor_opa=255, blend_mode=ADDITIVE",
            "mask_format": "RGBA PNG, RGB white, alpha = intensity",
            "default_colors": materials.SLOT_COLORS,
        },
        "camera": {"lens_mm": round(cd.lens, 3), "sensor_height_mm": cd.sensor_height,
                   "shift_y": round(cd.shift_y, 4), "elevation_deg": A.elev, "distance_m": 3.4},
        "frames": [oldf[k] for k in sorted(oldf)],
    }
    json.dump(man, open(mpath, "w"), indent=1)
    print("[device] manifest", mpath)


if __name__ == "__main__":
    main()
