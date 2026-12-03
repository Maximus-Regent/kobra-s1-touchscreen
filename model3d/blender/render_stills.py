"""Hero stills v3 (2026-12-02): same camera as the device turntable, supersampled + post-processed,
for the README and design reviews.

blender -b -P render_stills.py -- [--layout printer|combo] [--samples 384] [--out ../renders]
        [--only hero_front_right,... | --frames 0,5,10 | --loop-frames all]
        [--sizes 1x,2x,detail,4k] [--filament F2F2EE|none] [--empty 4]

printer (default, the Home hero since 2026-12-02): the S1 alone (kobra/printer_only.py), the loaded filament
  as a true-colour strand in the feed tubes (--filament, default the owner's slot-1 white; 'none' = nothing
  loaded). Outputs printer_<name>_<size>.png. Sizes 1x, 2x and detail scale with the panel frame defined
  by the manifest. Size 4k renders natively at 3840 px wide.
combo: the earlier printer + ACE-on-top hero, real slot colours (--empty N: slot N without filament).
  Outputs <name>_<size>.png at 320x428.
"""
import sys, os, argparse, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy

p = argparse.ArgumentParser()
p.add_argument("--blend", default=os.path.join(HERE, "kobra_s1_combo.blend"))
p.add_argument("--layout", choices=("printer", "combo"), default="printer")
p.add_argument("--samples", type=int, default=384)
p.add_argument("--out", default=os.path.join(HERE, "..", "renders"))
shots = p.add_mutually_exclusive_group()
shots.add_argument("--only", help="comma-separated still names")
shots.add_argument("--frames", help="turntable indices from the manifest, or 'all'")
shots.add_argument("--loop-frames", help="README loop indices from 0 to 35, or 'all'")
p.add_argument("--sizes", help="comma-separated sizes (stills: 1x,2x,detail; turntable: 4k)")
p.add_argument("--filament", default="F2F2EE", help="printer layout: loaded filament colour, or 'none'")
p.add_argument("--empty", default="", help="combo layout: empty slots")
p.add_argument("--manifest", default=None, help="default ../device/kobra_<layout>_master/manifest.json")
A = p.parse_known_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])[0]
selection = A.frames or A.loop_frames
A.sizes = A.sizes or ("4k" if selection else "1x,2x,detail")
if A.loop_frames and (A.layout != "printer" or A.sizes != "4k"):
    p.error("--loop-frames requires the printer layout and size 4k")
A.manifest = A.manifest or os.path.join(HERE, "..", "device", f"kobra_{A.layout}_master", "manifest.json")
bpy.ops.wm.open_mainfile(filepath=A.blend)
from kobra import rig, materials, look, common as C
look.apply()   # idempotent: the latest look-dev even if the .blend predates it
import post

man = json.load(open(A.manifest)) if os.path.exists(A.manifest) else {}
CAM = man.get("camera", {"lens_mm": 88.0, "shift_x": 0.0, "shift_y": -0.04})
W, H = man.get("width", 340 if A.layout == "printer" else 320), man.get("height", 428)
RENDER = man.get("render", {})
FADE_END = RENDER.get("bottom_fade_end_row")
HERO_ANGLE = man.get("hero_angle_deg", -28)
for ob in bpy.data.objects:
    if "PowerCord" in ob.name:
        ob.hide_render = True


def lin(hexc):
    return tuple(C.srgb("#" + hexc.lstrip("#"))[:3])


if A.layout == "printer":
    from kobra import printer_only, studio

    look.printer_surface_detail()
    STRAND, BSDF = printer_only.apply()
    lighting = studio.apply()
    studio.screen(lighting, image=os.path.join(HERE, "..", "device", "screen_ui_r5.png"))
    studio._exclude("STUDIO_TUBES", [bpy.data.objects.get(n) for n in printer_only.FEED_TUBES], studio.RIG_LIGHTS)
    ELEV = CAM.get("elevation_deg", 18.0)
    # name: (turntable, elevation, light_on, lens_scale, filament override)
    SHOTS = {
        "hero_front_right": (HERO_ANGLE, ELEV, True, 1.0, None),          # = device frame 0
        "hero_front_right_light_off": (HERO_ANGLE, ELEV, False, 1.0, None),
        "hero_front_right_red": (HERO_ANGLE, ELEV, True, 1.0, "E53935"),  # the filament cue with a saturated colour
        "hero_front_right_empty": (HERO_ANGLE, ELEV, True, 1.0, "none"),  # nothing loaded (the owner's state now)
        "hero_front_left": (32, ELEV, True, 1.0, None),
        "hero_front": (0, ELEV, True, 1.0, None),
        "hero_rear_right": (-150, ELEV, True, 1.0, None),           # the rear filament hub
    }
    PREFIX = "printer_"
else:
    empty = {int(x) for x in A.empty.split(",") if x}
    for s, hexc in materials.SLOT_COLORS.items():
        if s in empty:
            b = next(n for n in bpy.data.materials[f"Filament_S{s}"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        else:
            materials.set_slot_color(s, hexc)
    SHOTS = {
        "hero_front_right": (-28, 11, True, 1.0, None),
        "hero_front_right_light_off": (-28, 11, False, 1.0, None),
        "hero_front_left": (32, 14, True, 1.0, None),
        "hero_front": (0, 8, True, 1.0, None),
    }
    PREFIX = ""

if selection:
    if man.get("layout") != A.layout or not man.get("frame_count"):
        p.error("turntable stills require a matching manifest")
    count = 36 if A.loop_frames else man["frame_count"]
    step = 360 / count if A.loop_frames else man["step_deg"]
    indices = range(count) if selection == "all" else [int(x) for x in selection.split(",")]
    if any(not 0 <= index < count for index in indices):
        p.error(f"turntable indices must be between 0 and {count - 1}")
    prefix = "turntable-" if A.loop_frames else "f"
    SHOTS = {f"{prefix}{index:03d}": (HERO_ANGLE + index * step, CAM["elevation_deg"],
                                     True, 1.0, None) for index in indices}
    PREFIX = ""

# Size tag: scale from the panel frame, then the native Cycles supersampling factor.
SIZES = {"1x": (1, RENDER.get("supersampling", 3)), "2x": (2, 2), "detail": (3.75, 1),
         "4k": (3840 / W, 1)}
sc = bpy.context.scene
os.makedirs(A.out, exist_ok=True)
tmp = os.path.join(A.out, "_hi")
os.makedirs(tmp, exist_ok=True)
for name, (ang, elev, light, ls, fil) in SHOTS.items():
    if A.only and name not in A.only.split(","):
        continue
    if A.layout == "printer":
        f = (fil or A.filament).lower()
        printer_only.set_strand(STRAND, BSDF, f != "none", (0, 0, 0) if f == "none" else lin(f))
    materials.set_chamber_light(light)
    rig.set_turntable(ang)
    for tag in A.sizes.split(","):
        k, ss = SIZES[tag]
        w, h = int(round(W * k)), int(round(H * k))
        if A.loop_frames:
            w, h = 3840, 2160
            k = h / H  # Vertical camera fit keeps the printer and its reflection the same height fraction.
        rig.setup_render(w * ss, h * ss, A.samples)
        if A.layout == "printer":
            # setup_render sets its own view transform. Restore the device studio before rendering.
            studio.view(lighting)
            sc.cycles.filter_width = RENDER.get("film_filter_width", 1.0)
            sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
            sc.cycles.denoising_prefilter = "ACCURATE"
            sc.cycles.denoising_quality = "HIGH"
        if tag == "4k":
            # Stream tiles on 6 GB devices while keeping native output resolution.
            sc.cycles.use_auto_tile = True
            sc.cycles.tile_size = 1024
            if selection:
                sc.cycles.adaptive_threshold = 0.025 if A.loop_frames else 0.018
        sc.render.image_settings.color_depth = "16"
        sc.render.dither_intensity = 0.0
        sc.render.image_settings.compression = 15
        rig.setup_camera(elev_deg=elev, focal=CAM["lens_mm"] * ls, target=tuple(CAM.get("target", (0, 0, 0.36))),
                         dist=CAM.get("distance_m", 3.4))
        cd = sc.camera.data
        cd.sensor_fit = "VERTICAL"
        cd.sensor_height = 24.0
        cd.shift_x = CAM.get("shift_x", 0.0)
        cd.shift_y = CAM["shift_y"]
        hi = os.path.join(tmp, f"{name}_{tag}.png")
        sc.render.filepath = hi
        t = time.time()
        bpy.ops.render.render(write_still=True)
        kw = dict(sharpen=RENDER.get("sharpen", 0.25) if ss > 1 else 0.12,
                  sigma=RENDER.get("sharpen_sigma", 0.8),
                  fade_px=round(RENDER.get("bottom_fade_px", 12 if A.layout == "printer" else 18) * k),
                  peak=RENDER.get("highlight_peak", 216) / 255)
        if A.layout == "printer" and FADE_END:
            kw["fade_end"] = int(round(FADE_END * k))
        q = post.finish(post.load(hi), w, h, **kw)
        finished = os.path.join(tmp, f"{name}_{tag}_finished.png")
        post.save_u8(finished, q)
        post.strip_png_metadata(finished)
        filename = f"{name}.png" if A.loop_frames else f"{PREFIX}{name}_{tag}.png"
        os.replace(finished, os.path.join(A.out, filename))
        os.remove(hi)
        print(f"[stills] {PREFIX}{name} {tag} {w}x{h} ss{ss} {time.time() - t:.0f}s", flush=True)
