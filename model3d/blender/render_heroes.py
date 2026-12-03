"""Hero stills for the owner: panel size (1x) and 2x, plus a large detail still.

blender -b -P render_heroes.py -- [--blend kobra_s1_combo.blend] [--samples 384] [--out ../renders]
Uses the same lens/elevation as the device turntable so the 1x still equals what the panel shows.
"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy

p = argparse.ArgumentParser()
p.add_argument("--blend", default=os.path.join(HERE, "kobra_s1_combo.blend"))
p.add_argument("--samples", type=int, default=384)
p.add_argument("--out", default=os.path.join(HERE, "..", "renders"))
p.add_argument("--only", default=None)
A = p.parse_known_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])[0]
bpy.ops.wm.open_mainfile(filepath=A.blend)
from kobra import rig, materials

import json
_man = os.path.join(HERE, "..", "device", "kobra_combo", "manifest.json")
CAM = json.load(open(_man)).get("camera", {}) if os.path.exists(_man) else {}
LENS = CAM.get("lens_mm", 93.0)
SHIFT = CAM.get("shift_y", -0.043)
for ob in bpy.data.objects:
    if "PowerCord" in ob.name:
        ob.hide_render = True

# name: (turntable, elevation, light_on, lens_scale)
SHOTS = {
    "hero_front_right": (-28, 11, True, 1.0),
    "hero_front_left": (32, 16, True, 1.0),
    "hero_front": (0, 6, True, 1.0),
    "hero_front_right_light_off": (-28, 11, False, 1.0),
}
SIZES = {"1x": (304, 404), "2x": (608, 808), "detail": (1200, 1600)}
os.makedirs(A.out, exist_ok=True)
for name, (ang, elev, light, ls) in SHOTS.items():
    if A.only and name not in A.only.split(","):
        continue
    materials.set_chamber_light(light)
    rig.set_turntable(ang)
    for tag, (w, h) in SIZES.items():
        if "light_off" in name and tag == "detail":
            continue
        rig.setup_render(w, h, A.samples)
        # same framing rule as render_device (fit tuned for 304x404): lens 93, shift from device fit
        rig.setup_camera(elev_deg=elev, focal=LENS * ls, target=(0, 0, 0.36), dist=3.4)
        cam = bpy.context.scene.camera.data
        cam.sensor_fit = "VERTICAL"
        cam.sensor_height = 24.0
        cam.shift_y = SHIFT
        rig.render_still(os.path.join(A.out, f"{name}_{tag}.png"))
        print("[hero]", name, tag)
