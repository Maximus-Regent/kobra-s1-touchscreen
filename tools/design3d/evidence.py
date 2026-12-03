"""1:1 hero evidence from panel screenshots (design lead).

python3 evidence.py <master_dir> <out_dir> <shot.png>[:frame[:variant[:empty]]] ...
  frame/variant/empty: what the hero should show (e.g. shot.png:0:light_on:4  -> frame 0, light on, slot 4 empty).
  If a frame is given, the hero crop is compared with the exact LVGL composite of the master frame
  (tools/heroimg.py: LVGL 9's exact blend maths), which proves the panel draws it 1:1 (no scaling, no colour change).

Writes for each shot:  <name>_hero_1x.png  (the 320x428 hero rect exactly as the panel shows it)
                       <name>_hero_3x.png  (nearest-neighbour 3x, for judging pixels on a desktop monitor)
                       <name>_full.png     (copy of the full 800x480 screenshot)
and prints max/mean |panel - expected| per shot.
"""
import sys, os, json
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heroimg

X, Y, W, H = 104, 52, 320, 428
SLOTS = {1: 0xFFFFFF, 2: 0x9EA6B4, 3: 0x212721, 4: 0x0086D6}   # the printer's gate_color values


def expected(master, frame, variant, empty):
    """Exact LVGL composite (heroimg.py): base, empty-bay patches for the empty runs, additive masks."""
    return heroimg.expected(master, frame, variant, SLOTS, empty)


def main():
    master, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for spec in sys.argv[3:]:
        parts = spec.split(":")
        # Windows drive letters ("C:/...") would split too: re-join a 1-letter first part
        if len(parts[0]) == 1 and len(parts) > 1:
            parts = [parts[0] + ":" + parts[1]] + parts[2:]
        path = parts[0]
        name = os.path.splitext(os.path.basename(path))[0].replace("design3d-", "")
        shot = Image.open(path).convert("RGB")
        if shot.size != (800, 480):
            print(name, "unexpected size", shot.size)
            continue
        hero = shot.crop((X, Y, X + W, Y + H))
        hero.save(os.path.join(out, f"{name}_hero_1x.png"))
        hero.resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(out, f"{name}_hero_3x.png"))
        shot.save(os.path.join(out, f"{name}_full.png"))
        if len(parts) > 1 and parts[1] != "":
            frame = int(parts[1])
            variant = parts[2] if len(parts) > 2 and parts[2] else "light_on"
            empty = {int(e) for e in parts[3].split(",")} if len(parts) > 3 and parts[3] else set()
            e = expected(master, frame, variant, empty).astype(int)
            d = np.abs(np.asarray(hero).astype(int) - e).max(axis=2)
            print(f"{name}: frame {frame} {variant} empty={sorted(empty)}  max {d.max()}  mean {d.mean():.3f}"
                  f"  px>2: {int((d > 2).sum())}")
        else:
            print(f"{name}: cropped")


main()
