"""Look-dev iteration harness (design lead).  Opens the model .blend, re-applies kobra/look.py (reloaded,
so edits take effect without a rebuild), renders a few views supersampled and post-processes them with
blender/post.py exactly like the device frames.

blender -b <blend> -P lookdev.py -- --out DIR [--views hero,left,front,back,top] [--w 320 --h 428]
        [--ss 3] [--samples 128] [--light on,off] [--no-look] [--set key=value ...] [--hi]
"""
import sys, os, argparse, importlib, json, math, time
BL = r"C:\Users\<user>\kobra-s1\project\model3d\blender"
sys.path.insert(0, BL)
import bpy

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
p = argparse.ArgumentParser()
p.add_argument("--out", required=True)
p.add_argument("--views", default="hero")
p.add_argument("--w", type=int, default=320)
p.add_argument("--h", type=int, default=428)
p.add_argument("--ss", type=int, default=3)
p.add_argument("--samples", type=int, default=128)
p.add_argument("--light", default="on")
p.add_argument("--no-look", action="store_true")
p.add_argument("--set", nargs="*", default=[])
p.add_argument("--hi", action="store_true", help="also keep a 2x (from the SS render) for zoom checks")
p.add_argument("--sharpen", type=float, default=0.25)
A = p.parse_args(a)

from kobra import rig, materials, look, common as C
importlib.reload(look)
import post
importlib.reload(post)
for kv in A.set:
    k, v = kv.split("=")
    look.LOOK[k] = float(v)
if not A.no_look:
    look.apply()
for ob in bpy.data.objects:
    if "PowerCord" in ob.name:
        ob.hide_render = True

# camera like the device fit (manifest of the master set if present)
man = os.path.join(BL, "..", "device", "kobra_combo_master", "manifest.json")
cam = json.load(open(man))["camera"] if os.path.exists(man) else {"lens_mm": 88.0, "shift_x": 0.0, "shift_y": -0.04}
VIEWS = {"hero": (-28, 11), "left": (32, 14), "front": (0, 8), "side": (-90, 11), "back": (152, 11),
         "rear34": (-150, 14), "top": (-28, 35)}
os.makedirs(A.out, exist_ok=True)
sc = bpy.context.scene
rig.setup_render(A.w * A.ss, A.h * A.ss, A.samples)
sc.render.image_settings.color_depth = "16"
sc.render.dither_intensity = 0.0
for v in A.views.split(","):
    ang, elev = VIEWS[v]
    rig.set_turntable(ang)
    rig.setup_camera(elev_deg=elev, focal=cam["lens_mm"], target=(0, 0, 0.36), dist=3.4)
    cd = sc.camera.data
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    cd.shift_x = cam.get("shift_x", 0.0)
    cd.shift_y = cam["shift_y"]
    for L in A.light.split(","):
        materials.set_chamber_light(L == "on")
        hi = os.path.join(A.out, f"_{v}_{L}_hi.png")
        sc.render.filepath = hi
        t = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t
        arr = post.load(hi)
        q = post.finish(arr, A.w, A.h, sharpen=A.sharpen, fade_px=18)
        post.save_u8(os.path.join(A.out, f"{v}_{L}.png"), q)
        if A.hi:
            q2 = post.finish(arr, A.w * 2, A.h * 2, sharpen=A.sharpen * 0.8, fade_px=36)
            post.save_u8(os.path.join(A.out, f"{v}_{L}_2x.png"), q2)
        print(f"[lookdev] {v} {L} {dt:.1f}s", flush=True)
