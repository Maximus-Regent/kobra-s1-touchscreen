"""The S1 alone (2026-12-02): the Home hero's scene, shared by render_turntable.py and
render_stills.py so the stills and the device frames are the same product shot.

The owner keeps the ACE Pro beside the printer, so the ACE, its spools and its PTFE loop are hidden. What stays
is the printer's own filament path (rear hub -> feed tube along the chamber roof -> toolhead), with:
  * a thin-wall PTFE shader on the feed tubes (the scene's solid refractive PTFE lights a strand inside it
    only through caustics, so white and black filament would render alike);
  * the loaded filament as a 1.75 mm strand inside those tubes (hidden = nothing loaded);
  * a slightly lighter smoked top cover (T 0.32), so the strand reads through it like on the real machine;
  * a product-shot accent: a soft top light that ONLY the feed tubes and the strand receive (light linking),
    the way a photographer lights the feature.  Nothing else in the frame changes.  It is also SHADOW-linked
    (only the tubes + strand can block it): otherwise its light crosses the cool-smoked top cover twice (in
    and back out to the camera, 4 faces) and the milky tube renders steel blue (72, 93, 129), which turned
    a red filament mauve.  v2 (2026-12-02): tube (104, 114, 130), red reads coral-red;
  * the printer's own screen shows our new Home with this hero (device/screen_ui.png, host render).

apply(...) -> (strand_objects, strand_bsdf).  Set the strand's albedo through strand_bsdf "Base Color" and its
visibility through hide_render.
"""
import bpy
from . import rig, common as C

MM = 0.001
FEED_TUBES = ("INT_PTFEFeed", "S1_HubTubeOut")   # hub -> roof, chamber -> toolhead
HIDDEN_COLLECTIONS = ("ACE_PRO", "SPOOLS", "PTFE")
FINAL = dict(top_t=0.32, ptfe_t=0.8, ptfe_haze=0.10, accent=250.0)   # the shipped look (2026-12-02)


def hide_ace():
    for cn in HIDDEN_COLLECTIONS:
        col = bpy.data.collections.get(cn)
        if col is not None:
            for ob in [o for o in col.all_objects if o is not None]:
                ob.hide_render = True


def far_wall_haze(m, near, far):
    """The PTFE haze per wall (r4): `near` on the wall facing the camera, `far` on the far wall seen from inside
    the tube (back-facing hits).  An empty milky tube glows mostly from the far wall's scatter; a loaded strand
    hides that wall, so black filament reads as a dark core in a lit tube, while the near wall stays clear and
    no longer veils (and shoulder-clips) a white or coloured strand.  Shadow rays always see the near value:
    otherwise the accent's shadow ray from the strand, leaving the tube (a back-facing hit), is dimmed by `far`
    and the loaded strand loses the light it is meant to show."""
    nt = m.node_tree
    geo = next(n for n in nt.nodes if n.type == "NEW_GEOMETRY")
    hm = next(n for n in nt.nodes if n.type == "MIX_SHADER" and not n.inputs["Fac"].is_linked
              and any(l.from_node.type == "BSDF_DIFFUSE" for l in n.inputs[2].links))
    lp = nt.nodes.new("ShaderNodeLightPath")
    lit = nt.nodes.new("ShaderNodeMath")
    lit.operation = "SUBTRACT"                           # 1 - is_shadow
    lit.inputs[0].default_value = 1.0
    nt.links.new(lp.outputs["Is Shadow Ray"], lit.inputs[1])
    back = nt.nodes.new("ShaderNodeMath")
    back.operation = "MULTIPLY"
    nt.links.new(geo.outputs["Backfacing"], back.inputs[0])
    nt.links.new(lit.outputs[0], back.inputs[1])
    ma = nt.nodes.new("ShaderNodeMath")
    ma.operation = "MULTIPLY_ADD"
    ma.inputs[1].default_value = far - near
    ma.inputs[2].default_value = near
    nt.links.new(back.outputs[0], ma.inputs[0])
    nt.links.new(ma.outputs["Value"], hm.inputs["Fac"])


def make_strand(ptfe_t, ptfe_haze, strand_mm=1.75, ptfe_rough=0.3, strand_rough=0.32, strand_spec=0.5,
                ptfe_far=None, ptfe_far_ext=None):
    m = bpy.data.materials.get("Filament_Feed") or bpy.data.materials.new("Filament_Feed")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    b.inputs["Roughness"].default_value = strand_rough
    b.inputs["Specular IOR Level"].default_value = strand_spec
    # milky PTFE is faintly warm (v2: was 0.86/0.87/0.88, which read cold through the smoked top)
    ptfe = C.glass("PTFE_FeedThin", tint=(0.90, 0.88, 0.84), rough=ptfe_rough, ior=1.35, total_T=ptfe_t,
                   haze=max(ptfe_haze, 1e-4) if ptfe_far is not None else ptfe_haze)
    if ptfe_far is not None:
        far_wall_haze(ptfe, ptfe_haze, ptfe_far)
    ext = ptfe
    if ptfe_far is not None and ptfe_far_ext is not None and ptfe_far_ext != ptfe_far:
        # The rear tube (hub -> grommet) is outside the chamber and sees the room's light directly: the same
        # far-wall scatter glows near white there and hides white filament.  Its own, lower value.
        ext = C.glass("PTFE_FeedThinExt", tint=(0.90, 0.88, 0.84), rough=ptfe_rough, ior=1.35, total_T=ptfe_t,
                      haze=max(ptfe_haze, 1e-4))
        far_wall_haze(ext, ptfe_haze, ptfe_far_ext)
    obs = []
    for name in FEED_TUBES:
        src = bpy.data.objects.get(name)
        if src is None or src.type != "CURVE":
            print(f"[strand] {name} missing")
            continue
        src.data.materials.clear()
        src.data.materials.append(ext if name == "S1_HubTubeOut" else ptfe)
        ob = src.copy()
        ob.data = src.data.copy()
        ob.name = "Filament_Feed_" + name
        ob.data.bevel_depth = 0.5 * strand_mm * MM
        ob.data.materials.clear()
        ob.data.materials.append(m)
        for c in src.users_collection:
            c.objects.link(ob)
        ob.hide_render = True
        obs.append(ob)
    return obs, b


def _linked(name, obs):
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for ob in obs:
        if ob is not None and ob.name not in col.objects:
            col.objects.link(ob)
    for co in col.collection_objects:
        co.light_linking.link_state = "INCLUDE"
    return col


def accent_light(strand, watts, tube_frac=1.0, cam_w=0.0):
    """The feed-tube accent. tube_frac 1.0 = one light on the tubes + strand (the v2 look). Below 1.0 the strand
    keeps the full light and the tubes get their own copy at tube_frac of it (r4 look): lit at full strength
    the milky tube glowed over the strand, so black filament read grey and white capped at the shoulder."""
    tubes = [bpy.data.objects.get(n) for n in FEED_TUBES]
    # shadow linking: only the tubes + strand block it, so the smoked top doesn't filter it (see docstring)
    bc = _linked("FEED_ACCENT_BLOCK", tubes + list(strand))
    rx = _linked("FEED_ACCENT", (tubes if tube_frac >= 1.0 else []) + list(strand))
    light = rig.area_light("FeedAccent", (0.0, -0.35, 1.3), (0.0, 0.0, 0.45), 0.8, watts, color=(1.0, 0.99, 0.97))
    light.light_linking.receiver_collection = rx
    light.light_linking.blocker_collection = bc
    if 0.0 < tube_frac < 1.0:
        tl = rig.area_light("FeedAccentTube", (0.0, -0.35, 1.3), (0.0, 0.0, 0.45), 0.8, watts * tube_frac,
                            color=(1.0, 0.99, 0.97))
        tl.light_linking.receiver_collection = _linked("FEED_ACCENT_TUBES", tubes)
        tl.light_linking.blocker_collection = bc
    if cam_w > 0:
        # strand-only fill from the camera side (fixed to the studio like the camera): the overhead accent
        # lights the strand's top, which the camera sees at grazing on the rear views; this keeps the strand's
        # visible side lit at every turntable angle
        cl = rig.area_light("FeedAccentCam", (0.0, -3.0, 1.6), (0.0, 0.0, 0.45), 1.2, cam_w, color=(1.0, 0.99, 0.97))
        cl.light_linking.receiver_collection = _linked("FEED_ACCENT_STRAND", list(strand))
        cl.light_linking.blocker_collection = bc
    return light


def screen_ui():
    """(Re)load the printer's own screen texture from device/screen_ui.png (the .blend may hold an older one)."""
    import os
    p = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "device",
                                      "screen_ui.png"))
    m = bpy.data.materials.get("S1_ScreenUI")
    if m is None or not os.path.exists(p):
        return
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None:
            n.image.filepath = p
            n.image.reload()


def apply(top_t=FINAL["top_t"], ptfe_t=FINAL["ptfe_t"], ptfe_haze=FINAL["ptfe_haze"], accent=FINAL["accent"],
          strand_mm=FINAL.get("strand_mm", 1.75), ptfe_rough=FINAL.get("ptfe_rough", 0.3),
          strand_rough=FINAL.get("strand_rough", 0.32), strand_spec=FINAL.get("strand_spec", 0.5),
          tube_frac=FINAL.get("tube_frac", 1.0), ptfe_far=FINAL.get("ptfe_far"),
          ptfe_far_ext=FINAL.get("ptfe_far_ext"), accent_cam=FINAL.get("accent_cam", 0.0)):
    if top_t is not None:
        C.glass("S1_TopPC", tint=C.srgb("#45484D"), rough=0.0, ior=1.585, total_T=top_t, haze=0.03)
    hide_ace()
    screen_ui()
    strand, bsdf = make_strand(ptfe_t, ptfe_haze, strand_mm, ptfe_rough, strand_rough, strand_spec, ptfe_far,
                               ptfe_far_ext)
    if accent > 0:
        accent_light(strand, accent, tube_frac, accent_cam or 0.0)
    return strand, bsdf


def set_strand(strand, bsdf, show, rgb=(0.0, 0.0, 0.0)):
    for ob in strand:
        ob.hide_render = not show
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1)
