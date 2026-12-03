"""Build the Kobra S1 Combo scene from scratch and save kobra_s1_combo.blend.

Run:  blender -b -P build_kobra.py -- [--modules body,interior,ace] [--out path.blend] [--proxy]
Modules not listed (or not yet written) are skipped; --proxy fills missing S1/ACE with grey blocks.
"""
import sys, os, importlib, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy

ALL = ["body", "interior", "ace"]


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--modules", default=",".join(ALL))
    p.add_argument("--out", default=os.path.join(HERE, "kobra_s1_combo.blend"))
    p.add_argument("--proxy", action="store_true")
    p.add_argument("--nosave", action="store_true")
    return p.parse_known_args(argv)[0]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build(modules, proxy=False):
    reset()
    from kobra import common, materials, rig
    for m in [common, materials, rig]:
        importlib.reload(m)
    for c in ["PRINTER_BODY", "PRINTER_INTERIOR", "ACE_PRO", "SPOOLS", "PTFE", "RIG"]:
        common.collection(c)
    common.root()
    materials.build_all()
    built = []
    for name in modules:
        try:
            mod = importlib.import_module(f"kobra.{name}")
            importlib.reload(mod)
        except ModuleNotFoundError as e:
            if e.name == f"kobra.{name}":
                print(f"[build] module {name} not present, skipped")
                continue
            raise
        mod.build()
        built.append(name)
    if proxy:
        from kobra import proxy as px
        importlib.reload(px)
        px.build(skip=built)
    rig.setup_world()
    rig.setup_lights()
    rig.link_glass_exclusions()
    rig.setup_floor()
    rig.setup_camera()
    rig.setup_render()
    # look-dev layer: materials + studio upgrades on top of the modules
    from kobra import look
    importlib.reload(look)
    look.apply()
    return built


if __name__ == "__main__":
    a = args()
    built = build([m for m in a.modules.split(",") if m], a.proxy)
    print("[build] built:", built)
    if not a.nosave:
        bpy.ops.wm.save_as_mainfile(filepath=a.out, compress=True)
        print("[build] saved", a.out)
