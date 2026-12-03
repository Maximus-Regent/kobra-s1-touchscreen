"""Shared scene conventions, materials and geometry helpers for the Kobra S1 Combo model.

SCENE CONVENTION (all modules must follow):
- Units: metres, 1 BU = 1 m. Model dimensions are written in millimetres and converted with mm().
- Origin: centre of the printer's footprint, on the floor (z = 0 is the bottom of the feet).
- Axes: +X = printer's right (as seen from the front), -Y = FRONT (door side), +Y = back, +Z = up.
- Every object is parented (directly or indirectly) to the empty "KOBRA_ROOT"; the turntable rotates that empty.
- Collections: PRINTER_BODY, PRINTER_INTERIOR, ACE_PRO, SPOOLS, PTFE, RIG.
- Spools: every filament-coloured object gets the custom property "slot" = 1..4 and material "Filament_S<n>".
- Light-emitting chamber LED objects use material "ChamberLED" (strength driven by scene["chamber_light"]).
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

MM = 0.001


def mm(*v):
    if len(v) == 1:
        return v[0] * MM
    return tuple(x * MM for x in v)


# --------------------------------------------------------------------------- collections
def collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def root():
    r = bpy.data.objects.get("KOBRA_ROOT")
    if r is None:
        r = bpy.data.objects.new("KOBRA_ROOT", None)
        r.empty_display_size = 0.2
        collection("RIG").objects.link(r)
    return r


def link(obj, col_name, parent=None):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection(col_name).objects.link(obj)
    obj.parent = parent if parent is not None else root()
    return obj


# --------------------------------------------------------------------------- materials
def _mat(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    return m


def principled(name, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, spec=0.5, coat=0.0,
               coat_rough=0.05, transmission=0.0, ior=1.45, alpha=1.0, emission=None,
               emission_strength=0.0, aniso=0.0, bump=None, bump_scale=0.0005):
    """Principled BSDF material. color is linear RGB (use srgb() for hex)."""
    m = _mat(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["IOR"].default_value = ior
    b.inputs["Alpha"].default_value = alpha
    b.inputs["Anisotropic"].default_value = aniso
    if emission is not None:
        b.inputs["Emission Color"].default_value = (*emission, 1)
        b.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    if bump == "fine_texture":
        # micro texture typical of moulded/powder-coated surfaces
        tc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 2500.0
        noise.inputs["Detail"].default_value = 2.0
        bn = nt.nodes.new("ShaderNodeBump")
        bn.inputs["Strength"].default_value = 0.08
        bn.inputs["Distance"].default_value = bump_scale
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bn.inputs["Height"])
        nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    return m


def srgb(hexstr):
    """'#9EA6B4' -> linear RGB tuple."""
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def glass(name, tint=(0.02, 0.02, 0.022), rough=0.0, ior=1.5, density=1.0, total_T=None, haze=0.0):
    """Smoked panel as THIN glass: Transparent BSDF (straight-through, so shadow rays and light reach
    the inside) mixed with a Fresnel gloss. Panels are closed solids with 2 faces, so the per-face
    transmission is sqrt(total_T). `tint` (linear RGB) sets the hue; total_T (0..1) the darkness.
    If total_T is None the luminance of tint is used as total_T."""
    import math as _m
    lum = 0.2126 * tint[0] + 0.7152 * tint[1] + 0.0722 * tint[2]
    T = lum if total_T is None else total_T
    per = _m.sqrt(max(T, 1e-4))
    k = per / max(lum, 1e-4)
    col = tuple(min(1.0, c * k) for c in tint)
    m = _mat(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*col, 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = rough
    gl.inputs["Color"].default_value = (1, 1, 1, 1)
    fr = nt.nodes.new("ShaderNodeFresnel")
    # Thin glass never refracts, so the inner face must NOT see total internal reflection: Cycles
    # inverts eta on back faces, so feed 1/ior there (net: same reflectance on both faces).
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    ma = nt.nodes.new("ShaderNodeMath")
    ma.operation = "MULTIPLY_ADD"
    ma.inputs[1].default_value = 1.0 / ior - ior
    ma.inputs[2].default_value = ior
    nt.links.new(geo.outputs["Backfacing"], ma.inputs[0])
    nt.links.new(ma.outputs["Value"], fr.inputs["IOR"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs["Fac"], mix.inputs["Fac"])
    if haze > 0:
        # a little diffuse body/surface scatter so the panel has presence against a black studio
        df = nt.nodes.new("ShaderNodeBsdfDiffuse")
        df.inputs["Color"].default_value = (*tint, 1)
        hm = nt.nodes.new("ShaderNodeMixShader")
        hm.inputs["Fac"].default_value = haze
        nt.links.new(tr.outputs["BSDF"], hm.inputs[1])
        nt.links.new(df.outputs["BSDF"], hm.inputs[2])
        nt.links.new(hm.outputs["Shader"], mix.inputs[1])
    else:
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(gl.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def emission_mat(name, color=(1, 1, 1), strength=5.0):
    m = _mat(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


def image_mat(name, image_path, rough=0.3, emission_strength=0.0):
    """Material using an image texture (e.g. the touchscreen UI)."""
    m = _mat(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path, check_existing=True)
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    if emission_strength:
        nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emission_strength
    b.inputs["Roughness"].default_value = rough
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def assign(obj, mat):
    if obj.data is None:
        return obj
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


# --------------------------------------------------------------------------- geometry helpers
def _new_mesh_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(name, size, loc=(0, 0, 0), mat=None, col="PRINTER_BODY", bevel=0.0, segs=3,
        parent=None, rot=(0, 0, 0), smooth=True):
    """Axis-aligned box. size/loc in metres (use mm()). loc = centre. Bevel in metres."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = _new_mesh_obj(name, bm)
    ob.location = loc
    ob.rotation_euler = rot
    if bevel > 0:
        bv = ob.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel
        bv.segments = segs
        bv.limit_method = "ANGLE"
        bv.harden_normals = False
    if smooth:
        shade_smooth(ob)
    if mat:
        assign(ob, mat)
    link(ob, col, parent)
    return ob


def rounded_rect_prism(name, w, d, h, r, loc=(0, 0, 0), mat=None, col="PRINTER_BODY",
                       segs=8, bevel=0.0, parent=None, axis="Z", rot=(0, 0, 0)):
    """Prism whose cross-section (w x d) is a rounded rectangle with corner radius r,
    extruded h along the axis. Useful for panels with rounded corners, screen bezels, ACE shell."""
    bm = bmesh.new()
    pts = []
    r = min(r, w / 2 - 1e-6, d / 2 - 1e-6)
    corners = [(w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90),
               (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)]
    for cx, cy, a0 in corners:
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    bot = [bm.verts.new((x, y, -h / 2)) for x, y in pts]
    top = [bm.verts.new((x, y, h / 2)) for x, y in pts]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    ob = _new_mesh_obj(name, bm)
    if axis == "Y":
        ob.rotation_euler = (math.radians(90), 0, 0)
    elif axis == "X":
        ob.rotation_euler = (0, math.radians(90), 0)
    if rot != (0, 0, 0):
        ob.rotation_euler = rot
    ob.location = loc
    if bevel > 0:
        bv = ob.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel
        bv.segments = 3
        bv.limit_method = "ANGLE"
    shade_smooth(ob)
    if mat:
        assign(ob, mat)
    link(ob, col, parent)
    return ob


def cylinder(name, r, h, loc=(0, 0, 0), mat=None, col="PRINTER_BODY", verts=48,
             rot=(0, 0, 0), bevel=0.0, parent=None, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                          radius1=r, radius2=r if r2 is None else r2, depth=h)
    ob = _new_mesh_obj(name, bm)
    ob.location = loc
    ob.rotation_euler = rot
    if bevel > 0:
        bv = ob.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel
        bv.segments = 3
        bv.limit_method = "ANGLE"
    shade_smooth(ob)
    if mat:
        assign(ob, mat)
    link(ob, col, parent)
    return ob


def tube(name, r_out, r_in, h, loc=(0, 0, 0), mat=None, col="PRINTER_BODY", verts=64,
         rot=(0, 0, 0), parent=None):
    """Hollow cylinder (ring) along local Z."""
    bm = bmesh.new()
    outer = []
    inner = []
    for z in (-h / 2, h / 2):
        outer.append([bm.verts.new((r_out * math.cos(2 * math.pi * i / verts),
                                    r_out * math.sin(2 * math.pi * i / verts), z)) for i in range(verts)])
        inner.append([bm.verts.new((r_in * math.cos(2 * math.pi * i / verts),
                                    r_in * math.sin(2 * math.pi * i / verts), z)) for i in range(verts)])
    for i in range(verts):
        j = (i + 1) % verts
        bm.faces.new((outer[0][i], outer[0][j], outer[1][j], outer[1][i]))
        bm.faces.new((inner[0][j], inner[0][i], inner[1][i], inner[1][j]))
        bm.faces.new((outer[1][i], outer[1][j], inner[1][j], inner[1][i]))
        bm.faces.new((outer[0][j], outer[0][i], inner[0][i], inner[0][j]))
    ob = _new_mesh_obj(name, bm)
    ob.location = loc
    ob.rotation_euler = rot
    shade_smooth(ob)
    if mat:
        assign(ob, mat)
    link(ob, col, parent)
    return ob


def curve_tube(name, points, radius, mat=None, col="PTFE", parent=None, resolution=24,
               bevel_res=6):
    """Smooth tube along a list of 3D points (metres): PTFE tubes, cables."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = resolution
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        cu.materials.append(mat)
    link(ob, col, parent)
    return ob


def boolean(target, cutter, op="DIFFERENCE", apply=False, solver="EXACT"):
    """Add a boolean modifier; cutter is hidden from render."""
    md = target.modifiers.new(f"Bool_{cutter.name}", "BOOLEAN")
    md.operation = op
    md.object = cutter
    md.solver = solver
    cutter.hide_render = True
    cutter.hide_viewport = True
    cutter.display_type = "WIRE"
    # move bevel modifiers after booleans so cut edges get bevelled too
    names = [m.name for m in target.modifiers]
    if "Bevel" in names:
        bpy.context.view_layer.objects.active = target
        with bpy.context.temp_override(object=target):
            bpy.ops.object.modifier_move_to_index(modifier="Bevel", index=len(target.modifiers) - 1)
    if apply:
        with bpy.context.temp_override(object=target):
            bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.data.objects.remove(cutter)
    return md


def shade_smooth(ob):
    if ob.type == "MESH":
        for p in ob.data.polygons:
            p.use_smooth = True
        # auto smooth by angle (Blender 4.1+ uses a modifier node group; use shade_auto_smooth op)
        try:
            with bpy.context.temp_override(selected_editable_objects=[ob], object=ob, active_object=ob):
                bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
        except Exception:
            pass
    return ob


def text_obj(name, body, size, loc, rot=(math.radians(90), 0, 0), mat=None, col="PRINTER_BODY",
             extrude=0.0, font_path=None, align="CENTER", parent=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    if font_path:
        cu.font = bpy.data.fonts.load(font_path, check_existing=True)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    if mat:
        cu.materials.append(mat)
    link(ob, col, parent)
    return ob
