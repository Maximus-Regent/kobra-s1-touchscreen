"""Studio rig: render settings, world, lights, floor, camera and turntable for the Kobra S1 Combo.

The camera and lights stay fixed; the turntable rotates KOBRA_ROOT about Z, like a real product
turntable, so highlights sweep across the panels as it turns.
"""
import math
import os
from pathlib import Path
import bpy
from mathutils import Vector
from . import common as C

def _studio_hdri():
    relative = "studiolights/world/studio.exr"
    path = bpy.utils.system_resource("DATAFILES", path=relative)
    if path and Path(path).is_file():
        return path
    # Portable installs can keep datafiles under the versioned local resource root.
    for kind in ("LOCAL", "SYSTEM"):
        root = Path(bpy.utils.resource_path(kind))
        for path in root.glob(f"datafiles/{relative}"):
            if path.is_file():
                return str(path)
    return None


def _render_device(prefs):
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue  # This Blender build does not expose the backend.
        gpu_devices = [
            d for d in prefs.get_devices_for_type(backend)
            if d.type == backend and getattr(d, "meets_driver_requirement", True)
        ]
        if gpu_devices:
            gpu_ids = {d.id for d in gpu_devices}
            for d in prefs.devices:
                d.use = d.type == backend and d.id in gpu_ids
            return backend, ", ".join(d.name for d in gpu_devices)
    prefs.compute_device_type = "NONE"
    for d in prefs.devices:
        d.use = d.type == "CPU"
    return "CPU", "CPU"


def setup_render(res_x=1200, res_y=1200, samples=256, transparent=False, denoise=True):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    backend, devices = _render_device(prefs)
    if backend == "CPU" and os.environ.get("KOBRA_REQUIRE_GPU") == "1":
        raise RuntimeError("Cycles found no supported GPU for the render")
    sc.cycles.device = "CPU" if backend == "CPU" else "GPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.01
    sc.cycles.use_denoising = denoise
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    oidn_gpu = denoise and backend != "CPU" and prefs.has_oidn_gpu_devices()
    if hasattr(sc.cycles, "denoising_use_gpu"):
        sc.cycles.denoising_use_gpu = oidn_gpu
    else:
        oidn_gpu = False
    denoiser = ("OIDN GPU" if oidn_gpu else "OIDN CPU") if denoise else "off"
    print(f"[cycles] {backend} ({devices}); denoise={denoiser}", flush=True)
    sc.cycles.max_bounces = 16
    sc.cycles.transmission_bounces = 16
    sc.cycles.transparent_max_bounces = 16
    sc.cycles.glossy_bounces = 8
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.blur_glossy = 1.0
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 90
    vs = sc.view_settings
    try:
        vs.view_transform = "Khronos PBR Neutral"
    except TypeError:
        vs.view_transform = "Standard"
    vs.look = "None"
    vs.exposure = 0.0
    vs.gamma = 1.0
    sc.render.dither_intensity = 1.0
    sc.render.filter_size = 1.2


def setup_world(strength=0.35):
    """Camera sees pure black; reflections/fill come from a dim studio HDRI."""
    w = bpy.data.worlds.get("Studio") or bpy.data.worlds.new("Studio")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    black = nt.nodes.new("ShaderNodeBackground")
    black.inputs["Color"].default_value = (0, 0, 0, 1)
    env = nt.nodes.new("ShaderNodeBackground")
    env.inputs["Strength"].default_value = strength
    path = _studio_hdri()
    if path:
        tex = nt.nodes.new("ShaderNodeTexEnvironment")
        tex.image = bpy.data.images.load(path, check_existing=True)
        mapping = nt.nodes.new("ShaderNodeMapping")
        coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping.inputs["Rotation"].default_value = (0, 0, math.radians(120))
        nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], env.inputs["Color"])
    else:
        env.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(env.outputs["Background"], mix.inputs[1])
    nt.links.new(black.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return w


def area_light(name, loc, target, size, energy, color=(1, 1, 1), shape="RECTANGLE", size_y=None,
               spread=180):
    ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.color = color
    ld.shape = shape
    ld.size = size
    ld.size_y = size_y if size_y is not None else size
    ld.spread = math.radians(spread)
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, ld)
    if ob.name not in C.collection("RIG").objects:
        C.collection("RIG").objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    ld.cycles.is_portal = False
    ob.visible_camera = False
    return ob


def setup_lights(scale=0.16):
    """Product-shot lighting for a black machine on black: big soft key, low fill,
    two strong strip rims to carve the silhouette off the background, and a top light."""
    tgt = (0, 0, 0.42)
    area_light("Key", (-1.6, -2.0, 1.9), tgt, 1.6, 900 * scale, color=(1.0, 0.98, 0.96), size_y=1.2)
    area_light("Fill", (2.2, -1.6, 0.9), tgt, 1.8, 90 * scale, color=(0.92, 0.95, 1.0))
    area_light("RimL", (-1.6, 1.9, 1.2), tgt, 0.5, 340 * scale, color=(0.95, 0.97, 1.0),
               shape="RECTANGLE", size_y=2.0, spread=55)
    area_light("RimR", (1.6, 1.9, 1.1), tgt, 0.5, 300 * scale, color=(0.95, 0.97, 1.0),
               shape="RECTANGLE", size_y=2.0, spread=55)
    area_light("Top", (0.0, -0.2, 2.6), (0, 0, 0.7), 1.4, 260 * scale, size_y=1.0)
    # long low strip in front: graded reflection low on the door, kept below the ACE lid's mirror line
    area_light("Strip", (0.0, -2.6, 0.15), tgt, 2.4, 60 * scale, size_y=0.14)


def setup_floor(size=12.0):
    """Very dark glossy floor: contact shadow + soft reflection that fade radially to pure black."""
    me = bpy.data.meshes.get("Floor") or bpy.data.meshes.new("Floor")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.get("Floor") or bpy.data.objects.new("Floor", me)
    if ob.name not in C.collection("RIG").objects:
        C.collection("RIG").objects.link(ob)
    m = C._mat("FloorMat")
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pb = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pb.inputs["Base Color"].default_value = (0.0035, 0.0035, 0.004, 1)
    pb.inputs["Roughness"].default_value = 0.22
    pb.inputs["Specular IOR Level"].default_value = 0.35
    black = nt.nodes.new("ShaderNodeEmission")
    black.inputs["Strength"].default_value = 0.0
    # radial falloff around origin (object coords), smooth to black at r ~ 0.55 m
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vl = nt.nodes.new("ShaderNodeVectorMath")
    vl.operation = "LENGTH"
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value = 0.2
    mr.inputs["From Max"].default_value = 0.5
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc.outputs["Object"], vl.inputs[0])
    nt.links.new(vl.outputs["Value"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(pb.outputs["BSDF"], mix.inputs[1])
    nt.links.new(black.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return ob


def setup_camera(elev_deg=12.0, focal=85.0, target=(0, 0, 0.37), dist=3.2, shift_y=0.0,
                 sensor=36.0):
    cd = bpy.data.cameras.get("Cam") or bpy.data.cameras.new("Cam")
    cd.lens = focal
    cd.sensor_width = sensor
    cd.sensor_fit = "AUTO"
    cd.shift_y = shift_y
    cd.clip_start = 0.05
    cd.clip_end = 50
    ob = bpy.data.objects.get("Cam") or bpy.data.objects.new("Cam", cd)
    if ob.name not in C.collection("RIG").objects:
        C.collection("RIG").objects.link(ob)
    e = math.radians(elev_deg)
    loc = Vector(target) + Vector((0, -dist * math.cos(e), dist * math.sin(e)))
    ob.location = loc
    ob.rotation_euler = (Vector(target) - loc).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    return ob


def set_turntable(angle_deg):
    """Rotate the model. angle 0 = printer front faces the camera; positive = turn so the
    printer's LEFT side comes into view (counter-clockwise seen from above)."""
    C.root().rotation_euler = (0, 0, math.radians(angle_deg))


def render_still(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


GLASS_MATS = ("S1_SmokedPC", "S1_TopPC", "ACE_LidSmoke")


def link_glass_exclusions(lights=("Key", "Fill", "Strip")):
    """Product-shot trick: the big front lights would mirror as hard-edged bands in the smoked
    door / top / ACE lid. Exclude those glass objects from the key/fill/strip (light linking), so the
    glass reflects only the dim studio HDRI and the rims, like the official renders."""
    col = bpy.data.collections.get("GLASS_NOKEY") or bpy.data.collections.new("GLASS_NOKEY")
    for ob in bpy.data.objects:
        if ob.type == "MESH" and any(m and m.name in GLASS_MATS for m in ob.data.materials):
            if ob.name not in col.objects:
                col.objects.link(ob)
    for co in col.collection_objects:
        co.light_linking.link_state = "EXCLUDE"
    for n in lights:
        L = bpy.data.objects.get(n)
        if L:
            L.light_linking.receiver_collection = col
    return col
