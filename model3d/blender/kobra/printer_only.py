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
# the shipped look: r4.1 (2026-12-03, review r4 B-3 on the LIVE LVGL path, under kobra/studio.py lighting;
# look-r4/u14_d3).  r4 lit the empty tube with an overhead + a camera-side tube light (tube_frac 0.06, tube_cam
# 160): its glow depended on the run's angle to each light, so no power passed black at f000 and white at f036.
# r4.1 drops both tube lights for an even camera-seen far-wall glow (ptfe_emit / ptfe_emit_ext).
FINAL = dict(top_t=0.32, ptfe_t=0.9, ptfe_haze=0.0, ptfe_rough=0.08, accent=600.0, strand_mm=3.0,
             ptfe_far=0.42, ptfe_far_ext=0.05, tube_frac=0.0, tube_cam=0.0, accent_cam=60.0,
             ptfe_emit=0.9, ptfe_emit_ext=0.09)


def hide_ace():
    for cn in HIDDEN_COLLECTIONS:
        col = bpy.data.collections.get(cn)
        if col is not None:
            for ob in [o for o in col.all_objects if o is not None]:
                ob.hide_render = True


def far_wall_haze(m, near, far, emit=0.0):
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
    if emit > 0:
        # r4.1: the far wall's inside also glows faintly, evenly (light-piped PTFE).  Lit glow depended on the
        # tube's angle to each light, so the same run read near-black on one view and bright on another and no
        # light power met both black and white contrast (review r4 B-3, live LVGL).  An emitting far wall reads
        # the same from every angle; a loaded strand hides it (black = dark core) and the strand accent still
        # makes white.  Back-facing, non-shadow hits only, like the haze.
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        src = out.inputs["Surface"].links[0].from_socket
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (0.90, 0.88, 0.84, 1.0)
        # seen only by camera / transmission rays: as a light it bathed the strand inside the tube from every
        # side, lifted white and black alike into the shoulder and cut the mask peak below 200 (tested)
        vis = nt.nodes.new("ShaderNodeMath")
        vis.operation = "MAXIMUM"
        nt.links.new(lp.outputs["Is Camera Ray"], vis.inputs[0])
        nt.links.new(lp.outputs["Is Transmission Ray"], vis.inputs[1])
        g = nt.nodes.new("ShaderNodeMath")
        g.operation = "MULTIPLY"
        nt.links.new(back.outputs[0], g.inputs[0])
        nt.links.new(vis.outputs[0], g.inputs[1])
        es = nt.nodes.new("ShaderNodeMath")
        es.operation = "MULTIPLY"
        es.inputs[1].default_value = emit
        nt.links.new(g.outputs[0], es.inputs[0])
        nt.links.new(es.outputs[0], em.inputs["Strength"])
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(src, add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs["Surface"])


def make_strand(ptfe_t, ptfe_haze, strand_mm=1.75, ptfe_rough=0.3, strand_rough=0.32, strand_spec=0.5,
                ptfe_far=None, ptfe_far_ext=None, ptfe_emit=0.0, ptfe_emit_ext=None):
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
        far_wall_haze(ptfe, ptfe_haze, ptfe_far, ptfe_emit)
    ext = ptfe
    if ptfe_far is not None and ptfe_far_ext is not None and (ptfe_far_ext != ptfe_far or (ptfe_emit_ext is not None
                                                                                       and ptfe_emit_ext != ptfe_emit)):
        # The rear tube (hub -> grommet) is outside the chamber and sees the room's light directly: the same
        # far-wall scatter glows near white there and hides white filament.  Its own, lower value.
        ext = C.glass("PTFE_FeedThinExt", tint=(0.90, 0.88, 0.84), rough=ptfe_rough, ior=1.35, total_T=ptfe_t,
                      haze=max(ptfe_haze, 1e-4))
        far_wall_haze(ext, ptfe_haze, ptfe_far_ext, ptfe_emit if ptfe_emit_ext is None else ptfe_emit_ext)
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


def accent_light(strand, watts, tube_frac=1.0, cam_w=0.0, tube_cam=0.0, tube_cam_ext=None, tube_gloss=True,
                 tube_front=0.0):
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
        # r4.1 (tube_cam_ext set): the overhead copy lights the chamber tube only.  It sits over the part of the
        # model nearest the camera, which on the rear views is the hub tube, and lit there from above as well as
        # from the camera that tube glowed ~150-160/255 and hid white filament (f036).
        tl = rig.area_light("FeedAccentTube", (0.0, -0.35, 1.3), (0.0, 0.0, 0.45), 0.8, watts * tube_frac,
                            color=(1.0, 0.99, 0.97))
        tl.light_linking.receiver_collection = (_linked("FEED_ACCENT_TUBES", tubes) if tube_cam_ext is None
                                                else _linked("FEED_ACCENT_TUBES_INT", tubes[:1]))
        tl.light_linking.blocker_collection = bc
        tl.visible_glossy = tube_gloss
    if cam_w > 0:
        # strand-only fill from the camera side (fixed to the studio like the camera): the overhead accent
        # lights the strand's top, which the camera sees at grazing on the rear views; this keeps the strand's
        # visible side lit at every turntable angle
        cl = rig.area_light("FeedAccentCam", (0.0, -3.0, 1.6), (0.0, 0.0, 0.45), 1.2, cam_w, color=(1.0, 0.99, 0.97))
        cl.light_linking.receiver_collection = _linked("FEED_ACCENT_STRAND", list(strand))
        cl.light_linking.blocker_collection = bc
    # tube-only glow from the camera side: the overhead tube accent lights the far wall only where the tube
    # runs under it, so the empty loop read bright in one place (hiding white filament) and near-black in
    # another (hiding black).  Lit from the camera side the far wall glows evenly wherever the tube is seen.
    # r4.1: tube_cam_ext splits it per tube.  The chamber tube is seen through the smoked top (T 0.32) and the
    # rear hub tube directly, so one power left one too dark for black and the other too bright for white.
    split = tube_cam_ext is not None
    for nm, w, obs in (("FeedAccentTubeCam", tube_cam, tubes if not split else tubes[:1]),
                       ("FeedAccentTubeCamExt", tube_cam_ext if split else 0.0, tubes[1:])):
        if w > 0 and obs:
            tc = rig.area_light(nm, (0.0, -3.0, 1.6), (0.0, 0.0, 0.45), 1.2, w, color=(1.0, 0.99, 0.97))
            tc.light_linking.receiver_collection = _linked("FEED_ACCENT_TUBES" if not split else
                                                           "FEED_ACCENT_TUBES_" + ("EXT" if nm.endswith("Ext") else "INT"), obs)
            tc.light_linking.blocker_collection = bc
            # r4.1 tube_gloss False: the tube lights feed the far-wall haze (diffuse) and the transmission into
            # it, but leave no glint on the glossy outer wall.  That glint sits on the tube with or without
            # filament (162-178/255 along the loop's top at f036) and washed out white and black alike.
            tc.visible_glossy = tube_gloss
    if tube_front > 0 and tubes[0] is not None:
        # r4.1: a MODEL-fixed glow for the chamber tube's front run (roof level, just above the toolhead).  That
        # run is nearest the camera on the front views and farthest (the top of the loop) on the rear views.  The
        # rig-fixed overhead copy lit it in both, so it read near-black for black filament at f000 OR glowed over
        # white at f036, whatever the power.  From the printer's front this light shines through the near wall
        # onto the far wall's inside when the camera is in front, and onto the outside of the wall it can't see
        # when the camera is behind.  Parented to the turntable root, so loc/target are model coordinates.
        # level with the run (z ~0.45), not above it: a light from above reaches the far wall's lower inside,
        # which every elevated camera sees, front or back (tested: from above it lit the f036 loop top 166-178)
        fl = rig.area_light("FeedAccentTubeFront", (0.0, -0.60, 0.46), (-0.05, -0.09, 0.445), 0.15, tube_front,
                            color=(1.0, 0.99, 0.97))
        fl.parent = C.root()
        fl.light_linking.receiver_collection = _linked("FEED_ACCENT_TUBES_INT", tubes[:1])
        fl.light_linking.blocker_collection = bc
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
          ptfe_far_ext=FINAL.get("ptfe_far_ext"), accent_cam=FINAL.get("accent_cam", 0.0),
          tube_cam=FINAL.get("tube_cam", 0.0), tube_cam_ext=FINAL.get("tube_cam_ext"),
          tube_gloss=FINAL.get("tube_gloss", True), tube_front=FINAL.get("tube_front", 0.0),
          ptfe_emit=FINAL.get("ptfe_emit", 0.0), ptfe_emit_ext=FINAL.get("ptfe_emit_ext")):
    if top_t is not None:
        C.glass("S1_TopPC", tint=C.srgb("#45484D"), rough=0.0, ior=1.585, total_T=top_t, haze=0.03)
    hide_ace()
    screen_ui()
    strand, bsdf = make_strand(ptfe_t, ptfe_haze, strand_mm, ptfe_rough, strand_rough, strand_spec, ptfe_far,
                               ptfe_far_ext, ptfe_emit or 0.0, ptfe_emit_ext)
    if accent > 0:
        accent_light(strand, accent, tube_frac, accent_cam or 0.0, tube_cam or 0.0, tube_cam_ext, tube_gloss,
                     tube_front or 0.0)
    return strand, bsdf


def set_strand(strand, bsdf, show, rgb=(0.0, 0.0, 0.0)):
    for ob in strand:
        ob.hide_render = not show
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1)
