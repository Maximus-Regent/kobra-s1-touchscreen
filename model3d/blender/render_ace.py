"""ACE Pro on its own, for the Filament screen (2026-12-02).

blender -b -P render_ace.py -- [--w 384 --h 296] [--ss 4] [--elev 10] [--samples 384] [--mask-samples 192]
                               [--out ../device/ace_master]
blender -b -P render_ace.py -- --still /path/to/ace.png

The owner keeps the ACE Pro beside the printer, so the Home hero is the printer alone and the ACE gets its own
asset: one straight-front still (the official product angle, ~10 deg above), same studio rig and look-dev as the
printer, standing in its own floor pool. Layers (all LVGL-ready, same maths as the printer hero):

  base.png             RGB, every spool loaded with BLACK filament (albedo 0)
  spool/sS.png         per-slot additive tint mask (filtered(slot white) - filtered(base)), recolour = slot colour
  spool/eRUN.png       empty-bay patch for a run of adjacent empty slots (RGBA, straight alpha, NORMAL blend,
                       drawn BEFORE the masks; runs "1".."4","12","23","34","123","234","1234")
  led/lS.png           per-slot tray LED glow (additive; the slot's light pipe lit + a soft bloom), recolour =
                       the highlight colour the UI wants (white = selected, accent = feeding)
  manifest.json        sizes, rects, the bays' x ranges (tap targets / label alignment), draw order

Draw order: base -> empty-bay runs (NORMAL) -> loaded slots' masks (ADDITIVE, slot colour) -> LED of the
highlighted slot (ADDITIVE). Composite once per state change into one XRGB8888 image (see ace_widget.py).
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
    p.add_argument("--w", type=int, default=384)
    p.add_argument("--h", type=int, default=296)
    p.add_argument("--ss", type=int, default=4)
    p.add_argument("--elev", type=float, default=10.0)
    p.add_argument("--yaw", type=float, default=0.0, help="turntable angle (0 = straight front)")
    p.add_argument("--samples", type=int, default=384)
    p.add_argument("--mask-samples", type=int, default=192)
    p.add_argument("--margin", type=float, default=0.018)
    p.add_argument("--floor-px", type=int, default=12)
    p.add_argument("--fade-px", type=int, default=10)
    p.add_argument("--side-px", type=int, default=16, help="fade the floor reflection to black at the side edges")
    p.add_argument("--peak", type=float, default=216.0)
    p.add_argument("--sharpen", type=float, default=0.32)
    p.add_argument("--led-w", type=float, default=80.0, help="tray LED emission strength (W/m2-ish)")
    p.add_argument("--bloom", type=float, default=0.65, help="LED bloom amount (fraction of the core)")
    p.add_argument("--halo", type=float, default=0.35, help="peak of the wide LED halo (fraction of full white)")
    p.add_argument("--halo-sigma", type=float, default=7.0, help="LED halo radius (gaussian sigma, px)")
    p.add_argument("--lip", type=float, default=0.42,
                   help="selected bay: lit lip along the tray's top edge under the bay (fraction of white; 0 = off)")
    p.add_argument("--lip-px", type=int, default=2, help="lit lip height (px)")
    p.add_argument("--world-rot", type=float, default=95.0,
                   help="studio HDRI rotation (deg) for this still; the rig's 120 mirrors a hot spot as a "
                        "floating dash in the lid front")
    p.add_argument("--lid-kick", type=float, default=0.17,
                   help="lid-only copy of the Top light, as a fraction of it (0 = keep the Top on the lid)")
    p.add_argument("--lid-t", type=float, default=0.59,
                   help="ACE lid smoke transmission (materials.py: 0.34; the official front photo shows a lighter smoke)")
    p.add_argument("--lid-haze", type=float, default=0.01,
                   help="ACE lid diffuse haze (materials.py: 0.06 veils the spools milky; 0 loses the lid top against black)")
    p.add_argument("--fil-band", type=float, default=0.045,
                   help="wound-filament layer banding: fine HORIZONTAL bands (around the circumference), albedo "
                        "1-band..1 = +-band/2 (0 = off; review r4: <= +-4 %%)")
    p.add_argument("--band-mm", type=float, default=2.0, help="band feature size around the circumference (mm)")
    p.add_argument("--fil-rough", type=float, default=0.28, help="wound-filament roughness (look.py: 0.22)")
    p.add_argument("--fil-aniso", type=float, default=0.9,
                   help="wound-filament anisotropy, tangent around the spool axis -> horizontal sheen band")
    p.add_argument("--fil-coat", type=float, default=0.12, help="wound-filament clear-coat weight (look.py: 0.25)")
    p.add_argument("--flange", default="#141518", help="spool flange colour (sRGB hex)")
    p.add_argument("--flange-rough", type=float, default=0.51, help="spool flange roughness (satin, not glossy)")
    p.add_argument("--flange-bevel", type=float, default=0.8,
                   help="flange rim bevel (mm): its key-side facet catches the Key as a 1-px specular edge")
    p.add_argument("--smooth-wind", type=int, default=0,
                   help="1 = shade the winding with its smooth cylinder normal (test only: loses the ridges' light)")
    p.add_argument("--wind-depth", type=float, default=0.26, help="strand groove depth in mm for the panel render")
    p.add_argument("--wind-pitch", type=float, default=2.8,
                   help="panel winding pitch in mm, widened enough to resolve at 1:1")
    p.add_argument("--fil-lead", type=int, default=1, help="1 = show the loose filament end (spool -> feed inlet)")
    p.add_argument("--hide", default="", help="debug: comma list of name substrings to hide (look-dev tests)")
    p.add_argument("--studio", default="r4", help="r4 = kobra/studio.py product lighting (same as the printer hero)")
    p.add_argument("--flange-key-only", type=int, default=1,
                   help="1 = of the rig lights only the Key reaches the spool flanges (one key-side edge; the "
                        "fill/rim/top facets lit every rim on both sides and crossed the lid band at ~178)")
    p.add_argument("--out", default=os.path.join(HERE, "..", "device", "ace_master"))
    p.add_argument("--keep-hi", action="store_true")
    p.add_argument("--only", default="base,mask,empty,led")
    p.add_argument("--still", help="render a native 3840-wide 16-bit PNG with the scene's spool colours")
    p.add_argument("--require-gpu", action="store_true", help="stop before rendering if Cycles cannot use a GPU")
    return p.parse_known_args(argv)[0]


A = args()
bpy.ops.wm.open_mainfile(filepath=A.blend)
from kobra import rig, materials, common as C, look
look.apply()
import post

sc = bpy.context.scene
W, H, SS = (3840, round(3840 * A.h / A.w), 1) if A.still else (A.w, A.h, A.ss)
rig.setup_render(W * SS, H * SS, A.samples)
if A.require_gpu and sc.cycles.device != "GPU":
    raise RuntimeError("Cycles could not start an OptiX or CUDA render")
sc.render.filter_size = 1.0
sc.render.dither_intensity = 0.0
sc.render.image_settings.color_depth = "16"
sc.render.image_settings.compression = 15
sc.cycles.use_animated_seed = False
cam = sc.camera
cd = cam.data
OUT = os.path.abspath(A.out)
HI = os.path.join(OUT, "_hi")
FIN = dict(sharpen=A.sharpen, fade_px=A.fade_px, peak=A.peak / 255.0, side_px=A.side_px)

# ------------------------------------------------------------------ the ACE alone, on the floor
KEEP = {"ACE_PRO", "SPOOLS"}
ace_obs = []
for ob in bpy.data.objects:
    cols = {c.name for c in ob.users_collection}
    if ob.type in ("LIGHT", "CAMERA", "EMPTY") or "RIG" in cols or ob.name == "Floor":
        continue
    if cols & KEEP:
        ace_obs.append(ob)
    elif ob.type in ("MESH", "CURVE", "FONT"):
        ob.hide_render = True
rig.set_turntable(A.yaw)
for _ob in bpy.data.objects:
    if any(s and s in _ob.name for s in A.hide.split(",")):
        _ob.hide_render = True


def lid_look(world_rot, kick):
    """The smoked lid is a near-mirror (rough 0.02) and its 38 mm front-top fillet mirrors the big Top softbox as a
    hard near-white bar (~206) across the whole ACE, competing with the LED highlight; the official photo shows a
    soft grey line there.  Product-shot fix: the Top light no longer reaches the glass (like Key/Fill/Strip,
    rig.link_glass_exclusions), and a dim copy of it lights ONLY the lid (light linking) -> a soft grey edge
    (max ~175, mean ~60 instead of ~206/116).  The HDRI is turned to world_rot so its hot spot no longer mirrors
    as a floating dash above bay 2.  Nothing else in the frame changes (chassis / bay means identical)."""
    for nd in sc.world.node_tree.nodes:
        if nd.type == "MAPPING":
            nd.inputs["Rotation"].default_value = (0, 0, math.radians(world_rot))
    top, glass, lid = bpy.data.objects.get("Top"), bpy.data.collections.get("GLASS_NOKEY"), bpy.data.objects.get("ACE_Lid")
    if kick <= 0 or top is None or glass is None or lid is None:
        print("[lid] Top light unchanged")
        return
    top.light_linking.receiver_collection = glass
    k = top.copy()
    k.data = top.data.copy()
    k.name = k.data.name = "LidKick"
    k.data.energy = top.data.energy * kick
    for c in top.users_collection:
        c.objects.link(k)
    lc = bpy.data.collections.get("LID_ONLY") or bpy.data.collections.new("LID_ONLY")
    if lid.name not in lc.objects:
        lc.objects.link(lid)
    for co in lc.collection_objects:
        co.light_linking.link_state = "INCLUDE"
    k.light_linking.receiver_collection = lc
    print(f"[lid] world rot {world_rot}, Top off the glass, LidKick {k.data.energy:.1f} W on the lid only")


lid_look(A.world_rot, A.lid_kick)
STUDIO = None
if A.studio == "r4":
    from kobra import studio
    STUDIO = studio.apply()          # AgX, soft key / fill / subtle rims, low HDRI, low-reflectance lid, no rig
                                     # light on the glass (the LidKick stays: it lights the lid only)


def only_key(obs, lights=("Fill", "RimL", "RimR", "Top", "Strip"), tag="NOFLANGE"):
    """These rig lights stop reaching obs; each gets its OWN copy of its receiver collection (shared ones like
    GLASS_NOKEY also feed the Key), with obs added as EXCLUDE."""
    for n in lights:
        L = bpy.data.objects.get(n)
        if L is None or L.type != "LIGHT":
            continue
        rc = L.light_linking.receiver_collection
        col = bpy.data.collections.new(f"{tag}_{n}")
        if rc is not None:
            states = [(ob, co.light_linking.link_state) for ob, co in zip(rc.objects, rc.collection_objects)]
            for ob, _ in states:
                col.objects.link(ob)
            st = {ob.name: s for ob, s in states}
            for ob, co in zip(col.objects, col.collection_objects):
                co.light_linking.link_state = st[ob.name]
        if STUDIO is not None:
            studio._exclude_in(col, obs)
        else:
            for ob in obs:
                if ob.name not in col.objects:
                    col.objects.link(ob)
            for ob, co in zip(col.objects, col.collection_objects):
                if ob in obs:
                    co.light_linking.link_state = "EXCLUDE"
        L.light_linking.receiver_collection = col


def lid_glass(t, haze):
    """Override the lid smoke (materials.py: T 0.34, haze 0.06).  The haze is a diffuse veil lit by the studio;
    against the official photo it reads milky and softens the spools behind it."""
    ior, rough = (STUDIO["glass_ior"], STUDIO["glass_rough"]) if STUDIO is not None else (1.585, 0.02)
    C.glass("ACE_LidSmoke", tint=C.srgb("#8F9195"), rough=rough, ior=ior, total_T=t, haze=haze)
    # The clear guide sits behind two lid surfaces. Limit its reflection so its
    # vertical fins read as hardware without competing with the winding grooves.
    if bpy.data.objects.get("ACE_LidInsert"):
        C.glass("ACE_GuideClear", tint=C.srgb("#EBEDF0"), rough=0.22, ior=1.18, total_T=0.96)
    print(f"[lid] glass T {t}, haze {haze}, ior {ior}, rough {rough}")


def _wind(m):
    """(winding mesh, centre y, centre z, radius) in its local = Object texture space."""
    ob = next((o for o in bpy.data.objects if o.type == "MESH" and o.data.materials and o.data.materials[0] == m), None)
    if ob is None:
        return None
    bb = ob.bound_box
    return (ob, sum(c[1] for c in bb) / 8, sum(c[2] for c in bb) / 8,
            (max(c[2] for c in bb) - min(c[2] for c in bb)) / 2)


def panel_winding(depth, pitch):
    """Resolve the winding on the panel; the still keeps stock filament dimensions."""
    from kobra import ace as K
    prof = K._wind_profile(depth=depth, pitch=pitch)
    for n, xc in enumerate(K.SPOOL_X, start=1):
        ob = bpy.data.objects.get(f"Filament_S{n}")
        if ob is None:
            continue
        tmp = K.revolve(f"_wind{n}", prof, (xc, K.SPOOL_Y, K.SPOOL_Z), ob.users_collection[0].name,
                        ob.data.materials[0], segs=192, phase=math.radians(17 * n))
        me = tmp.data
        bpy.data.objects.remove(tmp, do_unlink=True)
        for poly in me.polygons:
            poly.use_smooth = True
        ob.data = me
    print(f"[fil] winding grooves {depth} mm, pitch {pitch} mm")


def filament_look(rough, aniso, coat, smooth_wind):
    """Review r4 (P1-3.2): the windings' sheen.  The tangent runs AROUND the spool axis (look.filament), so the
    anisotropic lobe of the near-overhead Top light stretches into one soft horizontal band ~30 % down the
    visible winding.  A little rougher and less coat than look.py, so the band is broad and soft instead of a
    hard white line that the post shoulder clips.
    smooth_wind: the winding mesh has a 0.42 mm ridge per 1.75 mm strand (ace._wind_profile).  At panel scale
    (~1.15 mm/px) a strand is ~1.5 px, so the ridge highlights alias into irregular vertical dashes -- the
    'cracks' and, where the Key-side highlight is strongest (slot 1), the smeared 'label ghost' of review r4.
    Shade the winding with its smooth cylinder normal instead (geometry unchanged), as a lens would average it."""
    for m in FIL:
        if m is None:
            continue
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Roughness"].default_value = rough
        b.inputs["Anisotropic"].default_value = aniso
        b.inputs["Coat Weight"].default_value = coat
        w = _wind(m) if smooth_wind else None
        if w is None:
            continue
        for n in [n for n in nt.nodes if n.name.startswith("WindN")]:
            nt.nodes.remove(n)
        _, cy, cz, _r = w
        tc = nt.nodes.new("ShaderNodeTexCoord"); tc.name = "WindNTC"
        sx = nt.nodes.new("ShaderNodeSeparateXYZ"); sx.name = "WindNSX"
        dy = nt.nodes.new("ShaderNodeMath"); dy.name = "WindNDY"; dy.operation = "SUBTRACT"
        dz = nt.nodes.new("ShaderNodeMath"); dz.name = "WindNDZ"; dz.operation = "SUBTRACT"
        dy.inputs[1].default_value, dz.inputs[1].default_value = cy, cz
        cb = nt.nodes.new("ShaderNodeCombineXYZ"); cb.name = "WindNCB"
        vt = nt.nodes.new("ShaderNodeVectorTransform"); vt.name = "WindNVT"
        vt.vector_type, vt.convert_from, vt.convert_to = "NORMAL", "OBJECT", "WORLD"
        nm = nt.nodes.new("ShaderNodeVectorMath"); nm.name = "WindNNM"; nm.operation = "NORMALIZE"
        nt.links.new(tc.outputs["Object"], sx.inputs["Vector"])
        nt.links.new(sx.outputs["Y"], dy.inputs[0])
        nt.links.new(sx.outputs["Z"], dz.inputs[0])
        nt.links.new(dy.outputs[0], cb.inputs["Y"])
        nt.links.new(dz.outputs[0], cb.inputs["Z"])
        nt.links.new(cb.outputs[0], vt.inputs[0])
        nt.links.new(vt.outputs[0], nm.inputs[0])
        nt.links.new(nm.outputs["Vector"], b.inputs["Normal"])
        nt.links.new(nm.outputs["Vector"], b.inputs["Coat Normal"])
    print(f"[fil] rough {rough} aniso {aniso} coat {coat} smooth-normal {bool(smooth_wind)}")


def filament_banding(amount, mm):
    """Real windings aren't perfectly regular: layers differ a little in tone and sheen.  Review r4 (P1-3.3):
    the old +-10 % noise ALONG the axis read as vertical cracks, and its roughness swing broke the anisotropic
    highlight on slot 1 (nearest the Key) into a smeared 'label ghost'.  Now a 1-D noise of the arc length
    AROUND the axis (constant across the spool width) -> fine horizontal bands, albedo (1 - amount .. 1), i.e.
    +-amount/2, and a tiny roughness swing.  Both the black base pass and the white mask pass carry it.
    filament_albedo() then drives the "FilAlbedo" RGB node."""
    for m in FIL:
        if m is None:
            continue
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        for n in [n for n in nt.nodes if n.name.startswith("Fil")]:
            nt.nodes.remove(n)
        w = _wind(m)
        if w is None:
            continue
        _, cy, cz, r = w
        tc = nt.nodes.new("ShaderNodeTexCoord"); tc.name = "FilTC"
        sx = nt.nodes.new("ShaderNodeSeparateXYZ"); sx.name = "FilSX"
        dy = nt.nodes.new("ShaderNodeMath"); dy.name = "FilDY"; dy.operation = "SUBTRACT"
        dz = nt.nodes.new("ShaderNodeMath"); dz.name = "FilDZ"; dz.operation = "SUBTRACT"
        dy.inputs[1].default_value, dz.inputs[1].default_value = cy, cz
        at = nt.nodes.new("ShaderNodeMath"); at.name = "FilAT"; at.operation = "ARCTAN2"
        arc = nt.nodes.new("ShaderNodeMath"); arc.name = "FilArc"; arc.operation = "MULTIPLY"
        arc.inputs[1].default_value = r                     # radians -> metres of arc on the winding
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.name = "FilNoise"
        nz.noise_dimensions = "1D"
        nz.inputs["Scale"].default_value = 1000.0 / mm
        nz.inputs["Detail"].default_value = 2.0
        nz.inputs["Roughness"].default_value = 0.5
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.name = "FilMR"
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.35, 0.65
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0 - amount, 1.0
        rgb = nt.nodes.new("ShaderNodeRGB"); rgb.name = "FilAlbedo"
        rgb.outputs[0].default_value = tuple(b.inputs["Base Color"].default_value)
        mul = nt.nodes.new("ShaderNodeMix"); mul.name = "FilMul"
        mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        rr = nt.nodes.new("ShaderNodeMapRange"); rr.name = "FilRough"
        rr.inputs["From Min"].default_value, rr.inputs["From Max"].default_value = 0.35, 0.65
        base_r = b.inputs["Roughness"].default_value
        rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = base_r + 0.02, base_r - 0.02
        nt.links.new(tc.outputs["Object"], sx.inputs["Vector"])
        nt.links.new(sx.outputs["Z"], dz.inputs[0])
        nt.links.new(sx.outputs["Y"], dy.inputs[0])
        nt.links.new(dz.outputs[0], at.inputs[0])
        nt.links.new(dy.outputs[0], at.inputs[1])
        nt.links.new(at.outputs[0], arc.inputs[0])
        nt.links.new(arc.outputs[0], nz.inputs["W"])
        nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(nz.outputs["Fac"], rr.inputs["Value"])
        ca, cb = [i for i in mul.inputs if i.type == "RGBA"][:2]
        co = next(o for o in mul.outputs if o.type == "RGBA")
        nt.links.new(rgb.outputs[0], ca)                   # A: the pass albedo
        nt.links.new(mr.outputs["Result"], cb)             # B: the band factor (scalar -> grey)
        nt.links.new(co, b.inputs["Base Color"])
        nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    print(f"[fil] banding {amount} over {mm} mm (around the axis)")


def spool_flanges(color, rough, bevel_mm):
    """Review r4 (P1-3.1): the official photo has crisp dark flanges between the colour bodies.  The scene's
    Spool_Black (rough 0.35) mirrored the Key/Strip softboxes, so the edge-on flanges read as faint light lines,
    not as dark separators.  Satin near-black rim (a 2-3 px dark band at each spool side at panel scale) plus a
    small rim bevel whose key-side (left, the Key sits front-left) facet catches the Key -> a 1-px edge."""
    m = bpy.data.materials.get("Spool_Flange") or bpy.data.materials.new("Spool_Flange")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*C.srgb(color)[:3], 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = 0.5
    n = 0
    fl = []
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name.startswith("Spool_S") and "_Flange" in ob.name:
            ob.data = ob.data.copy()
            ob.data.materials.clear()
            ob.data.materials.append(m)
            if bevel_mm > 0 and not any(md.type == "BEVEL" for md in ob.modifiers):
                bv = ob.modifiers.new("RimBevel", "BEVEL")
                bv.width = bevel_mm * 0.001
                bv.segments = 2
                bv.limit_method = "ANGLE"
            n += 1
            fl.append(ob)
    if A.flange_key_only:
        only_key(fl)
    print(f"[spool] {n} flanges {color} rough {rough} bevel {bevel_mm} mm, key only {bool(A.flange_key_only)}")


if (A.lid_t, A.lid_haze) != (0.34, 0.06):
    lid_glass(A.lid_t, A.lid_haze)
if not A.still:
    # Optical sizing for the fascia wordmark at panel scale.
    logo = bpy.data.objects["ACE_Logo"]
    logo.location.x -= 0.003
    logo.data.size *= 1.7
    logo.data.offset = 0.00011
    # Keep the badge inside the flat fascia and give the upright, heavier type room vertically.
    badge = bpy.data.objects["ACE_LogoProBox"]
    badge.scale.x *= 1.45
    badge.scale.y *= 1.95
    pro = bpy.data.objects["ACE_LogoPro"]
    pro.scale.x *= 0.93
    pro.data.size *= 2.55
    pro.data.shear = 0.0
    pro.data.offset = 0.00028
    pro.data.materials[0] = C.principled("ACE_BadgeInk", color=C.srgb("#121212"), rough=0.72, spec=0.15)
bpy.context.view_layer.update()


def world_pts(obs):
    pts = []
    for ob in obs:
        if ob.hide_render or ob.type not in ("MESH", "CURVE", "FONT"):
            continue
        pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return pts


P = world_pts(ace_obs)
z_bot = min(p.z for p in P)
z_top = max(p.z for p in P)
floor = bpy.data.objects.get("Floor")
if floor is not None:                   # the ACE stands on its own floor pool, like the printer
    floor.location.z = z_bot
bpy.context.view_layer.update()


def extent(pts):
    lo_x = lo_y = 1e9
    hi_x = hi_y = -1e9
    for p in pts:
        v = world_to_camera_view(sc, cam, p)
        lo_x, hi_x = min(lo_x, v.x), max(hi_x, v.x)
        lo_y, hi_y = min(lo_y, v.y), max(hi_y, v.y)
    return lo_x, hi_x, lo_y, hi_y


def fit():
    zc = (z_bot + z_top) / 2
    rig.setup_camera(elev_deg=A.elev, focal=85, target=(0, 0, zc), dist=3.4)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    lo_x, hi_x, lo_y, hi_y = extent(P)
    aspect = W / H
    floor_fraction = A.floor_px / A.h
    k = min((1 - 2 * A.margin - floor_fraction) / (hi_y - lo_y), (1 - 2 * A.margin) / (hi_x - lo_x))
    cd.lens = 85 * k
    bpy.context.view_layer.update()
    lo_x, hi_x, lo_y, hi_y = extent(P)
    cd.shift_y += lo_y - floor_fraction
    cd.shift_x += ((lo_x + hi_x) / 2 - 0.5) * aspect
    bpy.context.view_layer.update()
    lo_x, hi_x, lo_y, hi_y = extent(P)
    print(f"[ace-fit] lens={cd.lens:.2f} x {lo_x * W:.1f}..{hi_x * W:.1f}  y {(1 - hi_y) * H:.1f}..{(1 - lo_y) * H:.1f}")


fit()

# ------------------------------------------------------------------ helpers
FIL = [bpy.data.materials.get(f"Filament_S{s}") for s in (1, 2, 3, 4)]
if not A.still:
    panel_winding(A.wind_depth, A.wind_pitch)
filament_look(A.fil_rough, A.fil_aniso, A.fil_coat, A.smooth_wind)
if A.fil_band > 0:
    filament_banding(A.fil_band, A.band_mm)
spool_flanges(A.flange, A.flange_rough, A.flange_bevel)
if not A.fil_lead:
    for _s in (1, 2, 3, 4):
        _o = bpy.data.objects.get(f"Filament_S{_s}_Strand")
        if _o is not None:
            _o.hide_render = True


def filament_albedo(per_slot):
    for s, m in enumerate(FIL, start=1):
        if m is None:
            continue
        v = per_slot.get(s, 0.0)
        rgb = m.node_tree.nodes.get("FilAlbedo")
        if rgb is not None:
            rgb.outputs[0].default_value = (v, v, v, 1)
        else:
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = (v, v, v, 1)


def slot_objects(s):
    return [ob for ob in bpy.data.objects
            if ob.name.startswith(f"Spool_S{s}_") or ob.name.startswith(f"Filament_S{s}")]


RUNS = ["1", "2", "3", "4", "12", "23", "34", "123", "234", "1234"]

# per-slot LED: each tick gets its own emissive material (off by default = the scene's subtle blue pipe)
TICKS = {s: bpy.data.objects.get(f"ACE_SlotTick_{s}") for s in (1, 2, 3, 4)}
_tick_orig = {s: (ob.data.materials[0] if ob and ob.data.materials else None) for s, ob in TICKS.items()}


def led(s_on):
    for s, ob in TICKS.items():
        if ob is None:
            continue
        if s == s_on:
            m = bpy.data.materials.get("ACE_TickLit") or C.emission_mat("ACE_TickLit", (1, 1, 1), A.led_w)
            ob.data.materials[0] = m
        else:
            ob.data.materials[0] = _tick_orig[s]


def render(path, samples, adaptive=True, seed=7):
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = adaptive
    sc.cycles.seed = seed
    sc.render.use_border = False
    sc.render.filepath = path
    t = time.time()
    print(f"[ace] rendering {os.path.basename(path)} at {W * SS}x{H * SS}, {samples} samples", flush=True)
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def dilate(a, r=1):
    out = a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out = np.maximum(out, np.roll(np.roll(a, dy, 0), dx, 1))
    return out


def bbox(a, thr, pad):
    ys, xs = np.where(a > thr)
    if len(xs) < 12:
        return None
    return (max(0, int(xs.min()) - pad), min(W, int(xs.max()) + 1 + pad),
            max(0, int(ys.min()) - pad), min(H, int(ys.max()) + 1 + pad))


def save_crop(rel, arr, bb):
    x0, x1, y0, y1 = bb
    post.save_u8(os.path.join(OUT, rel), arr[y0:y1, x0:x1])
    return {"file": rel, "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


def lip_line(s):
    """Review r4 (P1-3.6): the selected bay gets a lit lip -- the tray's top front edge (ACE_TrayBar) glows for
    A.lip_px rows across the bay's width, ends feathered over 3 px, so the selection reads on the object at 1:1
    even with the UI's slot rows covered.  Returns a W x H mask (0..A.lip)."""
    tray = bpy.data.objects.get("ACE_TrayBar")
    spool = [ob for ob in slot_objects(s) if ob.name.startswith(f"Spool_S{s}_")]
    out = np.zeros((H, W), np.float32)
    if tray is None or not spool:
        return out
    tp = [tray.matrix_world @ Vector(c) for c in tray.bound_box]
    y_front, z_top = min(p.y for p in tp), max(p.z for p in tp)
    sp = world_pts(spool)
    x_lo, x_hi = min(p.x for p in sp), max(p.x for p in sp)
    a = world_to_camera_view(sc, cam, Vector((x_lo, y_front, z_top)))
    b = world_to_camera_view(sc, cam, Vector((x_hi, y_front, z_top)))
    x0, x1 = a.x * W, b.x * W
    yc = (1 - (a.y + b.y) / 2) * H                      # the edge's row (pixel centres at i + .5)
    xx = np.arange(W, dtype=np.float32) + 0.5
    fx = np.clip(np.minimum(xx - x0, x1 - xx) / 3.0 + 0.5, 0.0, 1.0)
    for i in range(A.lip_px):
        row = int(math.floor(yc)) + i
        if 0 <= row < H:
            out[row] = A.lip * fx
    return out


def gauss(a, sigma):
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    b = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 1, b)


# ------------------------------------------------------------------ passes
if A.still:
    still = os.path.abspath(A.still)
    os.makedirs(os.path.dirname(still), exist_ok=True)
    print(f"[ace] native {W}x{H} still in {render(still, A.samples):.1f}s: {still}")
    sys.exit(0)

for d in ("spool", "led", "_hi"):
    os.makedirs(os.path.join(OUT, d), exist_ok=True)

only = set(A.only.split(","))
man = {"name": "Anycubic ACE Pro (front, for the Filament screen)", "version": 1, "width": W, "height": H,
       "background": "#000000", "format": "png-master", "slots": [1, 2, 3, 4],
       "camera": {"elevation_deg": A.elev, "yaw_deg": A.yaw, "lens_mm": round(cd.lens, 3)},
       "draw": "base -> empty_patches for the runs of adjacent empty slots (NORMAL) -> spool_masks of the "
               "loaded slots (ADDITIVE, recolour = slot colour) -> led of the highlighted slot (ADDITIVE, "
               "recolour = highlight colour). LVGL 9 maths as in tools/heroimg.py.",
       "spool_masks": {}, "empty_patches": {}, "leds": {}, "bays": {}}
tt = {}
filament_albedo({})
led(None)
pb = os.path.join(HI, "base.png")
if "base" in only:
    tt["base"] = render(pb, A.samples)
    post.save_u8(os.path.join(OUT, "base.png"), post.finish(post.load(pb), W, H, **FIN))
man["base"] = "base.png"

pr = os.path.join(HI, "ref.png")
tt["ref"] = render(pr, A.mask_samples, adaptive=False)
ref_hi = post.load(pr)
ref_q = post.finish(ref_hi, W, H, **FIN)

if "mask" in only:
    for s in (1, 2, 3, 4):
        filament_albedo({s: 1.0})
        ps = os.path.join(HI, f"s{s}.png")
        tt[f"s{s}"] = render(ps, A.mask_samples, adaptive=False)
        m = post.mask_from(ref_hi, post.load(ps), W, H, sharpen=A.sharpen, fade_px=A.fade_px, side_px=A.side_px,
                           peak=A.peak / 255.0)
        bb = bbox(m, 12 / 255, 4)
        if bb:
            man["spool_masks"][str(s)] = save_crop(f"spool/s{s}.png",
                                                   np.clip(np.floor(m * 255 + 0.5), 0, 255).astype(np.uint8), bb)
    filament_albedo({})

if "empty" in only:
    for r in RUNS:
        obs = [ob for k in r for ob in slot_objects(int(k))]
        for ob in obs:
            ob.hide_render = True
        pe = os.path.join(HI, f"e{r}.png")
        tt[f"e{r}"] = render(pe, A.mask_samples, adaptive=False)
        for ob in obs:
            ob.hide_render = False
        e_q = post.finish(post.load(pe), W, H, **FIN)
        d = np.abs(e_q.astype(np.int32) - ref_q.astype(np.int32)).max(axis=2).astype(np.float32)
        t = np.clip((d - 2.0) / 6.0, 0.0, 1.0)
        a = dilate(t * t * (3 - 2 * t), 1)
        bb = bbox(a, 0.02, 2)
        if bb:
            rgba = np.concatenate([e_q, np.clip(np.floor(a[..., None] * 255 + 0.5), 0, 255).astype(np.uint8)], 2)
            man["empty_patches"][r] = save_crop(f"spool/e{r}.png", rgba, bb)

if "led" in only:
    for s in (1, 2, 3, 4):
        led(s)
        pl = os.path.join(HI, f"l{s}.png")
        tt[f"l{s}"] = render(pl, A.mask_samples, adaptive=False)
        led(None)
        m = post.mask_from(ref_hi, post.load(pl), W, H, sharpen=A.sharpen, fade_px=A.fade_px, side_px=A.side_px,
                           peak=A.peak / 255.0)
        # keep the LED's own light: a soft window around its tick (drops faint spill on the far bays)
        lo_x, hi_x, lo_y, hi_y = extent(world_pts([TICKS[s]]))
        cx, cy = (lo_x + hi_x) / 2 * W, (1 - (lo_y + hi_y) / 2) * H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        win = np.clip(1.0 - (np.maximum(np.abs(xx - cx) - 22, 0) / 8), 0, 1) *             np.clip(1.0 - (np.maximum(np.abs(yy - cy) - 12, 0) / 6), 0, 1)
        m = m * win
        # photographic bloom around the lit pipe, then a wide soft halo on the lip so the selected bay
        # reads at panel scale (normalised: peak = A.halo of the highlight colour, never above the core)
        m = np.clip(m + A.bloom * gauss(m, 2.0) + 0.6 * A.bloom * gauss(m, 6.0), 0.0, 1.0)
        h = gauss(m, A.halo_sigma)
        m = np.maximum(m, A.halo * h / max(float(h.max()), 1e-6))
        if A.lip > 0:
            m = np.maximum(m, lip_line(s))
        bb = bbox(m, 3 / 255, 2)
        if bb:
            man["leds"][str(s)] = save_crop(f"led/l{s}.png",
                                            np.clip(np.floor(m * 255 + 0.5), 0, 255).astype(np.uint8), bb)

# bays: x range of each slot's spool on screen (tap targets, label alignment), y range of the bay window
for s in (1, 2, 3, 4):
    pts = world_pts([ob for ob in slot_objects(s) if ob.name.startswith(f"Spool_S{s}_")])
    if pts:
        lo_x, hi_x, lo_y, hi_y = extent(pts)
        man["bays"][str(s)] = {"x0": round(lo_x * W), "x1": round(hi_x * W),
                               "y0": round((1 - hi_y) * H), "y1": round((1 - lo_y) * H)}
man["render"] = {"supersampling": SS, "samples": A.samples, "mask_samples": A.mask_samples,
                 "highlight_peak": A.peak, "led_strength": A.led_w, "bloom": A.bloom, "halo": A.halo,
                 "halo_sigma": A.halo_sigma, "world_rot": A.world_rot, "lid_kick": A.lid_kick, "lid_t": A.lid_t, "lid_haze": A.lid_haze, "side_px": A.side_px,
                 "lip": A.lip, "lip_px": A.lip_px, "fil_band": A.fil_band, "band_mm": A.band_mm,
                 "fil_rough": A.fil_rough, "fil_aniso": A.fil_aniso, "fil_coat": A.fil_coat,
                 "flange": A.flange, "flange_rough": A.flange_rough, "flange_bevel_mm": A.flange_bevel,
                 "fil_lead": A.fil_lead, "smooth_wind": A.smooth_wind, "wind_depth_mm": A.wind_depth,
                 "wind_pitch_mm": A.wind_pitch, "sharpen": A.sharpen, "filter": "lanczos3",
                 "flange_key_only": A.flange_key_only,
                 "studio": ({k: (list(v) if isinstance(v, tuple) else v) for k, v in STUDIO.items()
                             if not isinstance(v, dict)} | {k: dict(v) for k, v in STUDIO.items() if isinstance(v, dict)})
                           if STUDIO is not None else "v2 (as saved)",
                 "times_s": {k: round(v, 1) for k, v in tt.items()}}
json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
if not A.keep_hi:
    for f in os.listdir(HI):
        os.remove(os.path.join(HI, f))
print("[ace] done", {k: round(v, 1) for k, v in tt.items()})
