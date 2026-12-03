"""Kobra S1 chamber interior: walls, CoreXY gantry, toolhead, bed + Z, chamber LED, camera,
aux fan, purge chute/wiper. Collection PRINTER_INTERIOR, everything parented to KOBRA_ROOT
(toolhead parts under the empty INT_Toolhead, bed parts under INT_Bed, so they can be animated).

Dimensions in mm (converted with C.mm), measured on refs/official/s1combo_front_official_1000px.jpg
(1.125 px/mm, floor y=919) and s1_front_empty_official_1080px.png:
  X gantry rods z ~403 / ~360, toolhead ~60 W x 52 D, z ~313..420 incl. the orange cap,
  bed front band z ~146..177, carrier ~287 wide. Detail priority = what reads at 300-400 px.
"""
import math
import os
import bpy
from mathutils import Vector
from . import common as C, materials as M

COL = "PRINTER_INTERIOR"
mm = C.mm

# chamber inner box
CH_X = 176.0           # inner half width (352)
CH_Y0, CH_Y1 = -184.0, 183.0   # front (just behind frame/door) .. back wall
CH_Z0, CH_Z1 = 30.0, 456.0     # floor .. underside of top rim

# gantry
ROD_ZT, ROD_ZB = 403.0, 360.0  # X rods (upper/lower)
Y_ROD_X = 166.0
TH_X, TH_Y = 0.0, -112.0       # toolhead idle position (centre)
TH_W, TH_D, TH_H = 60.0, 52.0, 95.0
TH_Z0 = 325.0                  # bottom of the white cover (orange cap below)
BED_TOP = 172.0                # PEI surface at idle


# --------------------------------------------------------------------------- materials
def _materials():
    P, h = C.principled, C.srgb
    mats = {
        "wall": P("INT_ChamberWall", color=h("#242528"), rough=0.55, metal=0.25, spec=0.45,
                  bump="fine_texture"),
        "floor": P("INT_ChamberFloor", color=h("#1E1F21"), rough=0.6, metal=0.2, spec=0.4,
                   bump="fine_texture"),
        "shell": P("INT_ToolheadShell", color=h("#CFD2D5"), rough=0.4, spec=0.5),
        "orange": P("INT_Orange", color=h("#C42A05"), rough=0.45, spec=0.4),
        "fanhub": P("INT_FanHub", color=h("#141517"), rough=0.6),
        "blade": P("INT_FanBlade", color=h("#4A4C4F"), rough=0.55),
        "alu": P("INT_BedAlu", color=h("#C3C6C9"), rough=0.32, metal=1.0, aniso=0.3),
        "yellow": P("INT_Sticker", color=h("#E9CF1C"), rough=0.4),
        "purge": P("INT_PurgeGrey", color=h("#606367"), rough=0.45),
        "lens": P("INT_Lens", color=h("#050608"), rough=0.05, spec=0.8, coat=1.0),
        "text": P("INT_TextGrey", color=h("#4A4C50"), rough=0.5),
        "white": P("INT_PrintWhite", color=h("#E8E8E4"), rough=0.5),
        "diffuser": P("INT_LEDDiffuser", color=h("#F4EEE6"), rough=0.4, transmission=0.6,
                      emission=(1.0, 0.86, 0.72), emission_strength=0.0),
    }
    mats["belt"] = _belt_mat()
    return mats


def _belt_mat():
    """Dark brown-maroon GT2 belt with tooth ribs (2 mm pitch along local X)."""
    m = C.principled("INT_Belt", color=C.srgb("#22180F"), rough=0.7, spec=0.25)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 2 * math.pi / 0.002
    sin = nt.nodes.new("ShaderNodeMath")
    sin.operation = "SINE"
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.0004
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], mul.inputs[0])
    nt.links.new(mul.outputs[0], sin.inputs[0])
    nt.links.new(sin.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


# --------------------------------------------------------------------------- helpers
def _empty(name, loc):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.03
    C.collection(COL).objects.link(e)
    e.parent = C.root()
    e.location = mm(*loc)
    return e


def B(name, size, loc, mat, parent=None, bevel=0.6, rot=(0, 0, 0)):
    return C.box(name, mm(*size), mm(*loc), mat, COL, bevel=mm(bevel) if bevel else 0.0,
                 segs=2, parent=parent, rot=rot)


def CYL(name, r, h, loc, mat, rot=(0, 0, 0), parent=None, verts=24, r2=None):
    return C.cylinder(name, mm(r), mm(h), mm(*loc), mat, COL, verts=verts, rot=rot,
                      parent=parent, r2=None if r2 is None else mm(r2))


RX = (math.radians(90), 0, 0)     # local Z -> along Y
RY = (0, math.radians(90), 0)     # local Z -> along X


def _font():
    for p in ("/System/Library/Fonts/Supplemental/Futura.ttc",
              "/System/Library/Fonts/Avenir Next.ttc",
              "C:/Windows/Fonts/GOTHIC.TTF"):          # Windows: Century Gothic (Futura-like)
        if os.path.exists(p):
            return p
    return None


# --------------------------------------------------------------------------- chamber
def _chamber(m):
    w, f = m["wall"], m["floor"]
    d = CH_Y1 - CH_Y0
    yc = (CH_Y0 + CH_Y1) / 2
    hz = CH_Z1 - CH_Z0
    zc = (CH_Z0 + CH_Z1) / 2
    t = 3.0
    B("INT_Floor", (2 * CH_X, d, t), (0, yc, CH_Z0 - t / 2), f, bevel=0)
    B("INT_WallL", (t, d, hz), (-CH_X - t / 2, yc, zc), w, bevel=0)
    B("INT_WallR", (t, d, hz), (CH_X + t / 2, yc, zc), w, bevel=0)
    B("INT_WallBack", (2 * CH_X, t, hz), (0, CH_Y1 + t / 2, zc), w, bevel=0)
    # front ceiling strip (behind the frame's top band) that carries the LED bar
    B("INT_CeilFront", (2 * CH_X, 26, t), (0, CH_Y0 + 13, CH_Z1 + t / 2), w, bevel=0)
    # inner front lip around the door opening (dark return so nothing glows at the edges)
    B("INT_FrontLipL", (12, 6, hz), (-CH_X + 6, CH_Y0 + 3, zc), f, bevel=0)
    B("INT_FrontLipR", (12, 6, hz), (CH_X - 6, CH_Y0 + 3, zc), f, bevel=0)
    B("INT_FrontLipB", (2 * CH_X, 6, 10), (0, CH_Y0 + 3, CH_Z0 + 5), f, bevel=0)

    # rear upper shelf below the motors (the deep step seen behind the gantry)
    B("INT_RearShelf", (2 * CH_X, 44, 10), (0, CH_Y1 - 22, 330), w, bevel=1.5)
    B("INT_RearShelfLip", (2 * CH_X - 20, 3, 18), (0, CH_Y1 - 44, 322), f, bevel=0.8)
    # recessed vertical channel for the rear Z lead screw (darker inset)
    B("INT_ZChannel", (46, 2, 280), (0, CH_Y1 - 1, CH_Z0 + 150), m["floor"], bevel=0)
    # lower-left rear vent grille
    B("INT_VentPlate", (118, 2, 44), (-78, CH_Y1 - 1.2, 128), f, bevel=0.5)
    for i in range(9):
        B(f"INT_VentSlat{i}", (110, 3, 1.6), (-78, CH_Y1 - 2.5, 110 + i * 4.4), w,
          bevel=0, rot=(math.radians(-35), 0, 0))
    # side rail covers under the Y rods (black angled ledges with slots)
    for s, nm in ((-1, "L"), (1, "R")):
        B(f"INT_SideLedge{nm}", (22, CH_Y1 - CH_Y0 - 30, 6), (s * (CH_X - 11), 5, 334), w,
          bevel=1.0, rot=(0, math.radians(-25 * s), 0))
        for k in range(3):
            B(f"INT_SideSlot{nm}{k}", (1, 22, 5), (s * (CH_X - 21.5), -120 + k * 120, 330),
              m["lens"], bevel=0.4)
    # feet/tie-down blocks on the floor corners
    for sx in (-1, 1):
        for sy, yy in ((-1, CH_Y0 + 30), (1, CH_Y1 - 30)):
            B(f"INT_FloorBlock{sx}{sy}", (22, 18, 10), (sx * (CH_X - 20), yy, CH_Z0 + 5),
              m["fanhub"], bevel=1)


# --------------------------------------------------------------------------- CoreXY gantry
def _motor(name, x, y, z, m):
    B(name, (42, 42, 40), (x, y, z), m["fanhub"], bevel=1.5)
    B(name + "_Cap", (42.5, 42.5, 8), (x, y, z - 16), m["metal_dark"], bevel=1.0)
    s = -1 if y > 0 else 1
    B(name + "_Sticker", (24, 0.4, 20), (x, y + s * -21.3, z + 2), m["yellow"], bevel=0)
    CYL(name + "_Pulley", 6.5, 14, (x, y, z + 28), m["metal"])


def _belt(name, length, loc, axis, m, h=9.0):
    """Belt ribbon: length along X (or Y if axis == 'Y'), h tall, 1.4 thick."""
    rot = (0, 0, math.radians(90)) if axis == "Y" else (0, 0, 0)
    return B(name, (length, 1.4, h), loc, m["belt"], bevel=0, rot=rot)


def _gantry(m):
    yb = TH_Y + 6          # X rods pass through the toolhead carriage
    zt, zb = ROD_ZT, ROD_ZB
    zbelt1, zbelt2 = 391.0, 373.0
    # Y rods (front-back) at the top sides
    for s, nm in ((-1, "L"), (1, "R")):
        x = s * Y_ROD_X
        CYL(f"INT_YRod{nm}", 4.0, CH_Y1 - CH_Y0 - 16, (x, 0, zt), m["metal"], rot=RX)
        # rod end brackets front/back
        B(f"INT_YRodFront{nm}", (16, 12, 22), (x, CH_Y0 + 10, zt), m["fanhub"], bevel=1.5)
        # front idler block + pulley pair
        B(f"INT_Idler{nm}", (28, 26, 40), (s * (CH_X - 16), CH_Y0 + 20, 384), m["gantry"],
          bevel=2)
        for zz in (zbelt1, zbelt2):
            CYL(f"INT_IdlerPulley{nm}{int(zz)}", 6.0, 10, (s * (CH_X - 26), CH_Y0 + 24, zz),
                m["metal"], verts=20)
        # back motors (the yellow-stickered steppers seen at the rear corners)
        _motor(f"INT_Motor{nm}", s * 150, CH_Y1 - 30, 360, m)
        # belts running front-back on each side (two levels: CoreXY crossed pair)
        for k, zz in enumerate((zbelt1, zbelt2)):
            xo = s * (CH_X - 26 + (k * 5 - 2.5))
            _belt(f"INT_BeltY{nm}{k}", CH_Y1 - CH_Y0 - 60, (xo, 0, zz), "Y", m)
        # X carriage end blocks riding the Y rods (dark grey moulded)
        ex = s * 147
        B(f"INT_XEnd{nm}", (34, 46, 74), (ex, yb, (zt + zb) / 2 + 4), m["gantry"], bevel=3)
        B(f"INT_XEndBoss{nm}", (22, 36, 18), (s * (Y_ROD_X - 2), yb, zt), m["gantry"], bevel=3)
        B(f"INT_XEndRib{nm}", (6, 30, 50), (ex - s * 12, yb - 22, (zt + zb) / 2), m["gantry"],
          bevel=1.5)
        for zz in (zbelt1, zbelt2):
            CYL(f"INT_XEndPulley{nm}{int(zz)}", 6.0, 10, (ex + s * 4, yb + 8, zz), m["metal"],
                verts=20)
    # X rods + belts across the gantry
    L = 2 * 147 - 20
    CYL("INT_XRodTop", 4.0, L, (0, yb, zt), m["metal"], rot=RY)
    CYL("INT_XRodBot", 4.0, L, (0, yb, zb), m["metal"], rot=RY)
    _belt("INT_BeltX1", L, (0, yb + 4, zbelt1), "X", m)
    _belt("INT_BeltX2", L, (0, yb + 4, zbelt2), "X", m)
    _belt("INT_BeltX1b", L, (0, yb + 16, zbelt1), "X", m)
    _belt("INT_BeltX2b", L, (0, yb + 16, zbelt2), "X", m)


# --------------------------------------------------------------------------- toolhead
def _toolhead(m):
    th = _empty("INT_Toolhead", (TH_X, TH_Y, TH_Z0))
    face_y = -TH_D / 2
    # main cover: front silhouette is a rounded rectangle (soft top/bottom corners)
    cover = C.rounded_rect_prism("INT_THCover", mm(TH_W), mm(TH_H), mm(TH_D), mm(9),
                                 loc=mm(0, 0, TH_H / 2), mat=m["shell"], col=COL, segs=6,
                                 axis="Y", bevel=mm(2.5), parent=th)
    # fan recess (boolean) on the face
    fz = 62.0
    cut = C.cylinder("INT_THFanCut", mm(18.5), mm(16), mm(0, face_y, fz), None, COL, verts=48,
                     rot=RX, parent=th)
    C.boolean(cover, cut)
    # bezel ring, dark well, white blower blades, dark hub
    C.tube("INT_THFanRing", mm(19.6), mm(18.2), mm(1.4), mm(0, face_y - 0.1, fz), m["shell"],
           COL, verts=48, rot=RX, parent=th)
    CYL("INT_THFanWell", 18.4, 2, (0, face_y + 7, fz), m["fanhub"], rot=RX, parent=th, verts=40)
    n = 30
    for i in range(n):
        a = 2 * math.pi * i / n
        r = 15.0
        x, z = r * math.cos(a), fz + r * math.sin(a)
        B(f"INT_THBlade{i:02d}", (0.9, 6, 5.5), (x, face_y + 3.5, z), m["blade"], parent=th,
          bevel=0, rot=(0, math.pi / 2 - (a + math.radians(35)), 0))
    CYL("INT_THFanHub", 11.0, 6, (0, face_y + 2.5, fz), m["fanhub"], rot=RX, parent=th, verts=40)
    CYL("INT_THFanHubDot", 1.0, 1, (0, face_y - 0.6, fz), m["text"], rot=RX, parent=th)
    # ANYCUBIC wordmark
    C.text_obj("INT_THLogo", "ANYCUBIC", mm(7.0), mm(0, face_y - 0.15, 20), mat=m["text"],
               col=COL, font_path=_font(), parent=th)
    # orange bottom cap (slightly inset), nozzle tip below
    C.rounded_rect_prism("INT_THCap", mm(TH_W - 2), mm(12), mm(TH_D - 2), mm(4),
                         loc=mm(0, 0.5, -6), mat=m["orange"], col=COL, segs=4, axis="Y",
                         bevel=mm(1.5), parent=th)
    B("INT_THCapFoot", (TH_W - 12, TH_D - 10, 4), (0, 1, -13), m["orange"], parent=th, bevel=1)
    CYL("INT_THNozzle", 3.2, 6, (0, 2, -17), m["metal_brass"], parent=th, r2=1.2)
    # back carriage plate the rods/belts run into
    B("INT_THCarriage", (TH_W - 6, 26, 70), (0, TH_D / 2 + 10, 50), m["gantry"], parent=th,
      bevel=2)
    # top: PTFE + cable fitting
    CYL("INT_THTopFitting", 5.0, 10, (6, 8, TH_H + 4), m["fanhub"], parent=th)
    return th


def _cable_chain(m):
    """Black drag chain arcing over the gantry from the rear-left anchor to the toolhead top,
    with the PTFE feed tube riding alongside (overhead ref s1_top_chamber_overhead)."""
    z = 440.0
    pts = [(-150, 160, z), (-150, 80, z + 2), (-130, -10, z + 3), (-85, -75, z + 2),
           (-35, -100, z), (TH_X + 6, TH_Y + 6, TH_Z0 + TH_H + 8)]
    chain = _rect_curve("INT_CableChain", [mm(*p) for p in pts], mm(9), mm(6), m["chain"])
    ptfe_pts = [(-140, 175, z + 8), (-158, 80, z + 10), (-140, -12, z + 10), (-92, -84, z + 9),
                (-40, -110, z + 7), (TH_X + 6, TH_Y + 8, TH_Z0 + TH_H + 10)]
    C.curve_tube("INT_PTFEFeed", [mm(*p) for p in ptfe_pts], mm(2.0), M.get("PTFE"), col=COL)
    B("INT_ChainAnchor", (24, 24, 14), (-150, 165, z), m["fanhub"], bevel=1.5)
    return chain


def _rect_curve(name, points, w, h, mat):
    prof = bpy.data.curves.new(name + "_Prof", "CURVE")
    sp = prof.splines.new("POLY")
    sp.points.add(3)
    for p, (x, y) in zip(sp.points, ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2),
                                     (-w / 2, h / 2))):
        p.co = (x, y, 0, 1)
    sp.use_cyclic_u = True
    po = bpy.data.objects.new(name + "_Prof", prof)
    C.collection(COL).objects.link(po)
    po.parent = C.root()
    po.hide_render = po.hide_viewport = True
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 24
    cu.bevel_mode = "OBJECT"
    cu.bevel_object = po
    cu.use_fill_caps = True
    cu.twist_mode = "Z_UP"
    s = cu.splines.new("BEZIER")
    s.bezier_points.add(len(points) - 1)
    for bp, p in zip(s.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, cu)
    C.collection(COL).objects.link(ob)
    ob.parent = C.root()
    cu.materials.append(mat)
    return ob


# --------------------------------------------------------------------------- bed + Z
def _bed(m):
    bed = _empty("INT_Bed", (0, 8, BED_TOP))
    # PEI sheet (textured black), aluminium heated bed with a bright front edge, black carrier
    B("INT_PEI", (257, 257, 1.2), (0, 0, -0.6), M.get("PEI_Plate"), parent=bed, bevel=1.5)
    B("INT_PEILine", (1.0, 230, 0.1), (-118, 0, 0.05), m["white"], parent=bed, bevel=0)
    B("INT_PEILabel", (70, 7, 0.1), (75, -123, 0.05), m["white"], parent=bed, bevel=0)
    B("INT_BedAlu", (262, 266, 7), (0, 2, -4.8), m["alu"], parent=bed, bevel=1.2)
    B("INT_BedCarrier", (250, 250, 14), (0, 4, -15.5), m["fanhub"], parent=bed, bevel=2)
    # side arms out to the Z carriages + carriages
    for s, nm in ((-1, "L"), (1, "R")):
        B(f"INT_BedArm{nm}", (34, 60, 12), (s * 145, -95, -14), m["fanhub"], parent=bed, bevel=2)
        B(f"INT_ZCarriage{nm}", (26, 46, 40), (s * 162, -110, -16), m["gantry"], parent=bed,
          bevel=2.5)
    B("INT_BedArmRear", (60, 40, 12), (0, 140, -14), m["fanhub"], parent=bed, bevel=2)
    B("INT_ZCarriageRear", (44, 22, 34), (0, 160, -16), m["gantry"], parent=bed, bevel=2.5)
    # fixed Z hardware (rods + lead screws), floor to the gantry
    zh = 350.0 - CH_Z0
    zc = CH_Z0 + zh / 2
    for s, nm in ((-1, "L"), (1, "R")):
        x = s * 163
        CYL(f"INT_ZRod{nm}", 4.0, zh, (x, -134, zc), m["metal"])
        CYL(f"INT_ZScrew{nm}", 4.0, zh, (x, -96, zc), m["screw"])
        B(f"INT_ZFoot{nm}", (30, 70, 16), (x, -115, CH_Z0 + 8), m["gantry"], bevel=2)
        B(f"INT_ZTop{nm}", (26, 60, 12), (x, -115, 345), m["gantry"], bevel=2)
    CYL("INT_ZScrewRear", 4.0, zh, (0, CH_Y1 - 12, zc), m["screw"])
    B("INT_ZFootRear", (40, 22, 14), (0, CH_Y1 - 12, CH_Z0 + 7), m["gantry"], bevel=2)
    return bed


def _screw_mat():
    """Lead screw: polished steel with a helical thread suggestion (bump bands along Z)."""
    m = C.principled("INT_LeadScrew", color=C.srgb("#B9BCBE"), rough=0.25, metal=1.0)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 300.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.0006
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


# --------------------------------------------------------------------------- accessories
def _back_details(m):
    # purge chute: light grey box hanging below the rear shelf, left of centre
    px, py = -72.0, CH_Y1 - 30
    B("INT_PurgeChute", (34, 30, 64), (px, py, 290), m["purge"], bevel=4)
    B("INT_PurgeMouth", (24, 18, 4), (px, py - 1, 323), m["fanhub"], bevel=1)
    B("INT_PurgeBracket", (40, 8, 14), (px, py - 14, 330), m["purge"], bevel=1.5)
    # wiper/brush pad on the shelf (black rounded block)
    C.rounded_rect_prism("INT_WiperPad", mm(62), mm(26), mm(9), mm(6),
                         loc=mm(20, CH_Y1 - 24, 339.5), mat=m["fanhub"], col=COL, segs=5,
                         bevel=mm(1.5))
    # two small hooks/clips under the shelf
    for i, x in enumerate((-38, -26)):
        B(f"INT_Hook{i}", (6, 6, 12), (x, CH_Y1 - 42, 318), m["fanhub"], bevel=1.5)


def _aux_fan(m):
    """Chamber auxiliary blower on the RIGHT wall (refs: game2gether front, lesimprimantes
    'ventilateur auxiliaire capot droit'), a tall rounded duct housing."""
    x = CH_X - 16
    C.rounded_rect_prism("INT_AuxFan", mm(150), mm(110), mm(30), mm(30),
                         loc=mm(x, 40, 230), mat=m["gantry"], col=COL, segs=8, axis="X",
                         bevel=mm(4))
    for i in range(6):
        B(f"INT_AuxFanSlot{i}", (2, 70, 3), (x - 15.5, 40, 190 + i * 9), m["fanhub"], bevel=0.5)


def _camera(m):
    """Chamber camera: small dark housing at the upper left front, looking back/right."""
    x, y, z = -CH_X + 22, CH_Y0 + 30, 425.0
    cam = B("INT_Camera", (36, 26, 22), (x, y, z), m["gantry"], bevel=4,
            rot=(math.radians(-12), 0, math.radians(-35)))
    B("INT_CameraMount", (10, 30, 6), (-CH_X + 5, y, z - 4), m["gantry"], bevel=1.5)
    d = Vector((math.sin(math.radians(35)), math.cos(math.radians(35)), -0.2)).normalized()
    p = Vector((x, y, z)) + d * 13.5
    lens = CYL("INT_CameraLens", 7.0, 3, tuple(p), m["lens"], verts=32)
    lens.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return cam


def _chamber_light(m):
    """LED bar under the top front edge (ChamberLED) + diffuser, and a soft fill area light
    tagged chamber_light_fill so materials.set_chamber_light() toggles it."""
    z = CH_Z1 - 6
    y = CH_Y0 + 14
    B("INT_LEDHousing", (300, 14, 8), (0, y, z + 1), m["fanhub"], bevel=1.5)
    B("INT_LEDBar", (288, 8, 1.2), (0, y, z - 3.2), M.get("ChamberLED"), bevel=0)
    # main fill = the LED bar's light; the low fill stands in for the bounce off the light
    # walls/door so the bed plane reads through the smoke (real chamber bed is clearly lit)
    main = _fill("INT_ChamberFill", (0, y + 18, z - 12), (280, 40), 8.0, 28, 120)
    _fill("INT_ChamberFillLow", (0, CH_Y0 + 12, 240), (260, 30), 4.0, 68, 70)
    return main


def _fill(name, loc, size, energy, tilt_deg, spread_deg):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = mm(size[0]), mm(size[1])
    ld.energy = energy
    ld.color = (1.0, 0.91, 0.82)            # ~4500 K
    ld.spread = math.radians(spread_deg)
    ob = bpy.data.objects.new(name, ld)
    C.collection(COL).objects.link(ob)
    ob.parent = C.root()
    ob.location = mm(*loc)
    ob.rotation_euler = (math.radians(tilt_deg), 0, 0)   # aim down and toward the back
    ob["chamber_light_fill"] = True
    ob.visible_camera = False
    ob.visible_glossy = False
    return ob


# --------------------------------------------------------------------------- build
def build():
    C.collection(COL)
    m = _materials()
    m["metal"] = M.get("Metal_Rod")
    m["metal_dark"] = M.get("Metal_Dark")
    m["gantry"] = C.principled("INT_GantryGrey", color=C.srgb("#3A3C40"), rough=0.5, spec=0.45,
                               bump="fine_texture")
    m["chain"] = C.principled("INT_Chain", color=C.srgb("#131416"), rough=0.55, spec=0.4)
    m["metal_brass"] = C.principled("INT_Brass", color=C.srgb("#C9A15A"), rough=0.3, metal=1.0)
    m["screw"] = _screw_mat()
    _chamber(m)
    _gantry(m)
    _toolhead(m)
    _cable_chain(m)
    _bed(m)
    _back_details(m)
    _aux_fan(m)
    _camera(m)
    _chamber_light(m)
    n = len(C.collection(COL).objects)
    print(f"[interior] built {n} objects")
