"""Look-dev layer (Windows/Blender 5.3 pass, 2026-12-02).

Applied by build_kobra.py AFTER the modelling modules and the rig, so materials and the studio can be
tuned in one place without touching geometry code.  Every change here is a product-photography
decision; the reasons are in the docstrings and in model3d/README.md ("Look v2").
"""
import math
import bpy
from mathutils import Vector
from . import common as C

LOOK = {
    # studio reflection card ("sheen card"): glossy-only gradient softbox in front of the product
    "card_strength": 1.7,
    "card_w": 3.2, "card_h": 0.42, "card_y": -0.78, "card_tilt": 12.0,
    # floor: darker, softer reflection that dies off quickly
    "floor_rough": 0.3,
    "floor_spec": 0.16,
    # floor pool: ellipse semi-axes (m, sideways / toward camera) where it reaches black; fade starts at r0
    "floor_ax": 0.29, "floor_ay": 0.48, "floor_r0": 0.5,
}


# ----------------------------------------------------------------------------- node helpers
def _bsdf(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def _clear_bump(m):
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.type in ("BUMP", "TEX_NOISE", "TEX_COORD", "TANGENT")]:
        nt.nodes.remove(n)


def grain(m, scale=1600.0, strength=0.06, distance=0.0004, rough=None, rough_var=0.0, stretch=None):
    """Micro surface texture: bead-blast / anodised / moulded grain as a bump, plus an optional subtle
    roughness variation (real satin metal is never perfectly uniform).  stretch=(sx,sy,sz) elongates
    the noise for a brushed look (scale divided per axis)."""
    if m is None:
        return
    b = _bsdf(m)
    if b is None:
        return
    nt = m.node_tree
    _clear_bump(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vec = tc.outputs["Object"]
    if stretch:
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        nt.links.new(vec, mp.inputs["Vector"])
        vec = mp.outputs["Vector"]
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 3.0
    nz.inputs["Roughness"].default_value = 0.6
    nt.links.new(vec, nz.inputs["Vector"])
    bn = nt.nodes.new("ShaderNodeBump")
    bn.inputs["Strength"].default_value = strength
    bn.inputs["Distance"].default_value = distance
    nt.links.new(nz.outputs["Fac"], bn.inputs["Height"])
    nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    if rough is not None:
        if rough_var > 0:
            nz2 = nt.nodes.new("ShaderNodeTexNoise")
            nz2.inputs["Scale"].default_value = 14.0
            nz2.inputs["Detail"].default_value = 2.0
            nt.links.new(tc.outputs["Object"], nz2.inputs["Vector"])
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["To Min"].default_value = rough - rough_var
            mr.inputs["To Max"].default_value = rough + rough_var
            nt.links.new(nz2.outputs["Fac"], mr.inputs["Value"])
            nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
        else:
            b.inputs["Roughness"].default_value = rough


def set_p(m, **kw):
    b = _bsdf(m) if m else None
    if b is None:
        return
    names = {"color": "Base Color", "rough": "Roughness", "metal": "Metallic", "spec": "Specular IOR Level",
             "coat": "Coat Weight", "coat_rough": "Coat Roughness", "aniso": "Anisotropic",
             "aniso_rot": "Anisotropic Rotation", "sheen": "Sheen Weight", "sheen_rough": "Sheen Roughness"}
    for k, v in kw.items():
        sock = b.inputs[names[k]]
        sock.default_value = (*v, 1) if k == "color" else v


M = bpy.data.materials.get


# ----------------------------------------------------------------------------- materials
def materials():
    h = C.srgb
    # Front ring: anodised, bead-blasted aluminium. Satin, lighter than the sides, soft wide highlights
    # with a fine grain (no mirror look, no CG-smooth gradients).
    m = M("S1_FrameSilver")
    set_p(m, color=h("#A9ACB1"), metal=1.0, aniso=0.0)
    grain(m, scale=2200.0, strength=0.05, distance=0.00025, rough=0.34, rough_var=0.03)
    # Side/back panels: medium "space grey" anodised/painted metal, satin with a slight grain.
    m = M("S1_Charcoal")
    set_p(m, color=h("#5C5F64"), metal=0.75)
    grain(m, scale=1800.0, strength=0.06, distance=0.0003, rough=0.40, rough_var=0.035)
    # ACE Pro shell: graphite moulded plastic with a light metallic paint; fine moulded texture.
    m = M("ACE_Body")
    set_p(m, color=h("#3D3F43"), metal=0.3)
    grain(m, scale=2400.0, strength=0.08, distance=0.0003, rough=0.42, rough_var=0.03)
    # ACE tray bar / latch: bright satin aluminium (official: silver pill + strip)
    m = M("ACE_TraySilver")
    set_p(m, color=h("#CDD0D4"), metal=1.0, aniso=0.3)
    grain(m, scale=900.0, strength=0.04, distance=0.0002, rough=0.26, stretch=(0.05, 1.0, 1.0))
    # ACE latch (2026-12-02, vs acepro_front_loaded_official): the real pill is silver-PAINTED satin plastic.
    # It reads light in any room; on the tray bar's metal-1 shader it mirrored the black studio and went dark.
    # Own material, so the tray bar stays aluminium; the groove is the photo's mid grey, not black metal.
    lm = M("ACE_LatchSilver") or C.principled("ACE_LatchSilver", color=h("#C2C5C9"), rough=0.32, metal=0.25,
                                               coat=0.25, coat_rough=0.12)
    grain(lm, scale=2400.0, strength=0.03, distance=0.0002, rough=0.32)
    for n in ("ACE_Latch", "ACE_LatchKnob"):
        ob = bpy.data.objects.get(n)
        if ob is not None and ob.data.materials:
            ob.data.materials[0] = lm
    set_p(M("ACE_LatchGroove"), color=h("#7E838A"), metal=0.2, rough=0.42)
    # screen rim + hinge knob: same anodised family as the ring
    for n, c, r in (("S1_ScreenRim", "#A3A6AB", 0.30), ("S1_Knob", "#C9CCCF", 0.22)):
        m = M(n)
        set_p(m, color=h(c), metal=1.0)
        grain(m, scale=1800.0, strength=0.04, distance=0.0002, rough=r)
    # Door handle / top tab: light satin plastic (real: matte off-white pill)
    set_p(M("S1_Handle"), color=h("#D2D4D6"), rough=0.38, coat=0.15)
    # Toolhead cover: light grey matte plastic (it was clipping to flat white under the chamber LED)
    m = M("INT_ToolheadShell")
    set_p(m, color=h("#BFC2C6"), rough=0.45)
    grain(m, scale=2600.0, strength=0.05, distance=0.0002)
    # textured PEI plate: dark with a visible powder texture catching the chamber light
    m = M("PEI_Plate")
    set_p(m, color=h("#26272A"), spec=0.45)
    grain(m, scale=900.0, strength=0.35, distance=0.0006, rough=0.55, rough_var=0.05)
    filament()


def printer_surface_detail():
    """Keep the powder-coated bed and printed toolhead badge visible through the door."""
    plate = M("PEI_Plate")
    grain(plate, scale=1250, strength=0.42, distance=0.00055, rough=0.59, rough_var=0.04)
    nt = plate.node_tree
    coords = next(n for n in nt.nodes if n.type == "TEX_COORD")
    # The individual granules are sub-pixel on the panel. Their aggregate reflectance is
    # visible at a coarser scale and the finer bump still shows up in the 4K masters.
    flecks = nt.nodes.new("ShaderNodeTexNoise")
    flecks.inputs["Scale"].default_value = 285
    flecks.inputs["Detail"].default_value = 1
    nt.links.new(coords.outputs["Object"], flecks.inputs["Vector"])
    tint = nt.nodes.new("ShaderNodeValToRGB")
    tint.label = "PEI powder coat"
    ramp = tint.color_ramp
    ramp.elements[0].position = 0.25
    ramp.elements[0].color = (*C.srgb("#17181A"), 1)
    ramp.elements[1].position = 0.75
    ramp.elements[1].color = (*C.srgb("#3C3D40"), 1)
    nt.links.new(flecks.outputs["Fac"], tint.inputs["Fac"])
    nt.links.new(tint.outputs["Color"], _bsdf(plate).inputs["Base Color"])

    logo = bpy.data.objects.get("INT_THLogo")
    if logo is not None:
        logo.data.size = 0.0088
        logo.data.offset = 0.00017
        ink = M("INT_BadgeInk") or C.principled("INT_BadgeInk", color=C.srgb("#33363A"), rough=0.65, spec=0.18)
        logo.data.materials[0] = ink


def filament():
    """Wound filament: glossy strands. Anisotropic highlight with the tangent running AROUND the spool
    axis (X) gives the characteristic band of light across the winding; coat for the PETG/PLA sheen.
    Base colour stays as set (the device renderer drives albedo for the tint masks)."""
    for s in (1, 2, 3, 4):
        m = M(f"Filament_S{s}")
        if m is None:
            continue
        b = _bsdf(m)
        nt = m.node_tree
        for n in [n for n in nt.nodes if n.type == "TANGENT"]:
            nt.nodes.remove(n)
        tg = nt.nodes.new("ShaderNodeTangent")
        tg.direction_type = "RADIAL"
        tg.axis = "X"
        nt.links.new(tg.outputs["Tangent"], b.inputs["Tangent"])
        set_p(m, rough=0.22, aniso=0.8, spec=0.55, coat=0.25, coat_rough=0.12)


# ----------------------------------------------------------------------------- studio
def sheen_card():
    """Product-shot reflection card: a large gradient softbox in front of and below the camera, seen
    ONLY by glossy rays.  Vertical glass/metal faces (door, ACE lid, ring) reflect it as a soft graded
    sheen across their upper part, so the smoked door reads as glass instead of a black hole, and the
    satin metal gets a long, smooth highlight.  The camera never sees the card."""
    name = "SheenCard"
    ob = bpy.data.objects.get(name)
    if ob is None:
        import bmesh
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        for v in bm.verts:   # normalise to a 1 x 1 m plane centred on the origin
            v.co.x = (v.co.x - min(xs)) / (max(xs) - min(xs)) - 0.5
            v.co.y = (v.co.y - min(ys)) / (max(ys) - min(ys)) - 0.5
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.x + 0.5, lp.vert.co.y + 0.5)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        C.collection("RIG").objects.link(ob)
    # Low, wide card close in front of the printer: the camera looks DOWN at the door, so reflected rays
    # head down towards the floor; a card further away is hidden behind the floor.  3.2 m x 0.42 m,
    # 0.55 m in front of the door, bottom at the floor.  Reflected rays from the floor itself never
    # reach it (they travel away from the camera), so the floor stays black.
    ob.scale = (LOOK["card_w"], LOOK["card_h"], 1.0)
    ob.location = (0.0, LOOK["card_y"], LOOK["card_h"] / 2 + 0.01)
    ob.rotation_euler = (math.radians(-(90 - LOOK["card_tilt"])), 0, 0)   # faces +Y (printer), leans back
    m = bpy.data.materials.get("SheenCardMat") or bpy.data.materials.new("SheenCardMat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    # gradient softbox: brightest along its top edge (reflected high on the door), fading smoothly to
    # nothing at the bottom; soft falloff left/right.  Local +Y of the plane points DOWN after the
    # rotation, so v = 0 is the top edge.
    gy = nt.nodes.new("ShaderNodeMath")
    gy.operation = "SUBTRACT"
    gy.inputs[0].default_value = 1.0
    rv = nt.nodes.new("ShaderNodeMapRange")
    rv.interpolation_type = "SMOOTHERSTEP"
    rv.inputs["From Min"].default_value = 0.0
    rv.inputs["From Max"].default_value = 0.9
    gx = nt.nodes.new("ShaderNodeMath")
    gx.operation = "PINGPONG"
    gx.inputs[1].default_value = 0.5
    rh = nt.nodes.new("ShaderNodeMapRange")
    rh.interpolation_type = "SMOOTHSTEP"
    rh.inputs["From Min"].default_value = 0.0
    rh.inputs["From Max"].default_value = 0.35
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    st = nt.nodes.new("ShaderNodeMath")
    st.operation = "MULTIPLY"
    st.inputs[1].default_value = LOOK["card_strength"]
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Y"], gy.inputs[1])
    nt.links.new(gy.outputs["Value"], rv.inputs["Value"])
    nt.links.new(sep.outputs["X"], gx.inputs[0])
    nt.links.new(gx.outputs["Value"], rh.inputs["Value"])
    nt.links.new(rv.outputs["Result"], mul.inputs[0])
    nt.links.new(rh.outputs["Result"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], st.inputs[0])
    nt.links.new(st.outputs["Value"], em.inputs["Strength"])
    em.inputs["Color"].default_value = (0.96, 0.98, 1.0, 1)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    ob.visible_camera = False
    ob.visible_diffuse = False
    ob.visible_glossy = True
    ob.visible_transmission = False
    ob.visible_volume_scatter = False
    ob.visible_shadow = False
    ob.parent = None   # fixed to the studio, the model turns under it
    return ob


def floor():
    m = M("FloorMat")
    if m is None:
        return
    b = _bsdf(m)
    b.inputs["Roughness"].default_value = LOOK["floor_rough"]
    b.inputs["Specular IOR Level"].default_value = LOOK["floor_spec"]
    # Elliptical pool instead of rig.py's round 0.2..0.5 m falloff: the frame edge sits at |x| ~0.27-0.32 m,
    # and the round pool let the floor's horizon reflection reach the frame sides at ~16/255, which reads as a
    # box edge on the pure-black panel.  Sideways it is now black by |x| = ax; to the front it reaches ay.
    nt = m.node_tree
    mr = next((n for n in nt.nodes if n.type == "MAP_RANGE"), None)
    vl = next((n for n in nt.nodes if n.type == "VECT_MATH" and n.operation == "LENGTH"), None)
    tc = next((n for n in nt.nodes if n.type == "TEX_COORD"), None)
    if not (mr and vl and tc):
        return
    sc = nt.nodes.get("LookFloorScale") or nt.nodes.new("ShaderNodeVectorMath")
    sc.name = "LookFloorScale"
    sc.operation = "MULTIPLY"
    sc.inputs[1].default_value = (1.0 / LOOK["floor_ax"], 1.0 / LOOK["floor_ay"], 0.0)
    nt.links.new(tc.outputs["Object"], sc.inputs[0])
    nt.links.new(sc.outputs["Vector"], vl.inputs[0])
    mr.inputs["From Min"].default_value = LOOK["floor_r0"]
    mr.inputs["From Max"].default_value = 1.0


def chamber():
    """Chamber LED fills: keep the toolhead below clipping, let the bed/walls read."""
    for n, e in (("INT_ChamberFill", 5.5), ("INT_ChamberFillLow", 3.5)):
        L = bpy.data.objects.get(n)
        if L and L.type == "LIGHT":
            L.data.energy = e


def apply():
    materials()
    floor()
    chamber()
    sheen_card()
    print("[look] applied")
