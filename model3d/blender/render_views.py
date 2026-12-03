"""Quick multi-view test renders of whatever modules exist (for modelling and look-dev checks).

blender -b -P render_views.py -- --modules ace --proxy --views front,l34,r34,side,back,top \
     --res 900 --samples 64 --out ../renders/wip/ace
Views: front, l34 (3/4 showing the printer's LEFT side), r34, side (left profile), rside, back,
       top (high), hero (the device hero angle), and close-ups: door, screen, ace, rear.
Extra: --light off  (chamber light off), --blend path (render an existing .blend instead of building)
"""
import sys, os, math, argparse, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy

VIEWS = {
    # name: (turntable angle, elevation, focal, target z (m), dist, ortho_scale or None)
    "front": (0, 4, 120, 0.36, 5.2, None),
    "l34": (35, 12, 85, 0.37, 3.4, None),
    "r34": (-35, 12, 85, 0.37, 3.4, None),
    "side": (90, 4, 120, 0.36, 5.2, None),
    "rside": (-90, 4, 120, 0.36, 5.2, None),
    "back": (180, 8, 120, 0.36, 5.2, None),
    "top": (30, 45, 85, 0.40, 3.6, None),
    "hero": (-28, 10, 85, 0.36, 3.4, None),
    "door": (15, 6, 85, 0.22, 1.6, None),
    "screen": (20, 10, 85, 0.52, 0.9, None),
    "ace": (25, 18, 85, 0.58, 1.5, None),
    "rear": (160, 15, 85, 0.40, 2.2, None),
    # camera matches for the comparison sheet (approximate ref camera angles)
    "cmp_front": (0, 2, 135, 0.355, 6.0, None),          # s1combo_front_official_1000px
    "cmp_fr": (-32, 9, 85, 0.36, 3.6, None),            # s1combo_front_right_official_1900px
    "cmp_fl_real": (27, 24, 35, 0.40, 1.55, None),      # community s1combo_front_left34_hipsterpixel
    "cmp_rear": (180, 6, 85, 0.36, 3.6, None),          # community s1combo_rear_straight_3dwithus
    "cmp_high": (-38, 33, 85, 0.40, 3.6, None),         # s1combo_high_front_right_official_1900px
}


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--modules", default="body,interior,ace")
    p.add_argument("--proxy", action="store_true")
    p.add_argument("--views", default="front,l34,r34,side,back,top")
    p.add_argument("--res", type=int, default=900)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--out", default=os.path.join(HERE, "..", "renders", "wip", "test"))
    p.add_argument("--light", default="on")
    p.add_argument("--blend", default=None)
    p.add_argument("--ss", type=int, default=1, help="supersample + Lanczos/sharpen via post.py")
    return p.parse_known_args(argv)[0]


a = args()
a.out = os.path.abspath(a.out)   # Blender resolves relative render paths differently from OIIO
if a.blend:
    bpy.ops.wm.open_mainfile(filepath=a.blend)
else:
    import build_kobra
    build_kobra.build([m for m in a.modules.split(",") if m], a.proxy)
from kobra import rig, materials, look
look.apply()   # look-dev v2 (idempotent; the .blend may predate it)
rig.setup_render(a.res * a.ss, a.res * a.ss, a.samples)
materials.set_chamber_light(a.light == "on")
os.makedirs(a.out, exist_ok=True)
for v in a.views.split(","):
    ang, elev, focal, tz, dist, _ = VIEWS[v]
    rig.set_turntable(ang)
    rig.setup_camera(elev_deg=elev, focal=focal, target=(0, 0, tz), dist=dist)
    path = os.path.join(a.out, f"{v}.png")
    rig.render_still(path)
    if a.ss > 1:
        import post
        post.save_u8(path, post.finish(post.load(path), a.res, a.res, sharpen=0.25))
    print("[render]", v)
