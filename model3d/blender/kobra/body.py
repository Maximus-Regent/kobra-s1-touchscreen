"""Kobra S1 printer exterior: silver front frame, charcoal shell, smoked door (+frit, handle,
wordmark, hinges), inset smoked top cover + pull tab, touchscreen on its hinge, feet, rear panel
(vents, ports, power inlet/switch, excess chute, spool-holder port, 4-in-1 filament hub, PTFE inlet).

Collection PRINTER_BODY, all parented to KOBRA_ROOT. The chamber is left EMPTY behind the door
(interior.py owns the inner walls: x +-176, y -184..183, z 30..456).

Deviations from SPEC.md (measured on refs/official/s1combo_front_official_1000px.jpg, 1.125 px/mm,
cross-checked on s1_front_right_official_1000px.jpg and the rear/profile test photos):
  * Wordmark: ~141 mm wide, cap height ~9 mm (spec said ~113 wide). Photo ratio wordmark/door
    width = 0.40 in two independent official images -> 141 mm.
  * Front-face corner radius of the silver ring reads ~16-18 mm (spec 22). Built as an 18 mm
    section radius with a 10 mm roll from the front face into the sides/top, so the front face
    proper is 23 mm = 10 roll + 8 flat + 5 chamfer, matching the measured band.
  * Side->top edges R 18 (spec 22): rear photos show ~R18-20 top corners; back vertical edges
    are a tighter R 8 (rear/profile photos show an almost square back edge).
  * Door face sits 6 mm behind the frame face (spec ~4): the 5 mm inner chamfer has to land
    on the glass edge; reads correctly against the front-right official render.
  * Touchscreen glass bottom ends up at z ~479, housing on a hinge barrel at z 470 standing on a
    foot on the frame's top band (photo: glass bottom z 479, base bar bottom z 468).
  * Top pull tab: 58 W x 11 H (above the top) x 14 D stadium, sits ON the front edge of the
    smoked top cover (y ~ -172), not on the silver band (gadgeteer + front-right photos).
"""
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix
from . import common as C, materials as M

COL = "PRINTER_BODY"
mm = C.mm

# ---------------------------------------------------------------------------- master numbers (mm)
W2 = 200.0                 # half width
Y_FRONT, Y_BACK = -205.0, 205.0
Z_BOT, Z_TOP = 6.0, 463.0  # body bottom (on feet) / top surface
R_SEC = 18.0               # XZ-section corner radius (front silhouette + side->top edges)
FR_DEPTH = 28.0            # silver ring depth
Y_FR_BACK = Y_FRONT + FR_DEPTH   # -177
FR_ROLL = 13.0
FR_ROLL_DEPTH = 18.0
            # front-face roll radius
BAND_LR, BAND_TOP, BAND_BOT = 23.0, 21.0, 23.0
CHAMFER = 5.0
OPEN_R = 14.0
OPEN_X0, OPEN_X1 = -W2 + BAND_LR, W2 - BAND_LR            # +-177
OPEN_Z0, OPEN_Z1 = Z_BOT + BAND_BOT, Z_TOP - BAND_TOP     # 29 .. 442
DOOR_T = 4.0
DOOR_Y0 = Y_FRONT + 6.0     # door front face (-199)
DOOR_Y1 = DOOR_Y0 + DOOR_T  # door back face (-195)
BACK_ROLL = 8.0
SHELL_T = 1.5

TOP_W, TOP_D, TOP_R = 350.0, 340.0, 7.0
TOP_CY = -1.0              # top cover centre y (front edge -171, back edge 169)

FONT_CANDIDATES = [
    "/System/Library/Fonts/Avenir Next.ttc",          # face 0 = Avenir Next Bold (round O, wide C)
    "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf",
    "C:/Windows/Fonts/GOTHICB.TTF",                   # Windows: Century Gothic Bold (wide geometric)
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


# ---------------------------------------------------------------------------- materials
def _materials():
    P, h = C.principled, C.srgb
    m = {
        "frame": M.get("S1_FrameSilver"),
        "shell": M.get("S1_Charcoal"),
        "door": M.get("S1_SmokedPC"),
        "top": M.get("S1_TopPC"),
        "frit": M.get("FritBlack"),
        "black": M.get("Plastic_Black"),
        "dgrey": M.get("Plastic_DarkGrey"),
        "white": M.get("PrintWhite"),
        "rubber": M.get("Rubber"),
        "glass": M.get("ScreenGlass"),
        "ptfe": M.get("PTFE"),
        "rod": M.get("Metal_Rod"),
        "mdark": M.get("Metal_Dark"),
        # module-specific
        "handle": P("S1_Handle", color=h("#DCDEE0"), rough=0.3, metal=0.2, spec=0.5, coat=0.3),  # satin light plastic (metal read dark on black)
        "rim": P("S1_ScreenRim", color=h("#9A9EA3"), rough=0.3, metal=0.85, aniso=0.2),
        "knob": P("S1_Knob", color=h("#C8CBCE"), rough=0.18, metal=1.0, aniso=0.6),
        "hub": P("S1_HubGrey", color=h("#55585D"), rough=0.45, metal=0.15, spec=0.45,
                 bump="fine_texture"),
        "red": P("S1_SwitchRed", color=h("#D0121B"), rough=0.35, spec=0.5),
        "chute": P("S1_ChuteWhite", color=h("#6E7072"), rough=0.5),  # was glowing through the chamber
        "cavity": P("S1_Cavity", color=h("#08090A"), rough=0.8, spec=0.2),
    }
    return m


# ---------------------------------------------------------------------------- 2D helpers
def rrect_pts(x0, x1, z0, z1, r, segs, support=0.8):
    """Counter-clockwise (seen from -Y, i.e. from the front) rounded rect in the XZ plane.
    Always (segs+1)*4 points so rings of different sizes bridge 1:1."""
    r = max(0.05, min(r, (x1 - x0) / 2 - 0.01, (z1 - z0) / 2 - 0.01))
    out = []
    corners = [(x1 - r, z0 + r, -90), (x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180)]
    sup = min(support, (x1 - x0) / 2 - r - 0.01, (z1 - z0) / 2 - r - 0.01) if support else 0.0
    for cx, cz, a0 in corners:
        a_s, a_e = math.radians(a0), math.radians(a0 + 90)
        if sup > 0:   # support vertex on the straight before the arc (keeps flat panels flat-shaded)
            px, pz = cx + r * math.cos(a_s), cz + r * math.sin(a_s)
            out.append((px + sup * math.sin(a_s), pz - sup * math.cos(a_s)))
        for i in range(segs + 1):
            a = math.radians(a0 + 90.0 * i / segs)
            out.append((cx + r * math.cos(a), cz + r * math.sin(a)))
        if sup > 0:
            px, pz = cx + r * math.cos(a_e), cz + r * math.sin(a_e)
            out.append((px - sup * math.sin(a_e), pz + sup * math.cos(a_e)))
    return out


def fillet_polyline(pts, radii, n=6, closed=True):
    """Round the corners of a 2D polyline. radii[i] = fillet radius at pts[i] (0 = sharp)."""
    out = []
    N = len(pts)
    for i in range(N):
        p = Vector(pts[i])
        r = radii[i]
        if r <= 0 or (not closed and (i == 0 or i == N - 1)):
            out.append(tuple(p))
            continue
        a = Vector(pts[i - 1]) - p
        b = Vector(pts[(i + 1) % N]) - p
        a.normalize()
        b.normalize()
        ang = a.angle(b)
        t = r / math.tan(ang / 2)
        p1 = p + a * t
        p2 = p + b * t
        bis = (a + b).normalized()
        c = p + bis * (r / math.sin(ang / 2))
        v1 = p1 - c
        v2 = p2 - c
        sweep = math.atan2(v1.x * v2.y - v1.y * v2.x, v1.dot(v2))
        a0 = math.atan2(v1.y, v1.x)
        for k in range(n + 1):
            aa = a0 + sweep * k / n
            out.append((c.x + r * math.cos(aa), c.y + r * math.sin(aa)))
    return out


def add_support(pts, d=0.7, closed=True):
    """Insert a vertex d from each end of every straight segment longer than 4d, so smooth
    shading doesn't bleed arc normals across big flat faces."""
    out = []
    N = len(pts)
    rng = range(N) if closed else range(N - 1)
    for i in rng:
        a, b = Vector(pts[i]), Vector(pts[(i + 1) % N])
        out.append(tuple(a))
        L = (b - a).length
        if L > 4 * d:
            t = (b - a) / L
            out.append(tuple(a + t * d))
            out.append(tuple(b - t * d))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


def _mesh_obj(name, bm, mat=None, parent=None, smooth=True):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        ob.data.materials.append(mat)
    C.link(ob, COL, parent)
    if smooth:
        for p in ob.data.polygons:
            p.use_smooth = True
    return ob


def _auto_smooth(ob, angle=35):
    C.shade_smooth(ob)
    # shade_smooth may fail silently in background; make sure polys are smooth anyway
    for p in ob.data.polygons:
        p.use_smooth = True


def loft_rings(bm, rings, closed=False, cap_first=False, cap_last=False):
    """rings: list of lists of (x,y,z) in mm with equal length. Bridges consecutive rings."""
    vrings = [[bm.verts.new(mm(*p)) for p in ring] for ring in rings]
    n = len(rings[0])
    pairs = list(zip(vrings[:-1], vrings[1:]))
    if closed:
        pairs.append((vrings[-1], vrings[0]))
    for ra, rb in pairs:
        for i in range(n):
            j = (i + 1) % n
            try:
                bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
            except ValueError:
                pass
    if cap_first:
        bm.faces.new(list(reversed(vrings[0])))
    if cap_last:
        bm.faces.new(vrings[-1])
    return vrings


def prism(bm, outline, a0, a1, axis="Y"):
    """Add a closed prism to bm. outline = 2D pts (mm) in the plane normal to axis, extruded
    from a0 to a1 along axis. axis Y: outline=(x,z); Z: (x,y); X: (y,z)."""
    def P(u, v, w):
        if axis == "Y":
            return mm(u, w, v)
        if axis == "Z":
            return mm(u, v, w)
        return mm(w, u, v)
    va = [bm.verts.new(P(u, v, a0)) for u, v in outline]
    vb = [bm.verts.new(P(u, v, a1)) for u, v in outline]
    n = len(outline)
    bm.faces.new(va)
    bm.faces.new(list(reversed(vb)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((va[i], va[j], vb[j], vb[i]))


def rr_outline(cx, cz, w, h, r, segs=6, rot=0.0):
    pts = rrect_pts(-w / 2, w / 2, -h / 2, h / 2, r, segs)
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + x * c - z * s, cz + x * s + z * c) for x, z in pts]


def rr_prism_obj(name, cx, cz, w, h, r, a0, a1, mat, axis="Y", segs=6, bevel=0.0, parent=None,
                 bevel_segs=3):
    bm = bmesh.new()
    prism(bm, rr_outline(cx, cz, w, h, r, segs), a0, a1, axis)
    ob = _mesh_obj(name, bm, mat, parent)
    if bevel > 0:
        bv = ob.modifiers.new("Bevel", "BEVEL")
        bv.width = mm(bevel)
        bv.segments = bevel_segs
        bv.limit_method = "ANGLE"
        bv.angle_limit = math.radians(50)
    _auto_smooth(ob)
    return ob


# ---------------------------------------------------------------------------- front frame
def _frame_ring(u, y, segs):
    """Ring at band-inset u (0 = outer silhouette, 23 = door opening) at depth y."""
    f = u / BAND_LR
    x0 = -W2 + u
    x1 = W2 - u
    z1 = Z_TOP - BAND_TOP * f
    z0 = Z_BOT + BAND_BOT * f
    if u <= FR_ROLL:
        r = R_SEC - u
    else:
        r = (R_SEC - FR_ROLL) + (OPEN_R - (R_SEC - FR_ROLL)) * min(1.0, (u - FR_ROLL) / (BAND_LR - FR_ROLL))
    return [(x, y, z) for x, z in rrect_pts(x0, x1, z0, z1, r, segs)]


def build_frame(m):
    # closed profile in (u, y): inner wall back -> back face -> outer -> roll -> face -> chamfer
    # the front roll is elliptical: FR_ROLL inset on the face, FR_ROLL_DEPTH back along the sides
    # (profile photos show a ~R25 top-front corner while the face band keeps its 13 mm highlight)
    ell = []
    for k in range(13):
        t = math.radians(90.0 * k / 12)
        ell.append((FR_ROLL - FR_ROLL * math.cos(t), Y_FRONT + FR_ROLL_DEPTH - FR_ROLL_DEPTH * math.sin(t)))
    prof = [
        (BAND_LR, Y_FR_BACK),                 # A inner wall, back
        (0.0, Y_FR_BACK),                     # B outer back edge
    ] + ell + [                               # C front roll
        (BAND_LR - CHAMFER, Y_FRONT),         # D face -> chamfer
        (BAND_LR, Y_FRONT + CHAMFER),         # E chamfer -> inner wall
    ]
    radii = [0.0, 1.0] + [0.0] * len(ell) + [2.5, 1.2]
    pts = add_support(fillet_polyline(prof, radii, n=8))
    # drop any duplicate consecutive points
    clean = []
    for p in pts:
        if not clean or (Vector(p) - Vector(clean[-1])).length > 1e-4:
            clean.append(p)
    rings = [_frame_ring(u, y, 10) for u, y in clean]
    bm = bmesh.new()
    loft_rings(bm, rings, closed=True)
    ob = _mesh_obj("S1_FrontFrame", bm, m["frame"])
    _auto_smooth(ob)
    return ob


# ---------------------------------------------------------------------------- shell
def _shell_ring(u, y, segs):
    x0, x1 = -W2 + u, W2 - u
    z0, z1 = Z_BOT + u, Z_TOP - u
    return [(x, y, z) for x, z in rrect_pts(x0, x1, z0, z1, R_SEC - u, segs)]


def _cutters_rear(m):
    """Two cutter objects for the shell: 'pockets/holes' and 'vent slots'."""
    yb = Y_BACK
    bmA = bmesh.new()
    # top cover opening (through the roof)
    prism(bmA, rr_outline(0, TOP_CY, TOP_W + 2, TOP_D + 2, TOP_R + 1, 8), Z_TOP - 12, Z_TOP + 10, "Z")
    # vent pockets (1 mm deep stamped recess)
    for cx, cz, w, h in VENTS:
        prism(bmA, rr_outline(cx, cz, w, h, 6, 6), yb - 1.0, yb + 10, "Y")
    # excess chute (through)
    prism(bmA, rr_outline(CHUTE[0], CHUTE[1], CHUTE[2], CHUTE[3], 3, 4), yb - 20, yb + 10, "Y")
    # spool-holder port recess
    prism(bmA, rr_outline(SPOOL[0], SPOOL[1], 66, 26, 13, 8), yb - 1.2, yb + 10, "Y")
    # power module (through)
    prism(bmA, rr_outline(POWER[0], POWER[1], 47, 25, 2, 3), yb - 20, yb + 10, "Y")
    # PTFE inlet slot just under the roof (through)
    prism(bmA, rr_outline(SLOT[0], SLOT[1], 50, 14, 7, 8), yb - 20, yb + 10, "Y")
    # signal ports (through)
    for px in (SIG_X - 7, SIG_X + 7):
        prism(bmA, rr_outline(px, SIG_Z, 10, 8, 1, 2), yb - 20, yb + 10, "Y")
    # USB-A on the right side, high near the front
    prism(bmA, rr_outline(USB[0], USB[1], 14, 6, 1, 2), W2 - 20, W2 + 10, "X")
    a = _mesh_obj("S1_CutHoles", bmA, None, smooth=False)

    bmB = bmesh.new()
    ang = math.radians(52)   # "/" seen from the back = falling toward +X
    for cx, cz, w, h in VENTS:
        _vent_slots(bmB, cx, cz, w - 14, h - 14, ang, yb)
    b = _mesh_obj("S1_CutSlots", bmB, None, smooth=False)
    for c in (a, b):
        c.hide_render = True
        c.hide_viewport = True
        c.display_type = "WIRE"
    return a, b


def _vent_slots(bm, cx, cz, w, h, ang, yb, pitch=6.4, sw=3.0, seg_len=15.0, gap=4.0):
    """Diagonal slot lattice clipped to a w x h box, slots in short staggered segments."""
    d = Vector((-math.cos(ang), math.sin(ang)))       # slot direction in (x, z)
    nrm = Vector((d.y, -d.x))
    half = math.hypot(w, h) / 2 + 10
    k = -half
    row = 0
    while k <= half:
        o = Vector((cx, cz)) + nrm * k
        # clip the infinite line o + t d to the box
        tmin, tmax = -1e9, 1e9
        for i, (lo, hi) in enumerate(((cx - w / 2, cx + w / 2), (cz - h / 2, cz + h / 2))):
            if abs(d[i]) < 1e-9:
                if not (lo <= o[i] <= hi):
                    tmin, tmax = 1, 0
                continue
            t1, t2 = (lo - o[i]) / d[i], (hi - o[i]) / d[i]
            tmin, tmax = max(tmin, min(t1, t2)), min(tmax, max(t1, t2))
        t = tmin + (row % 2) * (seg_len + gap) / 2
        while t + 5 < tmax:
            t2 = min(t + seg_len, tmax)
            if t2 - t >= 5:
                c = o + d * ((t + t2) / 2)
                L = t2 - t
                prism(bm, rr_outline(c.x, c.y, L, sw, sw / 2 - 0.05, 4, rot=math.atan2(d.y, d.x)),
                      yb - 20, yb + 10, "Y")
            t = t2 + gap
        k += pitch
        row += 1


def build_shell(m):
    # profile (u, y) from the open front edge to the back; back closed by an n-gon cap
    prof = [(0.0, Y_FR_BACK + 0.6), (0.0, Y_BACK), (BACK_ROLL + 2.0, Y_BACK)]
    pts = add_support(fillet_polyline(prof, [0.0, BACK_ROLL, 0.0], n=8, closed=False), closed=False)
    rings = [_shell_ring(u, y, 10) for u, y in pts]
    bm = bmesh.new()
    loft_rings(bm, rings, cap_last=True)
    ob = _mesh_obj("S1_Shell", bm, m["shell"])
    so = ob.modifiers.new("Solidify", "SOLIDIFY")
    so.thickness = mm(SHELL_T)
    so.offset = -1.0
    so.use_even_offset = True
    so.use_rim = True
    holes, slots = _cutters_rear(m)
    for c in (holes, slots):
        b = ob.modifiers.new(f"Bool_{c.name}", "BOOLEAN")
        b.operation = "DIFFERENCE"
        b.object = c
        b.solver = "EXACT"
    # no Bevel here: bevelling the exact-boolean n-gons of the back face displaces vertices and
    # wrecks the shading of the big flat panel; the sheet is only 1.5 mm so cut edges read fine.
    _auto_smooth(ob)
    return ob


# ---------------------------------------------------------------------------- door
def build_door(m):
    hinge = bpy.data.objects.new("S1_DoorHinge", None)
    bpy.context.scene.collection.objects.link(hinge)
    hinge.empty_display_size = 0.05
    hinge.location = mm(OPEN_X0 + 1.0, DOOR_Y1, 0)
    C.link(hinge, COL)
    hinge.location = mm(OPEN_X0 + 1.0, DOOR_Y1, 0)
    hx = OPEN_X0 + 1.0   # local x offset of the hinge line

    dw = (OPEN_X1 - OPEN_X0) - 2.0
    dh = (OPEN_Z1 - OPEN_Z0) - 2.0
    cz = (OPEN_Z0 + OPEN_Z1) / 2
    lx = 0.0 - hx            # door centre in hinge-local x
    ly0, ly1 = DOOR_Y0 - DOOR_Y1, 0.0
    door = rr_prism_obj("S1_Door", lx, cz, dw, dh, OPEN_R - 1, ly0, ly1, m["door"], "Y", segs=10,
                        bevel=1.0, parent=hinge)
    door["glass"] = True
    # black printed border on the inside face (12 mm), as a thin ring just behind the glass
    bm = bmesh.new()
    outer = rr_outline(lx, cz, dw - 1.0, dh - 1.0, OPEN_R - 1.5, 10)
    inner = rr_outline(lx, cz, dw - 25.0, dh - 25.0, OPEN_R - 9, 10)
    vo = [bm.verts.new(mm(x, 0.05, z)) for x, z in outer]
    vi = [bm.verts.new(mm(x, 0.05, z)) for x, z in inner]
    vo2 = [bm.verts.new(mm(x, 0.35, z)) for x, z in outer]
    vi2 = [bm.verts.new(mm(x, 0.35, z)) for x, z in inner]
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vo[i], vo[j], vi[j], vi[i]))
        bm.faces.new((vo2[j], vo2[i], vi2[i], vi2[j]))
        bm.faces.new((vo[j], vo[i], vo2[i], vo2[j]))
        bm.faces.new((vi[i], vi[j], vi2[j], vi2[i]))
    frit = _mesh_obj("S1_DoorFrit", bm, m["frit"], parent=hinge)
    # handle: dark mount + silver pill (centre x 151, z 234, proud ~10)
    hxl = 151.0 - hx
    rr_prism_obj("S1_DoorHandleMount", hxl, 234.0, 18, 57, 9, ly0 - 2.0, ly0 + 0.01, m["black"],
                 "Y", segs=8, bevel=0.6, parent=hinge)
    rr_prism_obj("S1_DoorHandle", hxl, 234.0, 15, 54, 7.5, ly0 - 10.0, ly0 - 1.5, m["handle"],
                 "Y", segs=10, bevel=3.0, parent=hinge, bevel_segs=5)
    # wordmark
    _wordmark(m, hinge, -hx, ly0 - 0.06)
    # small hinge blocks behind the left edge (visible through the glass)
    for z in (115.0, 377.0):
        rr_prism_obj(f"S1_DoorHingeBlock_{int(z)}", OPEN_X0 + 6 - hx, z, 10, 32, 2, 0.4, 14,
                     m["black"], "Y", segs=2, bevel=0.6, parent=hinge)
    return hinge


def _font():
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return bpy.data.fonts.load(p, check_existing=True)
            except Exception:
                pass
    return None


def _wordmark(m, parent, lx, ly):
    cu = bpy.data.curves.new("S1_Wordmark", "FONT")
    cu.body = "ANYCUBIC KOBRA S1"
    f = _font()
    if f:
        cu.font = f
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_character = 1.08
    cu.offset = 0.012   # embolden (fraction of size)
    cu.size = 1.0
    ob = bpy.data.objects.new("S1_Wordmark", cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(m["white"])
    C.link(ob, COL, parent)
    # measure at size 1 and scale to the measured 141 mm x 9 mm cap height
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    w = max(xs) - min(xs)
    hcap = max(ys) - min(ys)
    ob.evaluated_get(dg).to_mesh_clear()
    sx = mm(141.0) / w
    sy = mm(9.0) / hcap
    ob.scale = (sx, sy, 1)
    ob.rotation_euler = (math.radians(90), 0, 0)
    ob.location = mm(lx, ly, 67.5)
    return ob


# ---------------------------------------------------------------------------- top
def build_top(m):
    zt = Z_TOP
    top = rr_prism_obj("S1_TopCover", 0, TOP_CY, TOP_W, TOP_D, TOP_R, zt - 4.0, zt, m["top"], "Z",
                       segs=8, bevel=0.8)
    top["glass"] = True
    # printed border underneath (10 mm)
    bm = bmesh.new()
    outer = rr_outline(0, TOP_CY, TOP_W - 1, TOP_D - 1, TOP_R - 0.5, 8)
    inner = rr_outline(0, TOP_CY, TOP_W - 21, TOP_D - 21, 3, 8)
    n = len(outer)
    lv = []
    for z in (zt - 4.35, zt - 4.05):
        lv.append(([bm.verts.new(mm(x, y, z)) for x, y in outer], [bm.verts.new(mm(x, y, z)) for x, y in inner]))
    (o0, i0), (o1, i1) = lv
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((o0[j], o0[i], i0[i], i0[j]))
        bm.faces.new((o1[i], o1[j], i1[j], i1[i]))
        bm.faces.new((o0[i], o0[j], o1[j], o1[i]))
        bm.faces.new((i0[j], i0[i], i1[i], i1[j]))
    _mesh_obj("S1_TopFrit", bm, m["frit"])
    # support ledge under the glass so the opening edge isn't a hairline
    # pull tab: stadium 58 W x 11 H x 14 D, on the front edge of the cover
    yf = TOP_CY - TOP_D / 2
    rr_prism_obj("S1_TopTab", 0, zt + 5.5, 58, 11, 5.5, yf - 7, yf + 7, m["handle"], "Y", segs=10,
                 bevel=2.0, bevel_segs=4)
    rr_prism_obj("S1_TopTabMount", 0, zt + 0.6, 60, 2.2, 1.0, yf - 6, yf + 8, m["black"], "Y",
                 segs=2, bevel=0.4)


# ---------------------------------------------------------------------------- touchscreen
SCREEN_X = 109.0
HINGE_Y, HINGE_Z = -191.0, 471.0
SCR_W, SCR_H, SCR_T, SCR_R = 124.0, 78.0, 13.0, 8.0
SCR_TILT = 15.0


def build_screen(m):
    piv = bpy.data.objects.new("S1_ScreenPivot", None)
    bpy.context.scene.collection.objects.link(piv)
    piv.empty_display_size = 0.04
    C.link(piv, COL)
    piv.location = mm(SCREEN_X, HINGE_Y, HINGE_Z)
    piv.rotation_euler = (math.radians(-SCR_TILT), 0, 0)
    z0 = 6.0                       # housing bottom above the hinge axis
    cz = z0 + SCR_H / 2
    yf = -SCR_T / 2                # housing front face (local)
    # housing (silver-grey shell)
    rr_prism_obj("S1_ScreenHousing", 0, cz, SCR_W, SCR_H, SCR_R, yf, yf + SCR_T - 2.0, m["rim"],
                 "Y", segs=10, bevel=1.6, parent=piv, bevel_segs=4)
    # dark back cover
    rr_prism_obj("S1_ScreenBack", 0, cz, SCR_W - 6, SCR_H - 6, SCR_R - 3, yf + SCR_T - 2.5,
                 yf + SCR_T, m["dgrey"], "Y", segs=8, bevel=1.0, parent=piv)
    # cover glass (black), slightly proud, thin rim of housing visible around it
    # real units: ~3 mm rim at top/sides, ~5 mm silver chin under the glass
    gw, gh = SCR_W - 6.0, SCR_H - 8.0
    gcz = z0 + 5.0 + gh / 2
    rr_prism_obj("S1_ScreenGlass", 0, gcz, gw, gh, SCR_R - 3, yf - 0.7, yf + 0.3,
                 m["glass"], "Y", segs=10, bevel=0.4, parent=piv)
    ui = _screen_ui_path()
    if ui:
        mat = C.image_mat("S1_ScreenUI", ui, rough=0.15, emission_strength=1.5)
        _ui_plane(piv, 0.0, gcz, (gh - 8.0) * 5.0 / 3.0, gh - 8.0, yf - 0.72, mat)
    # hinge: barrel + brushed end knob, and the foot standing on the frame's top band
    C.cylinder("S1_ScreenHingeBarrel", mm(5.5), mm(SCR_W - 10), (0, 0, 0), m["rim"], COL, verts=32,
               rot=(0, math.radians(90), 0), bevel=mm(0.6), parent=piv)
    C.cylinder("S1_ScreenHingeKnob", mm(9.0), mm(5.0), mm(SCR_W / 2 + 1.5, 0, 0), m["knob"], COL,
               verts=48, rot=(0, math.radians(90), 0), bevel=mm(0.8), parent=piv)
    C.cylinder("S1_ScreenHingeKnobL", mm(6.5), mm(3.0), mm(-SCR_W / 2 + 4.5, 0, 0), m["rim"], COL,
               verts=32, rot=(0, math.radians(90), 0), bevel=mm(0.6), parent=piv)
    # foot (not tilted)
    rr_prism_obj("S1_ScreenFoot", SCREEN_X, -186.5, SCR_W - 4, 19, 5, Z_TOP - 0.2, Z_TOP + 4.5,
                 m["rim"], "Z", segs=6, bevel=1.2)
    rr_prism_obj("S1_ScreenFootPad", SCREEN_X, -186.5, SCR_W - 8, 15, 4, Z_TOP - 0.4,
                 Z_TOP + 0.4, m["black"], "Z", segs=4)
    # USB-A port in the right end of the foot (visible from r34)
    return piv


def _screen_ui_path():
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.normpath(os.path.join(here, "..", "..", "device", "screen_ui.png"))
    return p if os.path.exists(p) else None


def _ui_plane(parent, cx, cz, w, h, y, mat):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new(mm(cx + sx * w / 2, y, cz + sz * h / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new(vs)
    for loop, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = (u, v)
    me = bpy.data.meshes.new("S1_ScreenUI")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("S1_ScreenUI", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    C.link(ob, COL, parent)
    return ob


# ---------------------------------------------------------------------------- rear details
# (cx, cz, w, h) in printer X / Z. Rear view: printer +X is on the viewer's LEFT.
VENTS = [(76.0, 226.0, 78.0, 90.0), (-98.0, 116.0, 66.0, 68.0)]
CHUTE = (-63.0, 190.0, 34.0, 60.0)
SPOOL = (-6.0, 286.0)
POWER = (106.0, 30.0)
SLOT = (45.0, 446.0)
SIG_X, SIG_Z = 146.0, 256.0
USB = (-170.0, 432.0)      # on the +X side face: (y, z)
HUB_X = 123.0


def build_rear(m):
    yb = Y_BACK
    # chute liner: white open box seen through the opening
    bm = bmesh.new()
    cx, cz, w, h = CHUTE
    prism(bm, rr_outline(cx, cz, w - 1.0, h - 1.0, 2.5, 4), yb - 34, yb - 0.3, "Y")
    ob = _mesh_obj("S1_ChuteLiner", bm, m["chute"])
    # delete the outward (+Y) cap so we look into the box
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for f in list(bm.faces):
        if f.normal.y > 0.9:
            bm.faces.remove(f)
    bm.to_mesh(ob.data)
    bm.free()
    so = ob.modifiers.new("Solidify", "SOLIDIFY")
    so.thickness = mm(1.2)
    so.offset = 1.0
    _auto_smooth(ob)
    # chute slope plate inside (purge drops out)
    C.box("S1_ChuteRamp", mm(w - 3, 30, 1.2), mm(cx, yb - 15, cz - h / 2 + 8), m["chute"], COL,
          rot=(math.radians(-18), 0, 0))
    # spool-holder port: inner plate with 2 screw holes
    sx, sz = SPOOL
    rr_prism_obj("S1_SpoolPortPlate", sx, sz, 58, 18, 9, yb - 1.25, yb - 0.6, m["shell"], "Y",
                 segs=8, bevel=0.3)
    for dx in (-15.0, 15.0):
        C.cylinder(f"S1_SpoolPortHole_{int(dx)}", mm(2.0), mm(0.3), mm(sx + dx, yb - 0.5, sz),
                   m["cavity"], COL, verts=16, rot=(math.radians(90), 0, 0))
    # power module: black bezel, red rocker, IEC C14 inlet
    px, pz = POWER
    rr_prism_obj("S1_PowerBezel", px, pz, 46.4, 24.4, 2, yb - 6, yb + 0.4, m["black"], "Y", segs=3,
                 bevel=0.5)
    rr_prism_obj("S1_PowerSwitch", px + 11.5, pz, 9, 13, 1.2, yb + 0.3, yb + 2.4, m["red"], "Y",
                 segs=3, bevel=0.6)
    rr_prism_obj("S1_IECInlet", px - 8.0, pz, 20, 15, 2.5, yb + 0.3, yb + 1.0, m["black"], "Y",
                 segs=3, bevel=0.3)
    rr_prism_obj("S1_IECCavity", px - 8.0, pz - 0.5, 15, 10, 2.0, yb + 0.9, yb + 1.05, m["cavity"],
                 "Y", segs=3)
    for dx, dz in ((-4.0, 1.5), (4.0, 1.5), (0.0, -2.5)):
        C.box(f"S1_IECPin_{dx}_{dz}", mm(1.2, 1.0, 2.6), mm(px - 8 + dx, yb + 1.3, pz + dz),
              m["rod"], COL, smooth=False)
    # PTFE inlet slot: rubber grommet
    sx, sz = SLOT
    bm = bmesh.new()
    prism(bm, rr_outline(sx, sz, 49.4, 13.4, 6.7, 8), yb - 4, yb + 0.6, "Y")
    gro = _mesh_obj("S1_InletGrommet", bm, m["rubber"])
    cut = rr_prism_obj("S1_InletGrommetCut", sx, sz, 42, 6, 3, yb - 3, yb + 2, None, "Y", segs=6)
    b = gro.modifiers.new("Bool", "BOOLEAN")
    b.object = cut
    b.solver = "EXACT"
    cut.hide_render = cut.hide_viewport = True
    bv = gro.modifiers.new("Bevel", "BEVEL")
    bv.width = mm(0.6)
    bv.segments = 2
    bv.limit_method = "ANGLE"
    _auto_smooth(gro)
    # signal sockets (4-pin ACE, 6-pin anti-block)
    for i, px_ in enumerate((SIG_X - 7, SIG_X + 7)):
        rr_prism_obj(f"S1_SignalPort_{i}", px_, SIG_Z, 9.6, 7.6, 1, yb - 6, yb + 0.2, m["black"],
                     "Y", segs=2)
        rr_prism_obj(f"S1_SignalPortHole_{i}", px_, SIG_Z - 0.6, 6.5, 4.0, 0.6, yb + 0.15, yb + 0.25,
                     m["cavity"], "Y", segs=2)
    # USB-A on the right side panel
    uy, uz = USB
    bm = bmesh.new()
    prism(bm, rr_outline(uy, uz, 13.4, 5.6, 0.8, 2), W2 - 6, W2 - 0.3, "X")
    _mesh_obj("S1_USBSocket", bm, m["black"])
    C.box("S1_USBTongue", mm(2, 11, 1.6), mm(W2 - 1.5, uy, uz + 0.8), m["white"], COL, smooth=False)
    # stamped crease lines on the rear panel (thin raised beads)
    for name, p0, p1 in (("T", (80, 417), (-92, 417)), ("B", (45, 37), (-148, 37)),
                         ("L", (155, 60), (155, 420)), ("R", (-163, 150), (-163, 420))):
        (x0, z0), (x1, z1) = p0, p1
        vertical = abs(x1 - x0) < 1e-6
        L = abs(z1 - z0) if vertical else abs(x1 - x0)
        bw, bh = (1.6, L) if vertical else (L, 1.6)
        rr_prism_obj(f"S1_RearCrease_{name}", (x0 + x1) / 2, (z0 + z1) / 2, bw, bh, 0.79,
                     yb - 0.2, yb + 0.45, m["shell"], "Y", segs=3, bevel=0.2)
    # perimeter screws
    screws = [(181, 446), (2, 446), (-61, 446), (-124, 446), (-184, 446),
              (166, 400), (166, 320), (166, 198), (166, 96),
              (-178, 380), (-178, 290), (-178, 200), (-178, 110),
              (52, 13), (-50, 13), (-140, 13), (183, 13), (96, 290), (52, 290)]
    for i, (x, z) in enumerate(screws):
        C.cylinder(f"S1_RearScrew_{i}", mm(2.9), mm(1.0), mm(x, yb + 0.45, z), m["mdark"], COL,
                   verts=16, rot=(math.radians(90), 0, 0), bevel=mm(0.35))
    _hub(m)


def _hub(m):
    yb = Y_BACK
    hx = HUB_X
    # upper box 47 W x 46 H x 17 D
    rr_prism_obj("S1_HubBox", hx, 323.0, 47, 46, 4, yb, yb + 17, m["hub"], "Y", segs=5, bevel=1.6)
    # lower stem with the 4 inputs at its bottom
    rr_prism_obj("S1_HubStem", hx - 6, 262.0, 27, 64, 3, yb, yb + 13, m["hub"], "Y", segs=4,
                 bevel=1.2)
    # two sockets on the stem's top front
    for i, dx in enumerate((-6.0, 6.0)):
        rr_prism_obj(f"S1_HubSocket_{i}", hx - 6 + dx, 290.0, 8, 6, 0.8, yb + 12.5, yb + 13.6,
                     m["black"], "Y", segs=2, bevel=0.2)
    # four push-fit inputs underneath (2 x 2)
    for i, (dx, dy) in enumerate(((-5.5, 3.5), (5.5, 3.5), (-5.5, 9.5), (5.5, 9.5))):
        C.cylinder(f"S1_HubInput_{i}", mm(2.6), mm(1.5), mm(hx - 6 + dx, yb + dy, 229.5),
                   m["mdark"], COL, verts=20)
        C.cylinder(f"S1_HubInputBore_{i}", mm(1.7), mm(0.2), mm(hx - 6 + dx, yb + dy, 228.7),
                   m["cavity"], COL, verts=16)
    # screws on the box face
    for i, (dx, dz) in enumerate(((17, 16), (-17, -16))):
        C.cylinder(f"S1_HubScrew_{i}", mm(2.6), mm(0.8), mm(hx + dx, yb + 17.2, 323 + dz),
                   m["cavity"], COL, verts=16, rot=(math.radians(90), 0, 0))
    # output fitting on top + short PTFE up into the roof slot
    C.cylinder("S1_HubOutlet", mm(4.2), mm(5.0), mm(hx + 4, yb + 8.5, 348.5), m["black"], COL,
               verts=24, bevel=mm(0.6))
    pts = [(hx + 4, yb + 8.5, 350), (hx + 4, yb + 9.5, 392), (hx - 8, yb + 10, 432),
           (hx - 40, yb + 9, 446), (SLOT[0] + 18, yb + 4, 446), (SLOT[0] + 4, yb - 6, 446)]
    C.curve_tube("S1_HubTubeOut", [mm(*p) for p in pts], mm(2.0), m["ptfe"], col=COL)
    sl = [(hx - 30, yb + 9.5, 445.5), (SLOT[0] + 18, yb + 4, 446), (SLOT[0] + 4, yb - 6, 446)]
    C.curve_tube("S1_HubTubeSleeve", [mm(*p) for p in sl], mm(3.3), m["rubber"], col=COL)


# ---------------------------------------------------------------------------- feet
def build_feet(m):
    for sx in (-1, 1):
        for sy in (-1, 1):
            C.cylinder(f"S1_Foot_{sx}_{sy}", mm(14), mm(6.4), mm(sx * 165, sy * 170, 3.0),
                       m["rubber"], COL, verts=40, bevel=mm(1.5))


# ---------------------------------------------------------------------------- entry
def build():
    C.collection(COL)
    m = _materials()
    build_frame(m)
    build_shell(m)
    build_door(m)
    build_top(m)
    build_screen(m)
    build_rear(m)
    build_feet(m)
