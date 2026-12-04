"""Device turntable v2 (2026-12-02): supersampled renders -> final 8-bit master frames
+ per-slot additive tint masks + manifest.json.  Replaces render_device.py for the device deliverable.

blender -b -P render_turntable.py -- [--layout printer|combo] [--w 340 --h 428] [--ss 4]
        [--step 5] [--hero -28] [--elev 18] [--samples 192] [--mask-samples 128]
        [--out ../device/kobra_printer_master] [--frames 0,18,36] [--only on,off,fil] [--keep-hi]

Default = the Home hero since 2026-12-02: the S1 alone (kobra/printer_only.py), 340x428, elev 18, with the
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
import sys, os, json, math, argparse, runpy, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HOME_RECT = runpy.run_path(str(Path(HERE).parents[1] / "app" / "hero_layout.py"))["HOME_HERO_RECT"]


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--blend", default=os.path.join(HERE, "kobra_s1_combo.blend"))
    p.add_argument("--layout", choices=("combo", "printer"), default="printer",
                   help="printer = the S1 alone (ACE, spools, PTFE loop and cables hidden; the owner keeps "
                        "the ACE beside the printer) with the loaded-filament strand pass 'fil'")
    p.add_argument("--w", type=int, default=None, help="default 340 (printer) / 320 (combo)")
    p.add_argument("--h", type=int, default=None)
    p.add_argument("--ss", type=int, default=None, help="supersampling factor")
    p.add_argument("--step", type=float, default=5.0)
    p.add_argument("--hero", type=float, default=-28.0, help="turntable angle of frame 0")
    p.add_argument("--elev", type=float, default=None, help="default 18 (printer) / 11 (combo)")
    p.add_argument("--samples", type=int, default=None)
    p.add_argument("--mask-samples", type=int, default=None)
    p.add_argument("--out", default=None, help="default ../device/kobra_<layout>_master")
    p.add_argument("--frames", default=None)
    p.add_argument("--only", default=None, help="default on,off,fil (printer) / on,off,mask,empty (combo)")
    p.add_argument("--margin", type=float, default=0.012, help="free border, fraction of frame height")
    p.add_argument("--floor-px", type=int, default=22, help="px under the lowest foot for the reflection")
    p.add_argument("--fade-px", type=int, default=12, help="rows of the bottom fade")
    p.add_argument("--fade-end", type=int, default=418,
                   help="frame row where the floor reflection reaches black (418 = screen y 470 at y0 52)")
    p.add_argument("--peak", type=float, default=216.0, help="highlight shoulder ceiling, 8-bit (UI review H7)")
    p.add_argument("--sharpen", type=float, default=None)
    p.add_argument("--film-width", type=float, default=None, help="Cycles Blackman-Harris filter width")
    p.add_argument("--no-denoise", action="store_true", help="pilot renders without OIDN")
    p.add_argument("--keep-hi", action="store_true", help="keep the supersampled 16-bit renders")
    p.add_argument("--hi-dir", default=None, help="where the supersampled renders go (default <out>/_hi)")
    p.add_argument("--fit-only", action="store_true")
    p.add_argument("--ptfe-t", type=float, default=0.9, help="feed-tube total transmission (printer layout)")
    p.add_argument("--top-t", type=float, default=None,
                   help="top cover total transmission (default: 0.32 for the printer layout, scene value for combo)")
    p.add_argument("--accent", type=float, default=600.0,
                   help="W of the feed-tube accent light (printer layout): a soft top light light-linked to the "
                        "feed tubes + strand ONLY, so the loaded filament reads through the top cover")
    p.add_argument("--ptfe-haze", type=float, default=0.0, help="feed-tube milky diffuse share (near wall with --ptfe-far)")
    p.add_argument("--strand-mm", type=float, default=3.0,
                   help="rendered strand diameter. The thin-wall PTFE shader doesn't refract, so a value above "
                        "1.75 stands in for the tube wall's lens magnification of the strand")
    p.add_argument("--ptfe-rough", type=float, default=0.08, help="feed-tube gloss roughness")
    p.add_argument("--strand-rough", type=float, default=0.32, help="filament strand roughness")
    p.add_argument("--strand-spec", type=float, default=0.5, help="filament strand Specular IOR Level")
    p.add_argument("--studio", default="r4", help="r4 = kobra/studio.py product lighting (2026-12-03); v2 = as saved")
    p.add_argument("--ptfe-far-ext", type=float, default=0.05, help="far-wall haze of the rear (exterior) tube")
    p.add_argument("--accent-cam", type=float, default=60.0, help="strand-only light from the camera side (W)")
    p.add_argument("--tube-cam", type=float, default=0.0, help="tube-only light from the camera side (W): even glow")
    p.add_argument("--ptfe-emit", type=float, default=0.9,
                   help="r4.1: even far-wall glow of the feed tube (emission strength, back-facing hits)")
    p.add_argument("--ptfe-emit-ext", type=float, default=0.09, help="r4.1: the same for the rear hub tube")
    p.add_argument("--tube-front", type=float, default=0.0,
                   help="r4.1: model-fixed glow (W) on the chamber tube's front run, from the printer's front")
    p.add_argument("--tube-gloss", type=int, default=1,
                   help="r4.1: 0 = the tube-only lights leave no glint on the tube's outer wall (diffuse + transmission only)")
    p.add_argument("--tube-cam-ext", type=float, default=None,
                   help="r4.1: if set, --tube-cam lights only the chamber tube and this the rear hub tube (W)")
    p.add_argument("--display-bake", type=int, default=1,
                   help="1 = base frames with the printer's display OFF + a per-frame display layer (gain + uv, "
                        "tools/design3d/integ3d/home/DISPLAY-BAKE.md) the app composites its live status face into; 0 = the screen texture "
                        "baked into the base frames (pre-r4)")
    p.add_argument("--glare-level", type=float, default=48.0,
                   help="display QA: a base pixel inside the display brighter than this (8-bit, display off) "
                        "counts as glare")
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
    p.add_argument("--ptfe-far", type=float, default=0.42,
                   help="PTFE haze on the FAR wall (seen from inside the tube); --ptfe-haze is then the near wall. "
                        "Unset = one haze on both walls (v2)")
    p.add_argument("--tube-frac", type=float, default=0.0,
                   help="1 = one accent on the feed tubes + strand (v2); <1 = the strand keeps the full accent and "
                        "the tubes get their own copy at this fraction (0 = tubes unlit by the accent)")
    p.add_argument("--patch-alpha", choices=("min", "change"), default="min",
                   help="filament patch alpha: min = smallest alpha reproducing the loaded look over the base "
                        "(r4.1, check-colour's Black footprint); change = v2..r4 dilated change mask")
    p.add_argument("--patch-tol", type=float, default=2.0, help="min patch: reproduce within this many LSB")
    p.add_argument("--reuse-hi", action="store_true",
                   help="mask/empty passes: use the supersampled renders already in --hi-dir instead of re-rendering "
                        "(re-derive masks/patches after a post.py change; same seed/samples, so identical input)")
    return p.parse_known_args(argv)[0]


A = args()
_PR = A.layout == "printer"
A.w = A.w or (HOME_RECT[2] if _PR else 320)
A.h = A.h or (HOME_RECT[3] if _PR else 428)
A.ss = A.ss if A.ss is not None else (4 if _PR else 3)
A.samples = A.samples if A.samples is not None else (192 if _PR else 128)
A.mask_samples = A.mask_samples if A.mask_samples is not None else (128 if _PR else 96)
A.sharpen = A.sharpen if A.sharpen is not None else (0.38 if _PR else 0.25)
A.sigma = 0.68 if _PR else 0.8
A.film_width = A.film_width if A.film_width is not None else (1.0 if _PR else 1.5)
A.elev = A.elev if A.elev is not None else (18.0 if _PR else 11.0)
A.only = A.only or ("on,off,fil,disp" if _PR else "on,off,mask,empty")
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
rig.setup_render(W * SS, H * SS, A.samples, denoise=not A.no_denoise)
sc.cycles.filter_width = A.film_width
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.denoising_quality = "HIGH"
if _PR:
    sc.render.use_persistent_data = True
    sc.cycles.adaptive_min_samples = min(48, A.samples)
    sc.cycles.adaptive_threshold = 0.008
    look.printer_surface_detail()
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
    """Project all bounding-box corners with one matrix per angle."""
    from mathutils import Matrix

    if names not in _PTS:
        keep = C.root().rotation_euler.z
        rig.set_turntable(0)
        bpy.context.view_layer.update()
        points = np.asarray(model_points(names), dtype=np.float64)
        _PTS[names] = np.column_stack((points, np.ones(len(points))))
        C.root().rotation_euler.z = keep
        bpy.context.view_layer.update()

    points = _PTS[names]
    projection = cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=W, y=H)
    view = projection @ cam.matrix_world.normalized().inverted()
    low = np.full(2, np.inf)
    high = np.full(2, -np.inf)
    for angle in angles:
        rotation = Matrix.Rotation(math.radians(angle), 4, "Z")
        clip = points @ np.asarray(view @ rotation).T
        xy = 0.5 + 0.5 * clip[:, :2] / clip[:, 3:4]
        low = np.minimum(low, xy.min(axis=0))
        high = np.maximum(high, xy.max(axis=0))
    return low[0], high[0], low[1], high[1]


def fit_camera():
    """Largest model that fits every turntable angle: lens scaled to the tighter of width/height,
    horizontally centred, feet floor_px above the bottom edge."""
    rig.setup_camera(elev_deg=A.elev, focal=85, target=(0, 0, 0.36), dist=3.4)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    angs = ANGLES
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
          f"x {lo_x * W:.1f}..{hi_x * W:.1f}  y(top) {(1 - hi_y) * H:.1f}..{(1 - lo_y) * H:.1f}", flush=True)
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
                                             ptfe_far_ext=A.ptfe_far_ext, accent_cam=A.accent_cam,
                                             tube_cam=A.tube_cam, tube_cam_ext=A.tube_cam_ext,
                                             tube_gloss=bool(A.tube_gloss), tube_front=A.tube_front,
                                             ptfe_emit=A.ptfe_emit, ptfe_emit_ext=A.ptfe_emit_ext)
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


# ------------------------------------------------------------------ printer display layer (tools/design3d/integ3d/home/DISPLAY-BAKE.md)
DISP = bool(_PR and A.display_bake and STUDIO is not None and bpy.data.materials.get("S1_ScreenUI") is not None
            and bpy.data.objects.get("S1_ScreenUI") is not None)
TEX_WH = (200, 120)


def display(mode):
    """The printer's display: 'off' = emission 0 (the base frames: a dark panel under its AR cover);
    'white' = a uniform white texel at the calibrated strength (the gain pass); 'image' = the screen texture."""
    m = bpy.data.materials["S1_ScreenUI"]
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    sock = b.inputs["Emission Color"]
    for l in list(sock.links):
        nt.links.remove(l)
    if mode == "image" and tex is not None:
        nt.links.new(tex.outputs["Color"], sock)
    sock.default_value = (1.0, 1.0, 1.0, 1.0)
    b.inputs["Emission Strength"].default_value = 0.0 if mode == "off" else float(STUDIO["screen_strength"])


def screen_geom():
    """World corners of the active area in contract order TL, TR, BR, BL (= Blender uv (0,1), (1,1), (1,0),
    (0,0): the texture's top-left is uv (0,1)), the outward normal, the camera facing and the projected quad
    (frame pixels, pixel (i, j) covers [i, i+1) x [j, j+1))."""
    ob = bpy.data.objects["S1_ScreenUI"]
    me = ob.data
    uvl = me.uv_layers.active
    poly = me.polygons[0]
    by_uv = {}
    for li in poly.loop_indices:
        u, v = uvl.data[li].uv
        by_uv[(int(round(u)), int(round(v)))] = ob.matrix_world @ me.vertices[me.loops[li].vertex_index].co
    P = [by_uv[k] for k in ((0, 1), (1, 1), (1, 0), (0, 0))]
    ctr = sum(P, Vector()) / 4.0
    n = (ob.matrix_world.to_3x3() @ poly.normal).normalized()
    facing = n.dot((cam.matrix_world.translation - ctr).normalized())
    quad = []
    for p in P:
        v = world_to_camera_view(sc, cam, p)
        quad.append((v.x * W, (1.0 - v.y) * H))
    return facing, quad


def display_border():
    """Normalised render border around the display + its bezel glass for the current angle."""
    pts = []
    for n in ("S1_ScreenGlass", "S1_ScreenUI"):
        ob = bpy.data.objects.get(n)
        if ob is not None:
            pts += [world_to_camera_view(sc, cam, ob.matrix_world @ Vector(c)) for c in ob.bound_box]
    m = 0.015
    return (max(0.0, min(p.x for p in pts) - m), min(1.0, max(p.x for p in pts) + m),
            max(0.0, min(p.y for p in pts) - m), min(1.0, max(p.y for p in pts) + m))


def homography(src, dst):
    """3x3 H with dst ~ H @ (src, 1) for 4 point pairs (a planar quad through a pinhole camera: exact)."""
    M, r = [], []
    for (u, v), (x, y) in zip(src, dst):
        M.append([u, v, 1, 0, 0, 0, -u * x, -v * x])
        r.append(x)
        M.append([0, 0, 0, u, v, 1, -u * y, -v * y])
        r.append(y)
    h = np.linalg.solve(np.array(M, np.float64), np.array(r, np.float64))
    return np.append(h, 1.0).reshape(3, 3)


def uv_map(quad, x0, y0, w, h):
    """Per pixel centre of the rect: texture (u, v), u left->right, v top->bottom, 0..255, clamped (pixels of
    the bezel glow outside the active area take the nearest edge texel)."""
    Hi = np.linalg.inv(homography([(0, 0), (1, 0), (1, 1), (0, 1)], quad))
    ys, xs = np.mgrid[y0:y0 + h, x0:x0 + w].astype(np.float64) + 0.5
    q = Hi @ np.stack([xs.ravel(), ys.ravel(), np.ones(xs.size)])
    u = np.clip(q[0] / q[2], 0.0, 1.0)
    v = np.clip(q[1] / q[2], 0.0, 1.0)
    out = np.empty((h, w, 2), np.uint8)
    out[..., 0] = np.floor(u * 255 + 0.5).reshape(h, w)
    out[..., 1] = np.floor(v * 255 + 0.5).reshape(h, w)
    return out


def glare_qa(base_q, gain, x0, y0, quad):
    """Share of the display's visible active area (inside the quad, gain >= 50 % of its peak) where the base
    frame (display OFF) is brighter than --glare-level: a reflection or highlight that would veil the UI."""
    h, w = gain.shape
    if gain.max() <= 0:
        return None
    ins = _inside(quad, x0, y0, w, h) & (gain >= 0.5 * gain.max())
    if not ins.any():
        return None
    lum = base_q[y0:y0 + h, x0:x0 + w, :3].astype(np.float32).mean(axis=2)
    return round(float(((lum > A.glare_level) & ins).sum()) / float(ins.sum()), 4)


def _inside(quad, x0, y0, w, h):
    ys, xs = np.mgrid[y0:y0 + h, x0:x0 + w].astype(np.float64) + 0.5
    ins = np.ones((h, w), bool)
    for k in range(4):
        (ax, ay), (bx, by) = quad[k], quad[(k + 1) % 4]
        ins &= ((bx - ax) * (ys - ay) - (by - ay) * (xs - ax)) >= 0    # clockwise on screen (y down)
    return ins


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


def min_alpha_patch(base_q, blk_q, a, tol=2.0):
    """Smallest straight alpha (and the RGB that goes with it) that reproduces the loaded look over the runtime
    base to within `tol` LSB.  Target = blk_q over base_q at the feathered change alpha `a` (the v2..r4 look).
    The old patch carried a binary, dilated alpha (255 on any change >= 8 LSB, plus a 1-px ring of unchanged
    pixels); check-colour's Black footprint (patch alpha >= 80 % of its peak where the mask is ~0) then measured
    that ring as 'strand' at dE ~0.  Here alpha is how strongly the pixel changes, so the strongest-alpha
    pixels are the strand itself.  tol 2 LSB is half a 6-bit panel step; the composite moves <= 3 LSB."""
    A0 = np.floor(a * 255 + 0.5)[..., None]
    b = base_q.astype(np.float32)
    t = np.floor((blk_q.astype(np.float32) * A0 + b * (255 - A0) + 127) / 255)
    d = t - b
    d = np.sign(d) * np.maximum(np.abs(d) - tol, 0.0)
    need = np.where(d < 0, -d / np.maximum(b, 1.0), np.where(d > 0, d / np.maximum(255 - b, 1.0), 0.0)).max(axis=2)
    A2 = np.ceil(np.clip(need, 0.0, 1.0) * 255 - 1e-6)
    p = np.where(A2[..., None] > 0, b + d * 255 / np.maximum(A2, 1)[..., None], b)
    return np.clip(np.floor(p + 0.5), 0, 255).astype(np.uint8), A2.astype(np.uint8)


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
    sc.cycles.use_denoising = denoise and not A.no_denoise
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
    if DISP:
        display("off")       # base + filament passes: the display is dark; the app composites the live face
    cam_fit = fit_camera()
    if A.fit_only:
        write_manifest(frames=[], masks={}, cam_fit=cam_fit)
        return
    only = set(A.only.split(","))
    frames = range(N) if A.frames is None else [int(x) for x in A.frames.split(",")]
    masks = {}
    empties = {}
    global fils, disps
    fils = {}
    disps = {}
    fin = dict(sharpen=A.sharpen, sigma=A.sigma, fade_px=A.fade_px, fade_end=A.fade_end, peak=A.peak / 255.0)
    t0 = time.time()
    for i in frames:
        ang = ANGLES[i]
        rig.set_turntable(ang)
        bpy.context.view_layer.update()
        tag = f"f{i:03d}"
        tt = {}
        qb = {}
        strand(False)
        if "on" in only:
            materials.set_chamber_light(True)
            filament_albedo({})
            p = os.path.join(HI, f"on_{tag}.png")
            tt["on"] = render(p, A.samples)
            q = post.finish(post.load(p), W, H, **fin)
            post.save_u8(os.path.join(OUT, "light_on", tag + ".png"), q)
            qb["light_on"] = q
        if "off" in only:
            materials.set_chamber_light(False)
            filament_albedo({})
            p = os.path.join(HI, f"off_{tag}.png")
            tt["off"] = render(p, A.samples)
            q = post.finish(post.load(p), W, H, **fin)
            post.save_u8(os.path.join(OUT, "light_off", tag + ".png"), q)
            qb["light_off"] = q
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
                m = post.mask_from(ref, post.load(ps), W, H, **fin)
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
                m = post.mask_from(blk_hi, post.load(hs["wht"]), W, H, **fin)
                ent = {}
                if A.patch_alpha == "min":
                    base_q = qb.get(v)
                    if base_q is None:
                        base_q = np.floor(post.load(os.path.join(OUT, v, tag + ".png")) * 255 + 0.5).astype(np.uint8)
                    p_rgb, p_a = min_alpha_patch(base_q, blk_q, a, tol=A.patch_tol)
                else:
                    p_rgb = blk_q
                    p_a = np.clip(np.floor(a * 255 + 0.5), 0, 255).astype(np.uint8)
                bb = bbox_of(p_a / 255.0, 0.5 / 255, 2)
                if bb:
                    x0, x1, y0, y1 = bb
                    rgba = np.concatenate([p_rgb[y0:y1, x0:x1], p_a[y0:y1, x0:x1, None]], 2)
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
                          f"{int((p_a > 0).sum())}  alpha peak {int(p_a.max())}", flush=True)
                if ent:
                    fils[tag][v] = ent
            materials.set_chamber_light(True)
        if "disp" in only and DISP:
            # Printer display layer (tools/design3d/integ3d/home/DISPLAY-BAKE.md): per light variant, ref (display off) and white (a uniform
            # white texel at the calibrated strength), same border/seed/samples so noise cancels; gain =
            # filtered(white) - filtered(ref) through the hero chain (255 = adds full white).  uv = the exact
            # perspective map of the active area (homography of its projected corners), shared by both variants.
            facing, quad = screen_geom()
            if facing > 0.02:
                b = display_border()
                gains = {}
                for v, light in (("light_on", True), ("light_off", False)):
                    materials.set_chamber_light(light)
                    hs = {}
                    for k, mode in (("ref", "off"), ("wht", "white")):
                        display(mode)
                        hs[k] = os.path.join(HI, f"disp_{v}_{k}_{tag}.png")
                        if not (A.reuse_hi and os.path.exists(hs[k])):
                            tt[f"d{v[6:]}_{k}"] = render(hs[k], A.mask_samples, adaptive=False, border=b)
                    display("off")
                    gains[v] = post.mask_from(post.load(hs["ref"]), post.load(hs["wht"]), W, H, **fin)
                materials.set_chamber_light(True)
                both = np.maximum(gains["light_on"], gains["light_off"])
                bb = bbox_of(both, 3 / 255, 1)
                if bb:
                    x0, x1, y0, y1 = bb
                    w, h = x1 - x0, y1 - y0
                    uvn = f"display/uv_{tag}.uv8"
                    os.makedirs(os.path.join(OUT, "display"), exist_ok=True)
                    open(os.path.join(OUT, uvn), "wb").write(uv_map(quad, x0, y0, w, h).tobytes())
                    ent = {"facing": round(facing, 4), "quad": [[round(x, 2), round(y, 2)] for x, y in quad]}
                    qa = {}
                    for v in ("light_on", "light_off"):
                        g8 = np.clip(np.floor(gains[v][y0:y1, x0:x1] * 255 + 0.5), 0, 255).astype(np.uint8)
                        gn = f"display/{v}_gain_{tag}.png"
                        post.save_u8(os.path.join(OUT, gn), g8)
                        ent[v] = {"gain": {"file": gn, "x": x0, "y": y0, "w": w, "h": h},
                                  "uv": {"file": uvn, "x": x0, "y": y0, "w": w, "h": h}}
                        if v in qb:
                            qa[v] = glare_qa(qb[v], g8, x0, y0, quad)
                    ent["qa"] = {"gain_peak": {v: int(np.floor(gains[v].max() * 255 + 0.5)) for v in gains},
                                 "glare_frac": qa}
                    disps[tag] = ent
                    print(f"[disp] {tag}: facing {facing:.3f} rect {w}x{h} gain peak "
                          f"{ent['qa']['gain_peak']} glare {qa}", flush=True)
        if not A.keep_hi:
            for f in os.listdir(HI):
                if tag in f:
                    os.remove(os.path.join(HI, f))
        el = time.time() - t0
        print(f"[turntable] frame {i}/{N} angle {ang:.1f} " +
              " ".join(f"{k}={v:.1f}s" for k, v in tt.items()) + f" total={el / 60:.1f}min", flush=True)
        write_manifest(frames=[i], masks=masks, cam_fit=cam_fit, empties=empties)


fils = {}
disps = {}


def write_manifest(frames, masks, cam_fit, empties=None):
    mpath = os.path.join(OUT, "manifest.json")
    geometry = {"layout": A.layout, "width": W, "height": H, "frame_count": N,
                "step_deg": A.step, "hero_angle_deg": A.hero % 360}
    old = {}
    if os.path.exists(mpath):
        with open(mpath, encoding="utf-8") as stream:
            old = json.load(stream)
        if any(old.get(key) != value for key, value in geometry.items()):
            old = {}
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
        if DISP and "disp" in A.only.split(","):
            if tag in disps:
                f["display"] = disps[tag]
            else:
                f.pop("display", None)      # faces away / fully occluded at this angle
        oldf[i] = f
    man = {
        "name": ("Anycubic Kobra S1 Combo turntable" if A.layout == "combo"
                 else "Anycubic Kobra S1 turntable (printer alone; the ACE Pro stands beside it)"),
        **geometry,
        "version": 2,
        "background": "#000000",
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
                   "downsample": "Lanczos-3 in display space", "sharpen": A.sharpen, "sharpen_sigma": A.sigma,
                   "film_filter_width": A.film_width, "denoise": "off" if A.no_denoise else "OIDN High, accurate guides",
                   "adaptive_threshold": sc.cycles.adaptive_threshold,
                   "adaptive_min_samples": sc.cycles.adaptive_min_samples,
                   "highlight_peak": A.peak,
                   "dither": "static TPDF +-1 LSB in the darks (fades out 24..64/255), smooth toe to #000",
                   "bottom_fade_px": A.fade_px, "bottom_fade_end_row": A.fade_end,
                   "screen_texture": ("none: the display is OFF in the base frames; see 'display'" if DISP
                                      else "our app's Home (device/screen_ui_r5.png)")},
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
                   "rendered black over the empty tube; alpha = the smallest that reproduces it within "
                   "patch_tol LSB, so alpha tracks how strongly a pixel changes), then frames[i].filament[variant].mask (8-bit grey = "
                   "alpha; image_recolor = filament colour, recolor_opa 255, blend ADDITIVE). Either key may be "
                   "missing where the strand is not visible at that angle. No filament loaded: base only.",
            "look": {"ptfe_t": A.ptfe_t, "ptfe_haze": A.ptfe_haze, "accent_w": A.accent,
                     "strand_mm": A.strand_mm, "ptfe_rough": A.ptfe_rough, "strand_rough": A.strand_rough,
                     "strand_spec": A.strand_spec, "tube_frac": A.tube_frac, "ptfe_far": A.ptfe_far,
                     "ptfe_far_ext": A.ptfe_far_ext, "accent_cam_w": A.accent_cam, "tube_cam_w": A.tube_cam, "tube_cam_ext_w": A.tube_cam_ext, "tube_gloss": bool(A.tube_gloss), "tube_front_w": A.tube_front, "ptfe_emit": A.ptfe_emit, "ptfe_emit_ext": A.ptfe_emit_ext,
                     "patch_alpha": A.patch_alpha, "patch_tol": A.patch_tol,
                     "top_t": A.top_t if A.top_t is not None else printer_only.FINAL["top_t"]},
        }
    if STUDIO is not None:
        man["studio"] = {k: (list(v) if isinstance(v, tuple) else v) for k, v in STUDIO.items()
                         if not isinstance(v, dict)}
        man["studio"].update({k: {kk: (list(vv) if isinstance(vv, tuple) else vv) for kk, vv in v.items()}
                              for k, v in STUDIO.items() if isinstance(v, dict)})
    if DISP:
        man["display"] = {
            "texture": list(TEX_WH), "blend": "additive", "uv_bits": 8,
            "math": "out = min(255, base + (gain * tex(u, v) + 127) // 255) per channel; tex = sRGB 8-bit face "
                    "texel; tex(u, v) samples x = u * (W - 1) / 255, y = v * (H - 1) / 255 (bilinear preferred)",
            "how": "after the filament layers, composite the current status face into frames[i].display[variant] "
                   "(gain: 8-bit grey, uv: 2 bytes/px u,v interleaved, row-major, same rect). No 'display' key "
                   "in a frame = the display faces away or is hidden there: show the status elsewhere.",
            "quad": "texture corners TL, TR, BR, BL (u,v = (0,0), (1,0), (1,1), (0,1)) in frame pixels; pixel "
                    "(i, j) covers [i, i+1) x [j, j+1)",
            "white_level": "a white texel at the display centre facing the camera reads ~200/255",
            "emission_strength_white": float(STUDIO["screen_strength"]),
            "qa": f"frames[i].display.qa.glare_frac = share of the visible active area where the display-off "
                  f"base is > {A.glare_level:.0f}/255 (acceptance < 0.10)",
        }
    with open(mpath + ".tmp", "w", encoding="utf-8") as stream:
        json.dump(man, stream, indent=1)
    os.replace(mpath + ".tmp", mpath)


main()
