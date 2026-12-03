"""Product studio r4: softer, more realistic lighting so the key light does not wash out the printer's own
touchscreen (the screen stays readable in the render), and a look closer to official product photography.
Applied at render time after look.apply(),
by render_turntable.py, render_ace.py and render_stills.py, so every asset shares one lighting language.

  * view: AgX (filmic roll-off, nothing clips on the aluminium edges); post.py's highlight shoulder stays as
    the UI ceiling.
  * lights: one large, soft key (3 x 2 m softbox, further away, so its gradient is long and its shadow soft),
    a gentle fill (~1/4 of the key), subtle rims, the top light, no front strip (it mirrored as a band in the
    door); a low studio HDRI for believable reflections on the aluminium.  Camera still sees black, so the hero
    keeps sitting on the dark UI.
  * glass: door / top / ACE lid as low-reflectance acrylic (lower Fresnel, a whisper of roughness), and no rig
    light reaches them (light linking), so their reflections are the dim HDRI only and the interior, toolhead
    and strand read through.
  * printer screen: an emissive display (r5 Home or the live status face, see DISPLAY-BAKE.md) under an
    anti-glare / AR cover: 1.0 % flat (AR multilayer, no Fresnel rise), roughness 0.45.  No rig light reaches it (light linking), so no
    key/rim highlight lands on it at any turntable angle.
  * chamber LED (light-on variant): warm-white 4000 K strip at the door header; bed, toolhead and interior lit
    by it, a soft glow reaching through the door.  Light-off: dark chamber.

apply(...) returns a dict of what it set, for the manifests.
"""
import os
import math
import bpy
from . import common as C, rig

STUDIO = dict(
    view="AgX", look="None", exposure=0.0,
    key=dict(loc=(-2.5, -2.9, 2.7), size=(3.0, 2.0), w=300.0, color=(1.0, 0.98, 0.95)),
    fill=dict(loc=(2.9, -2.1, 1.3), size=(2.6, 2.6), w=40.0, color=(0.95, 0.97, 1.0)),
    rim_scale=0.8,          # RimL/RimR energy x this (subtle)
    top_scale=1.0,
    strip=0.0,              # front strip off (mirrored as a band in the door)
    world=0.30,             # studio HDRI strength (reflections only; camera sees black)
    glass_ior=1.30,         # door/top/lid Fresnel: ~1.7 %/face instead of PC's 5 %
    glass_rough=0.03,
    door_t=0.34,            # door transmission (materials.py: 0.28): interior + toolhead read through
    screen_strength=1.6,    # display emission for a WHITE texel (calibrated: ~200/255 at the centre, AgX)
    screen_f0_level=0.19,   # Principled Specular IOR Level: 0.5 = 4 % (IOR 1.5), so 0.19 ~ 1.5 % (screen_ar=0 only)
    screen_rough=0.45,
    screen_ar=1.0,          # 1 = AR multilayer: flat reflectance screen_f0 at every angle (no Fresnel rise)
    screen_f0=0.010,        # 1.0 %: the AR cover's reflectance (owner range 1-2 %)

    chamber_k=(1.0, 0.90, 0.78),   # 4000 K-ish warm white
    chamber_led=20.0, chamber_fill=14.0, chamber_fill_low=6.0,   # look-r4 L3: bed + toolhead clearly lit
)
RIG_LIGHTS = ("Key", "Fill", "RimL", "RimR", "Top", "Strip")
SCREEN_OBS = ("S1_ScreenUI", "S1_ScreenGlass")
GLASS_MATS = ("S1_SmokedPC", "S1_TopPC", "ACE_LidSmoke", "ACE_GuideClear")   # + the ACE lid's clear guide insert


def _light(name, loc, target, size, w, color):
    ob = rig.area_light(name, loc, target, size[0], w, color=color, size_y=size[1])
    return ob


def view(s):
    vs = bpy.context.scene.view_settings
    try:
        vs.view_transform = s["view"]
    except TypeError:
        print("[studio] view", s["view"], "unavailable, keeping", vs.view_transform)
    look = str(s["look"]).replace("_", " ")
    try:
        vs.look = look
    except TypeError:
        print("[studio] look", look, "unavailable; have:",
              [i.identifier for i in vs.bl_rna.properties["look"].enum_items])
    vs.exposure = s["exposure"]


def lights(s):
    tgt = (0, 0, 0.42)
    _light("Key", s["key"]["loc"], tgt, s["key"]["size"], s["key"]["w"], s["key"]["color"])
    _light("Fill", s["fill"]["loc"], tgt, s["fill"]["size"], s["fill"]["w"], s["fill"]["color"])
    for n in ("RimL", "RimR"):
        L = bpy.data.objects.get(n)
        if L is not None:
            base = L.get("studio_w0") or L.data.energy
            L["studio_w0"] = base
            L.data.energy = base * s["rim_scale"]
    T = bpy.data.objects.get("Top")
    if T is not None:
        base = T.get("studio_w0") or T.data.energy
        T["studio_w0"] = base
        T.data.energy = base * s["top_scale"]
    S = bpy.data.objects.get("Strip")
    if S is not None:
        base = S.get("studio_w0") or S.data.energy
        S["studio_w0"] = base
        S.data.energy = base * s["strip"]
        S.hide_render = s["strip"] <= 0


def world(s):
    w = bpy.context.scene.world
    if w is None or not w.use_nodes:
        return
    for n in w.node_tree.nodes:
        if n.type == "BACKGROUND" and n.inputs["Strength"].default_value > 0:
            n.inputs["Strength"].default_value = s["world"]


def _exclude_in(col, obs):
    for ob in obs:
        if ob is not None and ob.name not in col.objects:
            col.objects.link(ob)
    names = {ob.name for ob in obs if ob is not None}
    for ob, co in zip(col.objects, col.collection_objects):    # same order (CollectionObject has no .object)
        if ob.name in names:
            co.light_linking.link_state = "EXCLUDE"


def _exclude(colname, obs, lights_):
    """No light in lights_ reaches obs.  A light that already has a receiver collection (GLASS_NOKEY from
    rig.link_glass_exclusions, LID_ONLY...) gets the objects added to that collection as EXCLUDE; one without
    gets our collection."""
    col = bpy.data.collections.get(colname) or bpy.data.collections.new(colname)
    _exclude_in(col, obs)
    for n in lights_:
        L = bpy.data.objects.get(n)
        if L is None:
            continue
        rc = L.light_linking.receiver_collection
        if rc is None:
            L.light_linking.receiver_collection = col
        elif rc != col:
            _exclude_in(rc, obs)
    return col


def glass(s):
    """Low-reflectance acrylic for the door / top / ACE lid; keep each material's tint and transmission
    (door raised to door_t).  Then no rig light reaches them: reflections are the dim HDRI only."""
    h = C.srgb
    C.glass("S1_SmokedPC", tint=h("#3A3C40"), rough=s["glass_rough"], ior=s["glass_ior"], total_T=s["door_t"])
    obs = [ob for ob in bpy.data.objects
           if ob.type == "MESH" and any(m and m.name in GLASS_MATS for m in ob.data.materials)]
    _exclude("STUDIO_GLASS", obs, RIG_LIGHTS)


def screen(s, image=None, strength=None):
    """The printer's display: emission (texture x strength) under an AR cover (~1.5 % F0, rough 0.4).
    image=None keeps the material's current image; strength 0 = display off (the bake's base frames)."""
    m = bpy.data.materials.get("S1_ScreenUI")
    if m is None:
        return
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if image is not None and tex is not None:
        tex.image = bpy.data.images.load(image, check_existing=True)
        tex.image.colorspace_settings.name = "sRGB"
    if tex is not None:
        for l in list(b.inputs["Base Color"].links):
            nt.links.remove(l)                      # a display is black when off, not a printed picture
    b.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1)
    b.inputs["Roughness"].default_value = s["screen_rough"]
    b.inputs["Specular IOR Level"].default_value = 0.0 if s.get("screen_ar") else s["screen_f0_level"]
    if s.get("screen_ar"):
        # An AR multilayer keeps its ~1 % reflectance flat out to ~50 deg; a bare Fresnel cover doubles it at
        # the 3/4 turntable angles, where the low studio HDRI then veiled the whole display (look-r4 glare QA:
        # f014-16 / f066-69 at ~85/255).  Principled spec off + a flat-coloured GGX gloss = the AR cover.
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        gl = nt.nodes.get("AR_Gloss") or nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.name = "AR_Gloss"
        gl.distribution = "GGX"
        gl.inputs["Roughness"].default_value = s["screen_rough"]
        f = float(s["screen_f0"])
        gl.inputs["Color"].default_value = (f, f, f, 1)
        add = nt.nodes.get("AR_Add") or nt.nodes.new("ShaderNodeAddShader")
        add.name = "AR_Add"
        for l in list(out.inputs["Surface"].links):
            nt.links.remove(l)
        nt.links.new(b.outputs["BSDF"], add.inputs[0])
        nt.links.new(gl.outputs["BSDF"], add.inputs[1])
        nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    b.inputs["Coat Weight"].default_value = 0.0
    b.inputs["Emission Strength"].default_value = s["screen_strength"] if strength is None else strength
    g = bpy.data.materials.get("ScreenGlass")       # the black glass border around the active area
    if g is not None:
        gb = next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        gb.inputs["Roughness"].default_value = 0.3
        gb.inputs["Specular IOR Level"].default_value = 0.25
        gb.inputs["Coat Weight"].default_value = 0.0
    _exclude("STUDIO_SCREEN", [bpy.data.objects.get(n) for n in SCREEN_OBS], RIG_LIGHTS)


def chamber(s):
    """Light-on variant: a warm-white LED strip lighting the chamber (materials.set_chamber_light toggles the
    emission and the tagged fill lights; this sets their colour and level)."""
    m = bpy.data.materials.get("ChamberLED")
    if m is not None:
        e = m.node_tree.nodes.get("Emission")
        if e is not None:
            e.inputs["Color"].default_value = (*s["chamber_k"], 1)
    from . import materials
    materials.set_chamber_light.__defaults__ = (float(s["chamber_led"]),)   # the renderers call it bare
    for n, w in (("INT_ChamberFill", s["chamber_fill"]), ("INT_ChamberFillLow", s["chamber_fill_low"])):
        L = bpy.data.objects.get(n)
        if L is not None and L.type == "LIGHT":
            L.data.energy = w
            L.data.color = s["chamber_k"]


def apply(**over):
    s = dict(STUDIO)
    s.update({k: v for k, v in over.items() if v is not None})
    view(s)
    lights(s)
    world(s)
    glass(s)
    screen(s)
    chamber(s)
    print(f"[studio] r4 product: view {s['view']}, key {s['key']['w']} W {s['key']['size']}, fill {s['fill']['w']} W, "
          f"rims x{s['rim_scale']}, strip {s['strip']}, world {s['world']}, glass ior {s['glass_ior']}, "
          f"door T {s['door_t']}, screen {s['screen_strength']}", flush=True)
    return s
