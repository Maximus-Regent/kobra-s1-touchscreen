"""Device turntable v2 (2026-12-02): supersampled renders -> final 8-bit master frames
+ per-slot additive tint masks + manifest.json.  Replaces render_device.py for the device deliverable.

blender -b -P render_turntable.py -- [--layout printer|combo] [--w 336 --h 428] [--ss 3]
        [--step 5] [--hero -28] [--elev 18] [--samples 128] [--mask-samples 96]
        [--out ../device/kobra_printer_master] [--frames 0,18,36] [--only on,off,fil] [--keep-hi]

Default = the Home hero since 2026-12-02: the S1 alone (kobra/printer_only.py), 336x428, elev 18, with the
loaded-filament 'fil' pass.  --layout combo is the earlier printer + ACE-on-top hero (masks + empty bays).

Per frame (camera + lights fixed, the model turns like on a real product turntable):
  on   : chamber light ON,  all filament albedo 0  (adaptive sampling + OIDN)    -> light_on/fNNN.png
  off  : chamber light OFF, all filament albedo 0                                 -> light_off/fNNN.png
  mask : inside a render border around the ACE Pro only, fixed samples/seed, no adaptive:
         ref (albedo 0) and one render per slot with that slot's filament white; mask_s =
         filtered(slot) - filtered(ref)  (same Lanczos/sharpen chain as the base)  -> spool/sS_fNNN.png
Runtime: base frame, then for each loaded slot draw its mask (8-bit grey = alpha) at (x, y) with
image_recolor = slot colour, recolor_opa 255, blend ADDITIVE.  base + colour*mask == the render with
that filament colour (display-space additive; exact where the base under the spool is black).
"""
import sys, os, json, math, argparse, time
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
    p.add_argument("--layout", choices=("combo", "printer"), default="printer",
                   help="printer = the S1 alone (ACE, spools, PTFE loop and cables hidden; the owner keeps "
                        "the ACE beside the printer) with the loaded-filament strand pass 'fil'")
    p.add_argument("--w", type=int, default=None, help="default 336 (printer) / 320 (combo)")
    p.add_argument("--h", type=int, default=428)
    p.add_argument("--ss", type=int, default=3, help="supersampling factor")
    p.add_argument("--step", type=float, default=5.0)
    p.add_argument("--hero", type=float, default=-28.0, help="turntable angle of frame 0")
    p.add_argument("--elev", type=float, default=None, help="default 18 (printer) / 11 (combo)")
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--mask-samples", type=int, default=96)
    p.add_argument("--out", default=None, help="default ../device/kobra_<layout>_master")
    p.add_argument("--frames", default=None)
    p.add_argument("--only", default=None, help="default on,off,fil (printer) / on,off,mask,empty (combo)")
    p.add_argument("--margin", type=float, default=0.012, help="free border, fraction of frame height")
    p.add_argument("--floor-px", type=int, default=22, help="px under the lowest foot for the reflection")
    p.add_argument("--fade-px", type=int, default=12, help="rows of the bottom fade")
    p.add_argument("--fade-end", type=int, default=418,
                   help="frame row where the floor reflection reaches black (418 = screen y 470 at y0 52)")
    p.add_argument("--peak", type=float, default=216.0, help="highlight shoulder ceiling, 8-bit (UI review H7)")
    p.add_argument("--sharpen", type=float, default=0.25)
    p.add_argument("--keep-hi", action="store_true", help="keep the supersampled 16-bit renders")
    p.add_argument("--hi-dir", default=None, help="where the supersampled renders go (default <out>/_hi)")
    p.add_argument("--fit-only", action="store_true")
    p.add_argument("--ptfe-t", type=float, default=0.8, help="feed-tube total transmission (printer layout)")
    p.add_argument("--top-t", type=float, default=None,
                   help="top cover total transmission (default: 0.32 for the printer layout, scene value for combo)")
    p.add_argument("--accent", type=float, default=250.0,
                   help="W of the feed-tube accent light (printer layout): a soft top light light-linked to the "
                        "feed tubes + strand ONLY, so the loaded filament reads through the top cover")
    p.add_argument("--ptfe-haze", type=float, default=0.10, help="feed-tube milky diffuse share")
    p.add_argument("--strand-mm", type=float, default=1.75,
                   help="rendered strand diameter. The thin-wall PTFE shader doesn't refract, so a value above "
                        "1.75 stands in for the tube wall's lens magnification of the strand")
    p.add_argument("--ptfe-rough", type=float, default=0.3, help="feed-tube gloss roughness")
    p.add_argument("--strand-rough", type=float, default=0.32, help="filament strand roughness")
    p.add_argument("--strand-spec", type=float, default=0.5, help="filament strand Specular IOR Level")
    p.add_argument("--studio", default="r4", help="r4 = kobra/studio.py product lighting (2026-12-03); v2 = as saved")
    p.add_argument("--ptfe-far-ext", type=float, default=None, help="far-wall haze of the rear (exterior) tube")
    p.add_argument("--accent-cam", type=float, default=0.0, help="strand-only light from the camera side (W)")
    p.add_argument("--tubes-rig", type=int, default=0,
                   help="0 = the studio rig lights skip the PTFE feed tubes (their glow is the tube accent only; "
                        "the rear tube otherwise glowed white under the key and hid white filament)")
    p.add_argument("--studio-kv", default="", help="studio overrides: 'chamber_fill=14,top_scale=1.2,...' (floats)")
    p.add_argument("--view-look", default=None, help="studio: AgX look, e.g. 'AgX - Medium High Contrast'")
    p.add_argument("--key-w", type=float, default=None)
    p.add_argument("--fill-w", type=float, default=None)
    p.add_argument("--rim-scale", type=float, default=None)
    p.add_argument("--world", type=float, default=None)
    p.add_argument("--door-t", type=float, default=None)
    p.add_argument("--exposure", type=float, default=None)
    p.add_argument("--screen-image", default=None, help="display texture (default: device/screen_ui_r5.png)")
    p.add_argument("--screen-strength", type=float, default=None)
    p.add_argument("--ptfe-far", type=float, default=None,
                   help="PTFE haze on the FAR wall (seen from inside the tube); --ptfe-haze is then the near wall. "
                        "Unset = one haze on both walls (v2)")
    p.add_argument("--tube-frac", type=float, default=1.0,
                   help="1 = one accent on the feed tubes + strand (v2); <1 = the strand keeps the full accent and "
                        "the tubes get their own copy at this fraction (0 = tubes unlit by the accent)")
    p.add_argument("--reuse-hi", action="store_true",
                   help="mask/empty passes: use the 3x renders already in --hi-dir instead of re-rendering "
                        "(re-derive masks/patches after a post.py change; same seed/samples, so identical input)")
    return p.parse_known_args(argv)[0]


A = args()
_PR = A.layout == "printer"
A.w = A.w or (336 if _PR else 320)
A.elev = A.elev if A.elev is not None else (18.0 if _PR else 11.0)
A.only = A.only or ("on,off,fil" if _PR else "on,off,mask,empty")
if A.out is None:
    A.out = os.path.join(HERE, "..", "device", f"kobra_{A.layout}_master")
bpy.ops.wm.open_mainfile(filepath=A.blend)
from kobra import rig, materials, common as C, look
look.apply()   # idempotent: the latest look-dev even if the .blend predates it
import post

sc = bpy.context.scene
for _ob in bpy.data.objects:          # loose floor cords inflate the bounds and read as clutter
    if "PowerCord" in _ob.name:
        _ob.hide_render = True

W, H, SS = A.w, A.h, A.ss
rig.setup_render(W * SS, H * SS, A.samples)
sc.render.dither_intensity = 0.0      # we dither ourselves after downsampling
sc.render.image_settings.color_depth = "16"
sc.render.image_settings.compression = 15
sc.cycles.use_animated_seed = False
cam = sc.camera
cd = cam.data
OUT = os.path.abspath(A.out)
HI = os.path.abspath(A.hi_dir) if A.hi_dir else os.path.join(OUT, "_hi")
for d in ("light_on", "light_off", "spool" if A.layout == "combo" else "filament"):
    os.makedirs(os.path.join(OUT, d), exist_ok=True)
os.makedirs(HI, exist_ok=True)

N = int(round(360 / A.step))
ANGLES = [A.hero + i * A.step for i in range(N)]


# ------------------------------------------------------------------ framing
def model_points(names=None):
    pts = []
    for ob in bpy.data.objects:
        if ob.type not in ("MESH", "CURVE", "FONT") or ob.hide_render:
            continue
        if ob.name == "Floor" or C.collection("RIG") in ob.users_collection:
            continue
        if names is not None and not names(ob):
            continue
        for c in ob.bound_box:
            pts.append(ob.matrix_world @ Vector(c))
    return pts


_PTS = {}


def extent(angles, names=None):
    """Projected bounds over turntable angles. Bound-box corners are collected once at angle 0 and
    rotated analytically (a depsgraph update per angle is very slow with this many modifiers)."""
    from mathutils import Matrix
    key = id(names)
    if key not in _PTS:
        keep = C.root().rotation_euler.z
        rig.set_turntable(0)
        bpy.context.view_layer.update()
        _PTS[key] = model_points(names)
        C.root().rotation_euler.z = keep       # never leave the model at 0 deg (frames render after this)
        bpy.context.view_layer.update()
    pts = _PTS[key]
    lo_x = lo_y = 1e9
    hi_x = hi_y = -1e9
    for ang in angles:
        R = Matrix.Rotation(math.radians(ang), 4, "Z")
        for p in pts:
            v = world_to_camera_view(sc, cam, R @ p)
            lo_x, hi_x = min(lo_x, v.x), max(hi_x, v.x)
            lo_y, hi_y = min(lo_y, v.y), max(hi_y, v.y)
    return lo_x, hi_x, lo_y, hi_y


def fit_camera():
    """Largest model that fits every turntable angle: lens scaled to the tighter of width/height,
    horizontally centred, feet floor_px above the bottom edge."""
    rig.setup_camera(elev_deg=A.elev, focal=85, target=(0, 0, 0.36), dist=3.4)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    angs = list(range(0, 360, 5))
    lo_x, hi_x, lo_y, hi_y = extent(angs)
    aspect = W / H
    span_y = hi_y - lo_y
    span_x = (hi_x - lo_x) * aspect
    avail_y = 1 - 2 * A.margin - A.floor_px / H
    avail_x = (1 - 2 * A.margin) * aspect
    k = min(avail_y / span_y, avail_x / span_x)
    cd.lens = 85 * k
    bpy.context.view_layer.update()
    lo_x, hi_x, lo_y, hi_y = extent(angs)
    cd.shift_y += (lo_y - (A.floor_px / H))
    cd.shift_x += ((lo_x + hi_x) / 2 - 0.5) * aspect  # shift units = sensor height (vertical fit)
    bpy.context.view_layer.update()
    lo_x, hi_x, lo_y, hi_y = extent(angs)
    print(f"[fit] lens={cd.lens:.2f} shift=({cd.shift_x:.4f},{cd.shift_y:.4f}) "
          f"x {lo_x * W:.1f}..{hi_x * W:.1f}  y(top) {(1 - hi_y) * H:.1f}..{(1 - lo_y) * H:.1f}")
    return dict(lens=cd.lens, shift_x=cd.shift_x, shift_y=cd.shift_y)


# ------------------------------------------------------------------ layout
if A.layout == "printer":
    from kobra import printer_only
    STRAND_TUBES = printer_only.FEED_TUBES
    STRAND, STRAND_BSDF = printer_only.apply(top_t=A.top_t if A.top_t is not None else printer_only.FINAL["top_t"],
                                             ptfe_t=A.ptfe_t, ptfe_haze=A.ptfe_haze, accent=A.accent,
                                             strand_mm=A.strand_mm, ptfe_rough=A.ptfe_rough,
                                             strand_rough=A.strand_rough, strand_spec=A.strand_spec,
                                             tube_frac=A.tube_frac, ptfe_far=A.ptfe_far,
                                             ptfe_far_ext=A.ptfe_far_ext, accent_cam=A.accent_cam)
else:
    if A.top_t is not None:
        C.glass("S1_TopPC", tint=C.srgb("#45484D"), rough=0.0, ior=1.585, total_T=A.top_t, haze=0.03)
    STRAND, STRAND_BSDF = [], None

STUDIO = None
if A.studio == "r4":
    from kobra import studio
    _ov = {}
    if A.key_w is not None:
        _ov["key"] = dict(studio.STUDIO["key"], w=A.key_w)
    if A.fill_w is not None:
        _ov["fill"] = dict(studio.STUDIO["fill"], w=A.fill_w)
    for _kv in [kv for kv in A.studio_kv.split(",") if kv]:
        _k, _v = _kv.split("=")
        _ov[_k.strip()] = float(_v)
    STUDIO = studio.apply(look=A.view_look, rim_scale=A.rim_scale, world=A.world, door_t=A.door_t,
                          exposure=A.exposure, screen_strength=A.screen_strength, **_ov)
    studio.screen(STUDIO, image=os.path.abspath(A.screen_image or os.path.join(HERE, "..", "device",
                                                                              "screen_ui_r5.png")))
    if _PR and not A.tubes_rig:
        studio._exclude("STUDIO_TUBES", [bpy.data.objects.get(n) for n in STRAND_TUBES], studio.RIG_LIGHTS)


def strand(show, albedo=0.0):
    for ob in STRAND:
        ob.hide_render = not show
    if STRAND_BSDF is not None:
        STRAND_BSDF.inputs["Base Color"].default_value = (albedo, albedo, albedo, 1)


def _strand_names(ob):
    return ob.name.startswith("Filament_Feed_")


def strand_border(ang):
    keep = [ob.hide_render for ob in STRAND]
    for ob in STRAND:            # model_points() skips hidden objects; the strand is hidden between passes
        ob.hide_render = False
    lo_x, hi_x, lo_y, hi_y = extent([ang], _strand_names)
    for ob, k in zip(STRAND, keep):
        ob.hide_render = k
    m = 0.03
    return max(0.0, lo_x - m), min(1.0, hi_x + m), max(0.0, lo_y - m), min(1.0, hi_y + m)


def change_alpha(a_q, b_q):
    """Feathered alpha of where two finished 8-bit frames differ (>2 LSB, smoothstep to 8, 1 px dilate)."""
    d = np.abs(a_q.astype(np.int32) - b_q.astype(np.int32)).max(axis=2).astype(np.float32)
    t = np.clip((d - 2.0) / 6.0, 0.0, 1.0)
    return _dilate(t * t * (3 - 2 * t), 1)


def bbox_of(a, thr, pad):
    ys, xs = np.where(a > thr)
    if len(xs) < 12:
        return None
    return (max(0, int(xs.min()) - pad), min(W, int(xs.max()) + 1 + pad),
            max(0, int(ys.min()) - pad), min(H, int(ys.max()) + 1 + pad))


# ------------------------------------------------------------------ passes
FIL = [bpy.data.materials.get(f"Filament_S{s}") for s in (1, 2, 3, 4)]


def _fil_bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def filament_albedo(per_slot):
    for s, m in enumerate(FIL, start=1):
        if m is None:
            continue
        v = per_slot.get(s, 0.0)
        _fil_bsdf(m).inputs["Base Color"].default_value = (v, v, v, 1)


def _ace_names(ob):
    return C.collection("SPOOLS") in ob.users_collection or ob.name in ("ACE_Lid", "ACE_Base")


def ace_border(ang):
    """Normalised render border around the ACE spool bay (+ lid) for this angle."""
    lo_x, hi_x, lo_y, hi_y = extent([ang], _ace_names)
    m = 0.02
    return max(0.0, lo_x - m), min(1.0, hi_x + m), max(0.0, lo_y - m), min(1.0, hi_y + m)


# Empty bays come as runs of ADJACENT empty slots (1, 2, 3, 4, 12, 23, 34, 123, 234, 1234): patches of
# different runs are separated by at least one loaded spool, so they never overlap at runtime, while a
# per-slot patch would re-paint a neighbour's flange that is itself empty (ghost spools).
RUNS = ["1", "2", "3", "4", "12", "23", "34", "123", "234", "1234"]


def slot_objects(s):
    """Everything that disappears when slot s is empty: its spool (barrel + flanges) and its filament."""
    return [ob for ob in bpy.data.objects
            if ob.name.startswith(f"Spool_S{s}_") or ob.name.startswith(f"Filament_S{s}")]


def _dilate(a, r=1):
    out = a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out = np.maximum(out, np.roll(np.roll(a, dy, 0), dx, 1))
    return out


def render(path, samples, adaptive=True, denoise=True, border=None, seed=7):
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = adaptive
    sc.cycles.use_denoising = denoise
    sc.cycles.seed = seed
    if border:
        sc.render.use_border = True
        sc.render.use_crop_to_border = False
        sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = border
    else:
        sc.render.use_border = False
    sc.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def main():
    cam_fit = fit_camera()
    if A.fit_only:
        write_manifest(frames=[], masks={}, cam_fit=cam_fit)
        return
    only = set(A.only.split(","))
    frames = range(N) if A.frames is None else [int(x) for x in A.frames.split(",")]
    masks = {}
    empties = {}
    global fils
    fils = {}
    fin = dict(sharpen=A.sharpen, fade_px=A.fade_px, fade_end=A.fade_end, peak=A.peak / 255.0)
    t0 = time.time()
    for i in frames:
        ang = ANGLES[i]
        rig.set_turntable(ang)
        bpy.context.view_layer.update()
        tag = f"f{i:03d}"
        tt = {}
        strand(False)
        if "on" in only:
            materials.set_chamber_light(True)
            filament_albedo({})
            p = os.path.join(HI, f"on_{tag}.png")
            tt["on"] = render(p, A.samples)
            q = post.finish(post.load(p), W, H, sharpen=A.sharpen, fade_px=A.fade_px, fade_end=A.fade_end, peak=A.peak / 255.0)
            post.save_u8(os.path.join(OUT, "light_on", tag + ".png"), q)
        if "off" in only:
            materials.set_chamber_light(False)
            filament_albedo({})
            p = os.path.join(HI, f"off_{tag}.png")
            tt["off"] = render(p, A.samples)
            q = post.finish(post.load(p), W, H, sharpen=A.sharpen, fade_px=A.fade_px, fade_end=A.fade_end, peak=A.peak / 255.0)
            post.save_u8(os.path.join(OUT, "light_off", tag + ".png"), q)
            materials.set_chamber_light(True)
        if "mask" in only:
            materials.set_chamber_light(True)
            b = ace_border(ang)
            filament_albedo({})
            pr = os.path.join(HI, f"ref_{tag}.png")
            if not (A.reuse_hi and os.path.exists(pr)):
                tt["ref"] = render(pr, A.mask_samples, adaptive=False, border=b)
            ref = post.load(pr)
            masks[tag] = {}
            for s in (1, 2, 3, 4):
                filament_albedo({s: 1.0})
                ps = os.path.join(HI, f"s{s}_{tag}.png")
                if not (A.reuse_hi and os.path.exists(ps)):
                    tt[f"s{s}"] = render(ps, A.mask_samples, adaptive=False, border=b)
                m = post.mask_from(ref, post.load(ps), W, H, sharpen=A.sharpen, fade_px=A.fade_px,
                                   fade_end=A.fade_end, peak=A.peak / 255.0)
                # bbox from clearly-visible filament (> 12/255) padded by 4 px: keeps the AA edges and
                # the bounce light next to the spool, drops far-away denoiser specks (tiny, cheap masks)
                ys, xs = np.where(m > 12 / 255)
                if len(xs) < 12:
                    masks[tag][s] = None
                    continue
                pad = 4
                x0, x1 = max(0, int(xs.min()) - pad), min(W, int(xs.max()) + 1 + pad)
                y0, y1 = max(0, int(ys.min()) - pad), min(H, int(ys.max()) + 1 + pad)
                crop = np.clip(np.floor(m[y0:y1, x0:x1] * 255 + 0.5), 0, 255).astype(np.uint8)
                name = f"s{s}_{tag}.png"
                post.save_u8(os.path.join(OUT, "spool", name), crop)
                masks[tag][s] = {"file": f"spool/{name}", "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
            filament_albedo({})
        if "empty" in only:
            # Empty bay: render with slot s's spool + filament removed (same border/seed/samples as the
            # masks, so noise cancels), finish it through the base chain, and keep an RGBA patch whose
            # alpha is a feathered map of where the image changed. Runtime: draw it with normal blending
            # over the base, before the tint masks.  An empty slot then shows the real empty bay.
            materials.set_chamber_light(True)
            filament_albedo({})
            b = ace_border(ang)
            pr = os.path.join(HI, f"ref_{tag}.png")
            if not os.path.exists(pr):
                tt["ref"] = render(pr, A.mask_samples, adaptive=False, border=b)
            ref_q = post.finish(post.load(pr), W, H, **fin).astype(np.int32)
            empties[tag] = {}
            for s in RUNS:
                obs = [ob for k in s for ob in slot_objects(int(k))]
                for ob in obs:
                    ob.hide_render = True
                pe = os.path.join(HI, f"e{s}_{tag}.png")
                if not (A.reuse_hi and os.path.exists(pe)):
                    tt[f"e{s}"] = render(pe, A.mask_samples, adaptive=False, border=b)
                for ob in obs:
                    ob.hide_render = False
                e_q = post.finish(post.load(pe), W, H, **fin)
                d = np.abs(e_q.astype(np.int32) - ref_q).max(axis=2).astype(np.float32)
                t = np.clip((d - 2.0) / 6.0, 0.0, 1.0)
                a = _dilate(t * t * (3 - 2 * t), 1)
                ys, xs = np.where(a > 0.02)
                if len(xs) < 12:
                    empties[tag][s] = None
                    continue
                pad = 2
                x0, x1 = max(0, int(xs.min()) - pad), min(W, int(xs.max()) + 1 + pad)
                y0, y1 = max(0, int(ys.min()) - pad), min(H, int(ys.max()) + 1 + pad)
                rgba = np.concatenate([e_q[y0:y1, x0:x1],
                                       np.clip(np.floor(a[y0:y1, x0:x1, None] * 255 + 0.5), 0, 255).astype(np.uint8)],
                                      axis=2)
                name = f"e{s}_{tag}.png"
                post.save_u8(os.path.join(OUT, "spool", name), rgba)
                empties[tag][s] = {"file": f"spool/{name}", "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
        if "fil" in only and STRAND:
            # Loaded filament: per light variant, ref (no strand) / strand black / strand white, all with the
            # same border/seed/samples so noise cancels.  patch = strand-black over the empty tube (RGBA,
            # normal blend, feathered change alpha); mask = filtered(white) - filtered(black) (additive tint).
            b = strand_border(ang)
            fils[tag] = {}
            for v, light in (("light_on", True), ("light_off", False)):
                materials.set_chamber_light(light)
                hs = {}
                for k, show, alb in (("ref", False, 0.0), ("blk", True, 0.0), ("wht", True, 1.0)):
                    strand(show, alb)
                    hs[k] = os.path.join(HI, f"fil_{v}_{k}_{tag}.png")
                    if not (A.reuse_hi and os.path.exists(hs[k])):
                        tt[f"{v[6:]}_{k}"] = render(hs[k], A.mask_samples, adaptive=False, border=b)
                strand(False)
                ref_q = post.finish(post.load(hs["ref"]), W, H, **fin)
                blk_hi = post.load(hs["blk"])
                blk_q = post.finish(blk_hi, W, H, **fin)
                a = change_alpha(blk_q, ref_q)
                m = post.mask_from(blk_hi, post.load(hs["wht"]), W, H, sharpen=A.sharpen, fade_px=A.fade_px,
                                   fade_end=A.fade_end, peak=A.peak / 255.0)
                ent = {}
                bb = bbox_of(a, 0.02, 2)
                if bb:
                    x0, x1, y0, y1 = bb
                    rgba = np.concatenate([blk_q[y0:y1, x0:x1],
                                           np.clip(np.floor(a[y0:y1, x0:x1, None] * 255 + 0.5), 0, 255).astype(np.uint8)], 2)
                    name = f"{v}_patch_{tag}.png"
                    post.save_u8(os.path.join(OUT, "filament", name), rgba)
                    ent["patch"] = {"file": f"filament/{name}", "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
                bb = bbox_of(m, 6 / 255, 3)
                if bb:
                    x0, x1, y0, y1 = bb
                    crop = np.clip(np.floor(m[y0:y1, x0:x1] * 255 + 0.5), 0, 255).astype(np.uint8)
                    name = f"{v}_mask_{tag}.png"
                    post.save_u8(os.path.join(OUT, "filament", name), crop)
                    ent["mask"] = {"file": f"filament/{name}", "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
                    vis = (m > 6 / 255).sum()
                    print(f"[fil] {tag} {v}: mask px>6: {int(vis)}  max {m.max() * 255:.0f}  patch px: "
                          f"{int((a > 0.02).sum())}", flush=True)
                if ent:
                    fils[tag][v] = ent
            materials.set_chamber_light(True)
        if not A.keep_hi:
            for f in os.listdir(HI):
                if tag in f:
                    os.remove(os.path.join(HI, f))
        el = time.time() - t0
        print(f"[turntable] frame {i}/{N} angle {ang:.1f} " +
              " ".join(f"{k}={v:.1f}s" for k, v in tt.items()) + f" total={el / 60:.1f}min", flush=True)
        write_manifest(frames=[i], masks=masks, cam_fit=cam_fit, empties=empties)


fils = {}


def write_manifest(frames, masks, cam_fit, empties=None):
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
        if empties and tag in empties:
            f["empty_patches"] = {str(s): v for s, v in empties[tag].items() if v}
        if tag in fils:
            f["filament"] = fils[tag]
        oldf[i] = f
    man = {
        "name": ("Anycubic Kobra S1 Combo turntable" if A.layout == "combo"
                 else "Anycubic Kobra S1 turntable (printer alone; the ACE Pro stands beside it)"),
        "layout": A.layout,
        "version": 2,
        "width": W, "height": H, "background": "#000000",
        "frame_count": N, "step_deg": A.step, "hero_angle_deg": A.hero % 360,
        "angle_convention": "turntable angle; 0 = printer front faces the viewer, positive = the printer's left side turns into view",
        "frame0": "rest / hero 3/4 front-right view; frame i shows hero + i*step",
        "variants": {"light_on": "chamber light on", "light_off": "chamber light off"},
        "spool_tint": {
            "slots": [1, 2, 3, 4],
            "how": "draw base frame, then for each LOADED slot draw its mask at (x,y): 8-bit grey PNG = alpha; "
                   "image_recolor = slot colour, image_recolor_opa = 255, blend_mode = ADDITIVE. "
                   "Empty slots: skip their masks; split the empty slots into runs of adjacent slot numbers "
                   "(e.g. {1,3,4} -> '1', '34') and draw each run's empty_patches entry (RGBA PNG, normal "
                   "blend) BEFORE the masks, so those bays show no spool. Masks and patches are shared by "
                   "light_on and light_off.",
            "mask_format": "8-bit greyscale PNG (value = additive intensity), cropped; x,y,w,h in manifest",
            "default_colors": materials.SLOT_COLORS,
        },
        "render": {"supersampling": SS, "samples": A.samples, "mask_samples": A.mask_samples,
                   "downsample": "Lanczos-3 in display space", "sharpen": A.sharpen,
                   "highlight_peak": A.peak,
                   "dither": "static TPDF +-1 LSB in the darks (fades out 24..64/255), smooth toe to #000",
                   "bottom_fade_px": A.fade_px, "bottom_fade_end_row": A.fade_end,
                   "screen_texture": "our app's Home (device/screen_ui.png)"},
        "camera": {"lens_mm": round(cam_fit["lens"], 3), "sensor_height_mm": cd.sensor_height,
                   "shift_x": round(cam_fit["shift_x"], 5), "shift_y": round(cam_fit["shift_y"], 5),
                   "elevation_deg": A.elev, "distance_m": 3.4, "target": [0, 0, 0.36]},
        "frames": [oldf[k] for k in sorted(oldf)],
    }
    if A.layout == "printer":
        del man["spool_tint"]
        man["filament_tint"] = {
            "what": "the filament currently loaded (active ACE slot), threaded through the printer's feed "
                    "tubes; base frames show NO filament",
            "how": "draw base frame (light_on/light_off); if a filament is loaded, draw "
                   "frames[i].filament[variant].patch (RGBA PNG, straight alpha, blend NORMAL: the strand "
                   "rendered black over the empty tube), then frames[i].filament[variant].mask (8-bit grey = "
                   "alpha; image_recolor = filament colour, recolor_opa 255, blend ADDITIVE). Either key may be "
                   "missing where the strand is not visible at that angle. No filament loaded: base only.",
            "look": {"ptfe_t": A.ptfe_t, "ptfe_haze": A.ptfe_haze, "accent_w": A.accent,
                     "strand_mm": A.strand_mm, "ptfe_rough": A.ptfe_rough, "strand_rough": A.strand_rough,
                     "strand_spec": A.strand_spec, "tube_frac": A.tube_frac, "ptfe_far": A.ptfe_far,
                     "ptfe_far_ext": A.ptfe_far_ext, "accent_cam_w": A.accent_cam,
                     "top_t": A.top_t if A.top_t is not None else printer_only.FINAL["top_t"]},
        }
    json.dump(man, open(mpath, "w"), indent=1)


main()
