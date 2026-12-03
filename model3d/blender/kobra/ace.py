"""ACE Pro multi-filament box (sits on the S1 roof), its 4 spools, and the PTFE/cable run.

Collections: ACE_PRO (shell, lid, tray bar, latch, logo, rear hardware, internals),
             SPOOLS (flanges, barrels, wound filament + feed strands), PTFE (tubes, cables).

Filament objects: one wound object + one feed strand per slot, custom prop "slot" = 1..4,
material "Filament_S<n>" (re-tinted at runtime by the device renderer).
Slot 1 = leftmost seen from the front (-X).

All numbers below are millimetres in scene axes (see common.py): -Y = front, +X = right, +Z up.
Module-local materials (prefixed ACE_): ACE_Interior, ACE_GuideClear, ACE_LatchGroove, ACE_Label.

References matched: refs/official/acepro_front_loaded (front proportions), acepro_front_right_closed
(lid/side), acepro_manual_open_and_rear (rear layout), acepro_rear_* (ports), acepro_lid_open_*
(spools, tray markers), acepro_underside_feet (pill feet), s1combo_manual_rear_ptfe_routing and
refs/community/s1combo_rear_straight_3dwithus (PTFE loop), refs/specs/cad stock lid insert (fins).
"""
import math
import os
import re
import zipfile

import bpy
import bmesh
from mathutils import Vector

from . import common as C
from . import materials as M

MM = C.MM
HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.normpath(os.path.join(HERE, "..", "..", "refs"))
INSERT_3MF = os.path.join(REFS, "specs", "cad", "printables-ace-pro-stock-lid-insert",
                          "aceprolid_original.3mf")

COL_ACE, COL_SPOOLS, COL_PTFE = "ACE_PRO", "SPOOLS", "PTFE"

# ----------------------------------------------------------------------------- key dimensions
XH = 183.0            # half width of the shell
Y_BODY = -82.0        # base body front face (lower recessed band)
Y_FASCIA = -88.0      # raised front panel face
Y_LID = -86.0         # lid front face / tray bar front face
Y_BACK = 195.0        # rear face
Z_FOOT = 463.0        # bottom of the feet = S1 roof
Z_BOT = 468.0         # underside of the shell
Z_BASE = 560.0        # top of the base body (lid sits on it)
Z_TRAY = 579.0        # top of the silver tray bar (lid front edge rests on it)
Z_HINGE = 640.0       # rear: lid stops here, the base back wall rises to it
Z_TOP = 697.5         # top of the lid
R_FRONT, R_BACK = 30.0, 18.0     # plan corner radii

SPOOL_X = (-118.0, -39.0, 39.0, 118.0)
SPOOL_Y, SPOOL_Z = 60.0, 575.0   # spool axis (along X). SPEC says y~50/z~558; see ace_notes.md
SPOOL_W, FLANGE_R, FLANGE_T = 67.0, 100.0, 3.5
BORE_R, BARREL_R, WIND_R = 27.5, 52.0, 90.0
FIL_PITCH = 1.75
TICK_X = (-116.0, -53.0, 53.0, 116.0)     # slot ticks / orange feed markers on the tray bar
PTFE_X = tuple(-25.5 + 17.0 * i for i in range(4))   # rear sockets, slot 1..4 (slot 1 at -X)
Z_PTFE = 473.5

# Fallbacks for the printer-side ends (body.py may publish empties with these names)
HUB_INLET_DEFAULT = (126.0, 229.0, 250.0)
SIGNAL_PORT_DEFAULT = (139.0, 206.5, 256.0)


# ============================================================================= helpers
def v3(p):
    return Vector((p[0] * MM, p[1] * MM, p[2] * MM))


def _link_new(name, me, col, mat=None):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.clear()
        me.materials.append(mat)
    C.link(ob, col)
    return ob


def _mesh(name, verts_mm, faces, col, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(c * MM for c in v) for v in verts_mm], [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return _link_new(name, me, col, mat)


def fillet(pts, r, segs=8):
    """Round the corners of a closed 2D polygon. r = scalar or per-corner list (0 = sharp)."""
    n = len(pts)
    rs = list(r) if isinstance(r, (list, tuple)) else [r] * n
    out = []
    for i in range(n):
        P = Vector(pts[i])
        A = Vector(pts[i - 1])
        B = Vector(pts[(i + 1) % n])
        ri = rs[i]
        if ri <= 0:
            out.append((P.x, P.y))
            continue
        u = (A - P).normalized()
        w = (B - P).normalized()
        ang = u.angle(w)
        t = ri / math.tan(ang / 2)
        t = min(t, (A - P).length * 0.5, (B - P).length * 0.5)
        ri = t * math.tan(ang / 2)
        c = P + (u + w).normalized() * (ri / math.sin(ang / 2))
        p1 = P + u * t
        p2 = P + w * t
        a1 = math.atan2(p1.y - c.y, p1.x - c.x)
        a2 = math.atan2(p2.y - c.y, p2.x - c.x)
        da = a2 - a1
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi
        for k in range(segs + 1):
            a = a1 + da * k / segs
            out.append((c.x + ri * math.cos(a), c.y + ri * math.sin(a)))
    return out


def rrect(x0, y0, x1, y1, r, segs=8):
    return fillet([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], r, segs)


def prism(name, pts, axis, a0, a1, col, mat=None):
    """Extrude a closed 2D polygon (mm). axis X: pts=(y,z); Y: pts=(x,z); Z: pts=(x,y)."""
    def P(u, v, a):
        return (a, u, v) if axis == "X" else (u, a, v) if axis == "Y" else (u, v, a)
    n = len(pts)
    verts = [P(u, v, a0) for u, v in pts] + [P(u, v, a1) for u, v in pts]
    faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return _mesh(name, verts, faces, col, mat)


def cube(name, x0, x1, y0, y1, z0, z1, col=COL_ACE, mat=None):
    return prism(name, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "Z", z0, z1, col, mat)


def revolve(name, prof, center, col, mat=None, segs=96, phase=0.0):
    """Revolve a closed (axial, radius) profile (mm) about the X axis through center (mm)."""
    cx, cy, cz = center
    n = len(prof)
    verts = []
    for k in range(segs):
        th = phase + 2 * math.pi * k / segs
        c, s = math.cos(th), math.sin(th)
        verts += [(cx + a, cy + r * c, cz + r * s) for a, r in prof]
    faces = []
    for k in range(segs):
        k2 = (k + 1) % segs
        for i in range(n):
            i2 = (i + 1) % n
            faces.append((k * n + i, k * n + i2, k2 * n + i2, k2 * n + i))
    return _mesh(name, verts, faces, col, mat)


def bevel(ob, w, segs=3, angle=40):
    b = ob.modifiers.new("Bevel", "BEVEL")
    b.width = w * MM
    b.segments = segs
    b.limit_method = "ANGLE"
    b.angle_limit = math.radians(angle)
    b.use_clamp_overlap = True
    return b


def boolean(target, cutter, op="DIFFERENCE", transfer=False):
    md = target.modifiers.new(f"B_{cutter.name}", "BOOLEAN")
    md.operation = op
    md.object = cutter
    md.solver = "EXACT"
    if transfer:
        md.material_mode = "TRANSFER"
    return md


def bake(ob, cutters=()):
    """Apply the modifier stack (evaluated mesh) and delete the cutter objects."""
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = ob.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    return ob


def one_material(ob, m):
    """Collapse all material slots to one (boolean cut faces otherwise get an empty slot)."""
    ob.data.materials.clear()
    ob.data.materials.append(m)
    for p in ob.data.polygons:
        p.material_index = 0
    return ob


def smooth(ob, auto=True):
    if ob.type != "MESH":
        return ob
    if auto:
        C.shade_smooth(ob)
    else:
        for p in ob.data.polygons:
            p.use_smooth = True
    return ob


def finish(ob, bevel_w=0.0, segs=3, angle=40, auto=True):
    if bevel_w:
        bevel(ob, bevel_w, segs, angle)
    return smooth(ob, auto)


def tube_path(name, pts_mm, radius_mm, mat, col=COL_PTFE, res=12):
    return C.curve_tube(name, [tuple(c * MM for c in p) for p in pts_mm], radius_mm * MM, mat=mat,
                        col=col, resolution=res, bevel_res=4)


def _obj_center(name):
    """World bbox centre (mm) of a named object, or None."""
    ob = bpy.data.objects.get(name)
    if ob is None:
        return None
    bpy.context.view_layer.update()
    cs = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return tuple(sum(c[i] for c in cs) / 8 / MM for i in range(3))


def _empty_loc(name, default):
    ob = bpy.data.objects.get(name)
    if ob is None:
        return default
    bpy.context.view_layer.update()
    p = ob.matrix_world.translation
    return (p.x / MM, p.y / MM, p.z / MM)


# ============================================================================= materials
def _materials():
    h = C.srgb
    C.principled("ACE_Interior", color=h("#18191B"), rough=0.6, spec=0.4, bump="fine_texture")
    # clear PC insert: kept faint (low-IOR Fresnel, soft gloss) so it doesn't veil the spools
    fix_thin_glass_tir(C.glass("ACE_GuideClear", tint=h("#DADDE0"), rough=0.22, ior=1.25,
                               total_T=0.88))
    C.principled("ACE_LabelYellow", color=h("#E3BC1C"), rough=0.5)
    C.principled("ACE_LabelBlack", color=h("#151516"), rough=0.45)
    C.principled("ACE_LabelWhite", color=h("#E4E4E0"), rough=0.5)
    C.principled("ACE_LabelGreen", color=h("#1FA84A"), rough=0.4)
    fix_thin_glass_tir(M.get("ACE_LidSmoke"))
    C.principled("ACE_LatchGroove", color=h("#3E4146"), rough=0.4, metal=1.0)
    C.principled("ACE_Label", color=h("#BDBDB8"), rough=0.6)


def fix_thin_glass_tir(m):
    """common.glass() feeds a Fresnel node with the raw IOR. On the INNER face of a closed panel the
    ray exits the solid, so Cycles inverts eta and the Fresnel goes to 1 (total internal
    reflection) beyond ~39 deg -> the hood turns into a black mirror from the top/side views.
    Thin glass never refracts, so use 1/ior on back faces (=> symmetric reflectance, no TIR).
    Idempotent; candidate to move into common.glass() (S1_SmokedPC / S1_TopPC have the same issue)."""
    nt = m.node_tree
    fr = next((n for n in nt.nodes if n.type == "FRESNEL"), None)
    if fr is None or fr.inputs["IOR"].is_linked:
        return m
    ior = fr.inputs["IOR"].default_value
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    ma = nt.nodes.new("ShaderNodeMath")
    ma.operation = "MULTIPLY_ADD"
    ma.inputs[1].default_value = 1.0 / ior - ior
    ma.inputs[2].default_value = ior
    nt.links.new(geo.outputs["Backfacing"], ma.inputs[0])
    nt.links.new(ma.outputs["Value"], fr.inputs["IOR"])
    return m


def mat(name):
    return M.get(name)


# ============================================================================= ACE shell
def _plan(inset=0.0, rf=R_FRONT, rb=R_BACK, yf=Y_BODY, yb=Y_BACK):
    return fillet([(-XH + inset, yf + inset), (XH - inset, yf + inset), (XH - inset, yb - inset),
                   (-XH + inset, yb - inset)], [rf - inset, rf - inset, rb - inset, rb - inset], 10)


def build_base():
    # one solid: base up to Z_BASE, rear wall rising to the hinge line (no seam at the back)
    body = prism("ACE_Base", _plan(), "Z", Z_BOT, Z_HINGE, COL_ACE, mat("ACE_Body"))
    step = cube("ACE_cut_step", -300, 300, -300, 170, Z_BASE, 800)
    boolean(body, step)
    bake(body, [step])
    bevel(body, 7, 4, 40)
    bake(body)
    # spool well (spools sink into the base); cut faces get the dark interior material
    well = prism("ACE_cut_well", rrect(-166, SPOOL_Y - 112, 166, SPOOL_Y + 106, 6), "Z",
                 Z_BOT + 5, Z_BASE + 40, COL_ACE, mat("ACE_Interior"))
    boolean(body, well, transfer=True)
    bake(body, [well])
    smooth(body)

    # raised front panel (fascia) with rounded bottom corners; the recessed band shows below it
    fas = prism("ACE_Fascia", fillet([(-166, 494), (166, 494), (166, Z_BASE), (-166, Z_BASE)],
                                     [11, 11, 0, 0], 8), "Y", Y_FASCIA, Y_BODY + 12, COL_ACE,
                mat("ACE_Body"))
    finish(fas, 1.4, 3)

    # inner side cheeks: dark walls inside the lid, sloping up towards the back
    prof = fillet([(-56, 560), (-56, 588), (150, 676), (170, 676), (170, 560)], [0, 8, 24, 0, 0], 8)
    for s in (-1, 1):
        ch = prism(f"ACE_Cheek_{'L' if s < 0 else 'R'}", prof, "X",
                   s * 165.5 if s > 0 else -179.5, 179.5 if s > 0 else -165.5, COL_ACE,
                   mat("ACE_Interior"))
        finish(ch, 1.5, 2)

    # bay dividers (dark fins between the spools) and the support rollers
    for i, xd in enumerate((-78.5, 0.0, 78.5)):
        d = prism(f"ACE_Divider_{i + 1}", fillet([(-38, Z_BOT + 4), (-38, 636), (158, 636),
                                                   (158, Z_BOT + 4)], [0, 22, 30, 0], 8),
                  "X", xd - 1.75, xd + 1.75, COL_ACE, mat("ACE_Interior"))
        finish(d, 0.8, 2)
    rz = SPOOL_Z - math.sqrt(106.0 ** 2 - 62.0 ** 2)
    for j, ry in enumerate((SPOOL_Y - 62, SPOOL_Y + 62)):
        C.cylinder(f"ACE_Roller_{j + 1}", 6 * MM, 330 * MM, v3((0, ry, rz)), mat("Metal_Dark"),
                   COL_ACE, verts=32, rot=(0, math.radians(90), 0))

    # rear hinge: long black bar across the top of the rear panel, proud of it, with grey end
    # knuckles (s1combo_rear_straight_3dwithus: bar z ~622-639 over ~300 mm)
    hb = prism("ACE_Hinge", fillet([(Y_BACK - 5, Z_HINGE - 17), (Y_BACK + 4.5, Z_HINGE - 17),
                                    (Y_BACK + 4.5, Z_HINGE + 1), (Y_BACK - 5, Z_HINGE + 1)],
                                   [0, 5, 5, 0], 6), "X", -150, 150, COL_ACE, mat("Plastic_Black"))
    finish(hb, 0.8, 2)
    for sx in (-1, 1):
        kn = prism(f"ACE_HingeKnuckle_{'L' if sx < 0 else 'R'}",
                   fillet([(Y_BACK - 6, Z_HINGE - 16), (Y_BACK + 3.5, Z_HINGE - 16),
                           (Y_BACK + 3.5, Z_HINGE), (Y_BACK - 6, Z_HINGE)], [0, 4, 4, 0], 5),
                   "X", sx * 150.5 if sx > 0 else -167, 167 if sx > 0 else -150.5, COL_ACE,
                   mat("Metal_Dark"))
        finish(kn, 0.8, 2)
        C.cylinder("ACE_HingeScrew", 2.2 * MM, 0.8 * MM, v3((sx * 160, Y_BACK + 3.8, Z_HINGE - 8)),
                   mat("Plastic_Black"), COL_ACE, verts=16, rot=(math.radians(90), 0, 0))

    # feet: elongated black pads near the corners (acepro_underside_feet)
    for x in (-158, 158):
        for yc in (-50, 160):
            f = prism("ACE_Foot", rrect(x - 7, yc - 24, x + 7, yc + 24, 7, 6), "Z", Z_FOOT,
                      Z_BOT + 1, COL_ACE, mat("Rubber"))
            finish(f, 1.2, 2)


def build_lid():
    """Smoked hood: closed solid shell, 3 mm walls, front-top R38, side/top edges softened."""
    T = 3.0

    def shell(off, name, zlow):
        prof = fillet([(Y_LID + off, zlow), (Y_LID + off, Z_TOP - off), (Y_BACK - off, Z_TOP - off),
                       (Y_BACK - off, zlow)], [0, 38 - off, 16 - off, 0], 14)
        a = prism(name, prof, "X", -XH + off, XH - off, COL_ACE, mat("ACE_LidSmoke"))
        plan = prism(name + "_plan", fillet(
            [(-XH + off, Y_LID + off), (XH - off, Y_LID + off), (XH - off, Y_BACK - off),
             (-XH + off, Y_BACK - off)], [26 - off, 26 - off, R_BACK - off, R_BACK - off], 10),
            "Z", zlow - 5, Z_TOP + 20, COL_ACE)
        boolean(a, plan, "INTERSECT")
        bake(a, [plan])
        bevel(a, 12 - off, 6, 50)
        bake(a)
        return a

    lid = shell(0.0, "ACE_Lid", 530.0)
    inner = shell(T, "ACE_cut_lidin", 480.0)
    cuts = [inner,
            cube("ACE_cut_lid1", -300, 300, -300, 400, 400, Z_BASE + 0.6),
            cube("ACE_cut_lid2", -170.6, 170.6, -140, -57.5, 400, Z_TRAY + 0.4),
            cube("ACE_cut_lid3", -300, 300, 170, 400, 400, Z_HINGE + 0.5)]
    for c in cuts:
        boolean(lid, c)
    bake(lid, cuts)
    one_material(lid, mat("ACE_LidSmoke"))
    smooth(lid)
    # product-shot trick: the hood does not shadow the bay, so the spools read through the smoke
    # at the hood's own transmission (instead of transmission squared)
    lid.visible_shadow = False
    return lid


def build_insert():
    """Stock clear spool-guide insert hanging inside the lid front (community CAD reconstruction,
    refs/specs/cad/printables-ace-pro-stock-lid-insert, CC BY 4.0, FlueRian)."""
    if not os.path.exists(INSERT_3MF):
        return None
    with zipfile.ZipFile(INSERT_3MF) as z:
        s = z.read("3D/3dmodel.model").decode("utf-8")
    vs = [tuple(map(float, v)) for v in
          re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"', s)]
    tris = [tuple(map(int, t)) for t in
            re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', s)]
    xs = [v[0] for v in vs]
    xc = (min(xs) + max(xs)) / 2
    # file axes: x across the bays, -y towards the front, z up (top at -7.5)
    dy, dz = Y_LID + 3.5 + 46.6, Z_TOP - 3.0 - 1.5 + 7.5
    verts = [(x - xc, y + dy, z + dz) for x, y, z in vs]
    ob = _mesh("ACE_LidInsert", verts, tris, COL_ACE, mat("ACE_GuideClear"))
    smooth(ob)
    ob.visible_shadow = False
    return ob


def build_tray():
    tray = prism("ACE_TrayBar", fillet([(Y_LID, Z_BASE), (Y_LID, Z_TRAY), (-58, Z_TRAY - 2),
                                         (-58, Z_BASE)], [0, 2.5, 1.5, 0], 4),
                 "X", -164.0, 164.0, COL_ACE, mat("ACE_TraySilver"))
    finish(tray, 1.0, 2)
    # shaped end caps: slightly proud, rounded nose (acepro_front_right_closed / lid_open_spools)
    cap = fillet([(Y_LID - 0.6, Z_BASE), (Y_LID - 0.6, Z_TRAY + 0.6), (-56.5, Z_TRAY - 1.2),
                  (-56.5, Z_BASE)], [0, 4, 2.5, 0], 5)
    for sx in (-1, 1):
        c = prism(f"ACE_TrayCap_{'L' if sx < 0 else 'R'}", cap, "X",
                  164.0 if sx > 0 else -170.3, 170.3 if sx > 0 else -164.0, COL_ACE,
                  mat("ACE_TraySilver"))
        finish(c, 1.6, 3, 30)
    tilt = -math.atan2(2.0, 28.0)
    for i, x in enumerate(TICK_X):
        # slot tick = small light pipe (blue status LED, subtle)
        t = prism(f"ACE_SlotTick_{i + 1}", rrect(x - 0.8, Z_BASE + 6.0, x + 0.8, Z_BASE + 13.0, 0.8, 4), "Y",
                  Y_LID - 0.35, Y_LID + 1.0, COL_ACE, mat("StatusLED_Blue"))
        smooth(t, auto=False)
        # orange feed marker on the tray top (filament inlet)
        C.box(f"ACE_FeedMarker_{i + 1}", (8.5 * MM, 6 * MM, 0.8 * MM), v3((x, -72, Z_TRAY - 1.0)),
              mat("Accent_Orange"), COL_ACE, bevel=0.6 * MM, segs=2, rot=(tilt, 0, 0))
        C.cylinder(f"ACE_FeedInlet_{i + 1}", 1.6 * MM, 1.2 * MM, v3((x, -64.5, Z_TRAY - 1.6)),
                   mat("Plastic_Black"), COL_ACE, verts=16, rot=(tilt, 0, 0))

    # slide latch: silver pill with a darker groove and inner pill
    latch = C.rounded_rect_prism("ACE_Latch", 58 * MM, 18 * MM, 7 * MM, 9 * MM,
                                 v3((0, Y_LID - 3.6, Z_BASE - 3.5)), mat("ACE_TraySilver"), COL_ACE,
                                 segs=10, bevel=1.6 * MM, axis="Y")
    C.rounded_rect_prism("ACE_LatchGroove", 35 * MM, 10.5 * MM, 0.6 * MM, 5.25 * MM,
                         v3((0, Y_LID - 7.15, Z_BASE - 3.5)), mat("ACE_LatchGroove"), COL_ACE,
                         segs=8, axis="Y")
    C.rounded_rect_prism("ACE_LatchKnob", 31 * MM, 7.5 * MM, 1.4 * MM, 3.75 * MM,
                         v3((0, Y_LID - 7.6, Z_BASE - 3.5)), mat("ACE_TraySilver"), COL_ACE,
                         segs=8, bevel=0.5 * MM, axis="Y")
    # lock / unlock glyphs under the latch
    for x in (-16, 16):
        C.box("ACE_LockGlyph", (2.4 * MM, 0.3 * MM, 2.6 * MM), v3((x, Y_FASCIA - 0.1, 537)),
              mat("ACE_LatchGroove"), COL_ACE)
    return latch


def build_logo():
    font = "/System/Library/Fonts/Supplemental/Futura.ttc"
    if not os.path.exists(font):          # Windows: Century Gothic (Futura-like)
        font = "C:/Windows/Fonts/GOTHIC.TTF"
    font = font if os.path.exists(font) else None
    y = Y_FASCIA - 0.12
    t = C.text_obj("ACE_Logo", "ANYCUBIC ACE", 5.6 * MM, v3((148.5, y, 543)),
                   mat=mat("PrintWhite"), col=COL_ACE, extrude=0.05 * MM, font_path=font,
                   align="RIGHT")
    t.data.space_character = 1.12
    C.rounded_rect_prism("ACE_LogoProBox", 12.5 * MM, 5.6 * MM, 0.3 * MM, 0.9 * MM,
                         v3((156.6, Y_FASCIA - 0.05, 543)), mat("Accent_Orange"), COL_ACE,
                         segs=4, axis="Y")
    p = C.text_obj("ACE_LogoPro", "PRO", 4.4 * MM, v3((156.6, Y_FASCIA - 0.3, 543)),
                   mat=mat("ACE_Body"), col=COL_ACE, extrude=0.03 * MM, font_path=font)
    p.data.shear = 0.18


def _sheet(name, rects, y, mat_, col=COL_ACE):
    """Flat print on the rear face: list of (x0, z0, x1, z1) mm rectangles at depth y, facing +Y."""
    verts, faces = [], []
    for x0, z0, x1, z1 in rects:
        b = len(verts)
        verts += [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]
        faces.append((b, b + 1, b + 2, b + 3))
    ob = _mesh(name, verts, faces, col, mat_)
    smooth(ob, auto=False)
    return ob


def build_rear_labels(yb):
    """Factory label (black, yellow warning band, barcode), QR sticker and the two status dots,
    measured on refs/community/s1combo_rear_straight_3dwithus.jpg (2.82 px/mm at 3x crop)."""
    import random
    rnd = random.Random(7)
    lx0, lx1, lz0, lz1 = -111.0, -37.0, 521.0, 592.0
    C.box("ACE_RearLabel", ((lx1 - lx0) * MM, 0.3 * MM, (lz1 - lz0) * MM),
          v3(((lx0 + lx1) / 2, yb + 0.15, (lz0 + lz1) / 2)), mat("ACE_LabelBlack"), COL_ACE)
    y = yb + 0.32
    _sheet("ACE_RearLabelBand", [(lx0 + 2.5, 548, lx1 - 2.5, 558)], y, mat("ACE_LabelYellow"))
    lines = []
    for r in range(6):
        z = 584.5 - r * 4.2
        x = lx1 - 3
        while x > lx0 + 5:
            w = rnd.uniform(4, 16)
            lines.append((max(x - w, lx0 + 3), z, x, z + 1.2))
            x -= w + rnd.uniform(1.5, 4)
    _sheet("ACE_RearLabelText", lines, y, mat("ACE_Label"))
    _sheet("ACE_RearLabelIcons", [(lx1 - 6 - i * 8.6, 541, lx1 - 1.5 - i * 8.6, 545.5)
                                  for i in range(8)], y, mat("ACE_Label"))
    _sheet("ACE_RearBarcodeBg", [(-88.5, 524, -40, 539.5)], y, mat("ACE_LabelWhite"))
    bars, x = [], -86.5
    while x < -42.5:
        w = rnd.choice((0.35, 0.35, 0.7, 1.05))
        bars.append((x, 527.5, x + w, 538.5))
        x += w + rnd.choice((0.35, 0.7, 0.7, 1.05))
    _sheet("ACE_RearBarcode", bars, y + 0.02, mat("ACE_LabelBlack"))
    # QR sticker: white card + 21x21 module code with the 3 finder squares
    qx, qz, n, m = -145.0, 578.0, 21, 1.25
    C.box("ACE_RearQRCard", (39 * MM, 0.3 * MM, 41 * MM), v3((qx, yb + 0.15, 572.5)),
          mat("ACE_LabelWhite"), COL_ACE)

    def finder(i, j):
        for fi, fj in ((0, 0), (0, n - 7), (n - 7, 0)):
            a, b = i - fi, j - fj
            if 0 <= a < 7 and 0 <= b < 7:
                return a in (0, 6) or b in (0, 6) or (2 <= a <= 4 and 2 <= b <= 4)
            if -1 <= a <= 7 and -1 <= b <= 7:
                return False
        return None
    mods = []
    for i in range(n):
        for j in range(n):
            f = finder(i, j)
            if f or (f is None and rnd.random() < 0.48):
                x0 = qx + (j - n / 2) * m
                z0 = qz + (n / 2 - i - 1) * m
                mods.append((x0, z0, x0 + m, z0 + m))
    _sheet("ACE_RearQR", mods, yb + 0.32, mat("ACE_LabelBlack"))
    _sheet("ACE_RearQRText", [(qx - 13, 556.5, qx + 13, 557.6), (qx - 10, 553.5, qx + 10, 554.6)],
           yb + 0.32, mat("ACE_Label"))
    # round status stickers / indicators right of the vent
    for name, x, mt in (("White", -87.0, "ACE_LabelWhite"), ("Green", -102.0, "ACE_LabelGreen")):
        C.cylinder(f"ACE_RearDot{name}", 5.3 * MM, 0.5 * MM, v3((x, yb + 0.25, 504)), mat(mt),
                   COL_ACE, verts=32, rot=(math.radians(90), 0, 0))


def build_rear():
    yb = Y_BACK
    blk = mat("Plastic_Black")
    # signal panel (rear-left seen from behind = +X)
    sp = prism("ACE_SignalPanel", rrect(132.5, 470, 169.5, 529, 4, 4), "Y", yb - 1, yb + 1.2,
               COL_ACE, blk)
    finish(sp, 0.5, 2)
    for z in (488, 511):
        C.box("ACE_SignalSocket", (9 * MM, 4 * MM, 8 * MM), v3((147, yb + 2.5, z)), blk, COL_ACE,
              bevel=0.6 * MM, segs=2)
        C.box("ACE_SignalSocketHole", (6.5 * MM, 0.6 * MM, 5 * MM), v3((147, yb + 4.4, z)),
              mat("ACE_Interior"), COL_ACE)
    for z in (477, 522):
        C.cylinder("ACE_Screw", 2.4 * MM, 1.2 * MM, v3((161, yb + 1.6, z)), mat("Metal_Dark"),
                   COL_ACE, verts=16, rot=(math.radians(90), 0, 0))
    # power panel (rear-right seen from behind = -X): IEC inlet + rocker
    pp = prism("ACE_PowerPanel", rrect(-169.5, 470, -122.5, 529, 4, 4), "Y", yb - 1, yb + 1.2,
               COL_ACE, blk)
    finish(pp, 0.5, 2)
    iec = prism("ACE_IEC", fillet([(-152, 489), (-130, 489), (-130, 505), (-135, 511), (-147, 511),
                                   (-152, 505)], 1.2, 3), "Y", yb + 1, yb + 4.5, COL_ACE, blk)
    finish(iec, 0.4, 2)
    prism("ACE_IECRecess", fillet([(-149, 492), (-133, 492), (-133, 503.5), (-136.5, 507.5),
                                   (-145.5, 507.5), (-149, 503.5)], 0.8, 2), "Y", yb + 4.5,
          yb + 4.7, COL_ACE, mat("ACE_Interior"))
    for x, z in ((-145, 500), (-137, 500), (-141, 496)):
        C.box("ACE_IECPin", (1.2 * MM, 3 * MM, 3.5 * MM), v3((x, yb + 4.2, z)), mat("Metal_Rod"),
              COL_ACE)
    C.box("ACE_Rocker", (8 * MM, 4 * MM, 15 * MM), v3((-160.5, yb + 2.6, 500)), blk, COL_ACE,
          bevel=1.0 * MM, segs=2, rot=(math.radians(6), 0, 0))
    # diagonal-slot vent patch (square field, slots at 45 deg)
    cx, cz, A = 56.0, 499.0, 13.0
    for k in range(-4, 5):
        d = k * 4.3
        L = A * math.sqrt(2) - abs(d) - 1.6
        if L < 3:
            continue
        nx, nz = -math.sqrt(0.5), math.sqrt(0.5)
        C.box("ACE_VentSlot", (2 * L * MM, 0.8 * MM, 2.2 * MM),
              v3((cx + d * nx, yb + 0.1, cz + d * nz)), mat("ACE_Interior"), COL_ACE,
              bevel=0.9 * MM, segs=2, rot=(0, math.radians(-45), 0), smooth=False)
    build_rear_labels(yb)
    # PTFE port bar with 4 push-fit sockets and blue clips (numbered 4-3-2-1 seen from behind)
    bar = prism("ACE_PortBar", fillet([(-47, Z_FOOT + 1), (47, Z_FOOT + 1), (47, 484), (-47, 484)],
                                      4, 4), "Y", yb - 1, yb + 7, COL_ACE, blk)
    finish(bar, 0.8, 2)
    for x in (-42, 42):
        C.cylinder("ACE_PortScrew", 2.2 * MM, 1.0 * MM, v3((x, yb + 7.4, Z_PTFE)),
                   mat("Metal_Dark"), COL_ACE, verts=16, rot=(math.radians(90), 0, 0))
    for i, x in enumerate(PTFE_X):
        C.box(f"ACE_PortSocket_{i + 1}", (13 * MM, 2.5 * MM, 13 * MM), v3((x, yb + 8, Z_PTFE)),
              blk, COL_ACE, bevel=1.2 * MM, segs=2)
        C.tube(f"ACE_PortClip_{i + 1}", 5.6 * MM, 2.3 * MM, 2.6 * MM, v3((x, yb + 10.5, Z_PTFE)),
               mat("Clip_Blue"), COL_ACE, verts=32, rot=(math.radians(90), 0, 0))
        C.tube(f"ACE_PortCollet_{i + 1}", 3.4 * MM, 2.05 * MM, 1.6 * MM,
               v3((x, yb + 12.2, Z_PTFE)), blk, COL_ACE, verts=24,
               rot=(math.radians(90), 0, 0))


# ============================================================================= spools
def _wind_profile(n_per=6, depth=0.42, crown=0.5, pitch=FIL_PITCH):
    """Closed (axial, r) loop for the wound filament: inner barrel -> grooved outer surface."""
    half = SPOOL_W / 2 - FLANGE_T - 0.15
    strands = int(round(2 * half / pitch))
    pitch = 2 * half / strands
    outer = []
    for i in range(strands * n_per + 1):
        a = -half + i * pitch / n_per
        u = (i % n_per) / n_per
        r = WIND_R - depth * (1 - math.sin(math.pi * u)) + crown * (1 - (a / half) ** 2)
        outer.append((a, r))
    # loop: inner edge (-half -> +half), then outer surface back from +half to -half
    return [(-half, BARREL_R), (half, BARREL_R)] + list(reversed(outer))


def build_spools():
    blk = mat("Spool_Black")
    wind = _wind_profile()
    flange = fillet([(-FLANGE_T / 2, BORE_R), (FLANGE_T / 2, BORE_R), (FLANGE_T / 2, FLANGE_R),
                     (-FLANGE_T / 2, FLANGE_R)], [0, 0, 1.3, 1.3], 3)
    for n, xc in enumerate(SPOOL_X, start=1):
        ph = math.radians(17 * n)
        for side, sx in (("L", -1), ("R", 1)):
            xf = xc + sx * (SPOOL_W / 2 - FLANGE_T / 2)
            f = revolve(f"Spool_S{n}_Flange{side}", flange, (xf, SPOOL_Y, SPOOL_Z), COL_SPOOLS,
                        blk, segs=128, phase=ph)
            holes = []
            for k in range(4):
                a = ph + math.radians(45 + 90 * k)
                holes.append(C.cylinder("Spool_cut", 15 * MM, 12 * MM,
                                        v3((xf, SPOOL_Y + 68 * math.cos(a),
                                            SPOOL_Z + 68 * math.sin(a))),
                                        None, COL_SPOOLS, verts=32,
                                        rot=(0, math.radians(90), 0)))
            for hcut in holes:
                boolean(f, hcut)
            bake(f, holes)
            one_material(f, blk)
            smooth(f)
        barrel = revolve(f"Spool_S{n}_Barrel",
                         [(-SPOOL_W / 2 + FLANGE_T, BORE_R), (SPOOL_W / 2 - FLANGE_T, BORE_R),
                          (SPOOL_W / 2 - FLANGE_T, BARREL_R - 0.5),
                          (-SPOOL_W / 2 + FLANGE_T, BARREL_R - 0.5)],
                         (xc, SPOOL_Y, SPOOL_Z), COL_SPOOLS, blk, segs=64)
        smooth(barrel)
        fil = revolve(f"Filament_S{n}", wind, (xc, SPOOL_Y, SPOOL_Z), COL_SPOOLS,
                      mat(f"Filament_S{n}"), segs=192, phase=ph)
        smooth(fil, auto=False)
        fil["slot"] = n
        # feed strand: leaves the wind at the front-top and drops into the tray inlet
        th = math.radians(38)
        xs = xc + (11 if n % 2 else -9)
        xm = TICK_X[n - 1]
        sy, sz = SPOOL_Y - WIND_R * math.sin(th), SPOOL_Z + WIND_R * math.cos(th)
        st = tube_path(f"Filament_S{n}_Strand",
                       [(xs, sy + 1.5, sz + 1.0), (xs + (xm - xs) * 0.25, sy - 22, sz - 20),
                        (xm, -58, 598), (xm, -64.5, Z_TRAY - 1.0)],
                       0.875, mat(f"Filament_S{n}"), col=COL_SPOOLS, res=16)
        st["slot"] = n


# ============================================================================= PTFE + cables
def _catmull(ctrl, samples=240):
    pts = [Vector(p) for p in ctrl]
    pts = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    segs = len(pts) - 3
    for s in range(samples + 1):
        t = s / samples * segs
        i = min(int(t), segs - 1)
        u = t - i
        p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return out


def build_ptfe():
    # printer-side ends: body.py hub inputs (2 x 2 grid under the hub stem), else fallbacks
    inputs = [_obj_center(f"S1_HubInput_{i}") for i in range(4)]
    if any(p is None for p in inputs):
        hx, hy, hz = _empty_loc("S1_HUB_INLET", HUB_INLET_DEFAULT)
        inputs = [(hx - 5.5, hy - 3, hz), (hx + 5.5, hy - 3, hz), (hx - 5.5, hy + 3, hz),
                  (hx + 5.5, hy + 3, hz)]
    hx = sum(p[0] for p in inputs) / 4
    hy = sum(p[1] for p in inputs) / 4
    hz = min(p[2] for p in inputs)
    # slot 1 runs on the outside of the loop (= +X side at the hub)
    order = sorted(range(4), key=lambda i: (-inputs[i][0], -inputs[i][1]))
    yb = Y_BACK + 12.5
    # broad U (refs/community/s1combo_rear_straight_3dwithus): each tube drops from its socket,
    # the bundle swings out to the rear-view right, down nearly to the floor, back up into the hub
    ctrl = [(0, yb + 17, 448), (-6, yb + 21, 412), (-50, yb + 22, 350), (-112, yb + 22, 262),
            (-124, yb + 22, 160), (-90, yb + 22, 72), (-10, yb + 22, 52), (72, yb + 22, 78),
            (hx - 2, yb + 18, 150), (hx, hy + 6, hz - 42)]
    path = _catmull(ctrl)
    cen = Vector((0, 0, 240))
    N = len(path)
    for i in range(4):
        k = 1.5 - i          # slot 1 on the outside of the U (-X at the sockets, +X at the hub)
        pts = []
        for j, p in enumerate(path):
            t = j / (N - 1)
            tan = (path[min(j + 1, N - 1)] - path[max(j - 1, 0)])
            nrm = Vector((-tan.z, 0, tan.x)).normalized()
            if nrm.dot(Vector((p.x - cen.x, 0, p.z - cen.z))) < 0:
                nrm = -nrm
            if t < 0.16:
                spread = 17 + (6.0 - 17) * (0.5 - 0.5 * math.cos(math.pi * t / 0.16))
            else:
                spread = 6.0
            q = p + nrm * (k * spread)
            q.y += 1.0 * k * math.sin(math.pi * t)
            pts.append(q)
        x0 = PTFE_X[i]
        ex, ey, ez = inputs[order[i]]
        sub = ([Vector((x0, yb - 1.0, Z_PTFE)), Vector((x0, yb + 8, Z_PTFE - 3)),
                Vector((x0, yb + 14, Z_PTFE - 14))] + pts[4:N - 12:9]
               + [Vector((ex, ey, hz - 24)), Vector((ex, ey, ez + 0.6))])
        ob = tube_path(f"PTFE_S{i + 1}", [tuple(p) for p in sub], 2.0, mat("PTFE"), res=10)
        ob["slot"] = i + 1

    # signal cable: ACE rear-left socket -> printer rear signal port
    sp = _obj_center("S1_SignalPort_0")
    sx, sy, sz = (sp[0], 205.0 + 1.5, sp[2]) if sp else SIGNAL_PORT_DEFAULT
    tube_path("ACE_SignalCable", [(147, Y_BACK + 4, 488), (148, Y_BACK + 12, 484),
                                  (158, Y_BACK + 24, 452), (166, Y_BACK + 28, 392),
                                  (sx + 6, sy + 20, sz + 34), (sx, sy + 9, sz + 3), (sx, sy, sz)],
              2.2, mat("Rubber"))
    # ACE mains lead from the IEC inlet down to the floor
    tube_path("ACE_PowerCord", [(-141, Y_BACK + 4.8, 500), (-141, Y_BACK + 14, 498),
                                (-156, Y_BACK + 28, 462), (-172, Y_BACK + 36, 330),
                                (-176, Y_BACK + 40, 120), (-180, Y_BACK + 55, 18),
                                (-184, Y_BACK + 110, 3.2), (-190, Y_BACK + 260, 3.2)],
              3.2, mat("Rubber"))
    C.box("ACE_PowerPlug", (20 * MM, 14 * MM, 26 * MM), v3((-141, Y_BACK + 10, 500)),
          mat("Plastic_Black"), COL_PTFE, bevel=2 * MM, segs=3)


# ============================================================================= entry point
def build():
    _materials()
    build_base()
    build_lid()
    build_insert()
    build_tray()
    build_logo()
    build_rear()
    build_spools()
    build_ptfe()
    # tag everything for the renderers
    for name in (COL_ACE, COL_SPOOLS, COL_PTFE):
        for ob in C.collection(name).objects:
            ob["module"] = "ace"
