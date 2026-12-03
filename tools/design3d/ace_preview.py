"""ACE Pro widget preview with LVGL 9's exact maths (design lead).
python3 ace_preview.py <ace_master_dir> <out.png> "<c1>,<c2>,<c3>,<c4>" [led_slot[:RRGGBB]] ...
colours: RRGGBB or '-' for an empty slot.  Several state specs separated by ' | ' make a vertical sheet."""
import sys, os, json
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from heroimg import mix24, runs


def load(d, f, mode):
    return np.asarray(Image.open(os.path.join(d, f)).convert(mode)).astype(np.int64)


def spool_tint(color):
    channels = [(color >> shift) & 255 for shift in (16, 8, 0)]
    lightness = (max(channels) + min(channels)) / 510
    if lightness >= 0.30:
        return color
    lifted = [min(255, channel + lift) for channel, lift in zip(channels, (0x2C, 0x2E, 0x32))]
    return int.from_bytes(bytes(lifted), 'big')


def compose(d, man, colours, led=None, led_col=0xFFFFFF, *, dark_lift=True):
    out = load(d, man["base"], "RGB")
    empty = {s for s in (1, 2, 3, 4) if colours[s - 1] is None}
    for r in runs(empty):
        p = man["empty_patches"].get(r)
        if p:
            px = load(d, p["file"], "RGBA")
            y, x, h, w = p["y"], p["x"], p["h"], p["w"]
            out[y:y + h, x:x + w] = mix24(px[..., :3], out[y:y + h, x:x + w], px[..., 3:4])
    layers = [(man["spool_masks"].get(str(slot)), spool_tint(color) if dark_lift else color)
              for slot, color in enumerate(colours, 1) if color is not None]
    if led:
        layers.append((man["leds"].get(str(led)), led_col))
    for m, col in layers:
        if not m:
            continue
        a = load(d, m["file"], "L")[..., None]
        c = np.array([(col >> k) & 255 for k in (16, 8, 0)])[None, None]
        y, x, h, w = m["y"], m["x"], m["h"], m["w"]
        dst = out[y:y + h, x:x + w]
        out[y:y + h, x:x + w] = mix24(np.minimum(255, dst + c), dst, (a * 255) >> 8)
    return out.astype(np.uint8)


if __name__ == "__main__":
    d, outp = sys.argv[1], sys.argv[2]
    man = json.load(open(os.path.join(d, "manifest.json")))
    states = " ".join(sys.argv[3:]).split("|")
    rows = []
    for st in states:
        parts = st.split()
        cols = [None if c == "-" else int(c, 16) for c in parts[0].split(",")]
        led, lc = None, 0xFFFFFF
        if len(parts) > 1:
            l = parts[1].split(":")
            led = int(l[0])
            lc = int(l[1], 16) if len(l) > 1 else 0xFFFFFF
        rows.append(compose(d, man, cols, led, lc))
    img = np.concatenate([np.pad(r, ((0, 4), (0, 0), (0, 0)), constant_values=40) for r in rows], 0)
    Image.fromarray(img).save(outp)
    print(outp, img.shape)
