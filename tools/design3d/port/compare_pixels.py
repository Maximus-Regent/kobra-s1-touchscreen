"""Quantify the displayed RGB differences and verify every benchmark PNG."""
import csv
from pathlib import Path

import numpy as np
import OpenImageIO as oiio


HERE = Path(__file__).resolve().parent
OLD = HERE.parents[2] / "project" / "model3d" / "renders"
BENCH = HERE / "bench"


def read(path):
    image = oiio.ImageBuf(str(path))
    pixels = image.get_pixels(oiio.UINT8)
    if pixels is None or image.has_error:
        raise ValueError(f"{path} {image.geterror()}")
    return pixels[..., :3].astype(np.float32)


def compare(label, first, second):
    delta = np.abs(first - second)
    print(f"{label}: MAE {delta.mean():.3f}/255, max {delta.max():.0f}/255, "
          f"pixels over 3/255 {100 * (delta.max(axis=2) > 3).mean():.2f}%")


def at_panel_size(pixels):
    return pixels.reshape(404, 3, 304, 3, 3).mean(axis=(1, 3))


for scale in ("1x", "2x"):
    name = f"hero_front_right_{scale}.png"
    compare(f"Mac 5.2 vs Windows 5.3, {scale}", read(OLD / name), read(HERE / "heroes" / name))

with (BENCH / "wall-vram.csv").open(encoding="utf-8", newline="") as file:
    cases = list(csv.DictReader(file))
assert len(cases) == 26 and len({case["png"] for case in cases}) == 26
for case in cases:
    rgb = read(BENCH / case["png"])
    assert rgb.shape == (int(case["height"]), int(case["width"]), 3), case
print(f"Verified {len(cases)} benchmark PNGs and their dimensions.")

low = read(BENCH / "912x1212_512spp_fixed_bounces8.png")
high = read(BENCH / "912x1212_512spp_fixed_bounces16.png")
compare("Bounce 8 vs 16 at 3×", low, high)
compare("Bounce 8 vs 16 at panel size", at_panel_size(low), at_panel_size(high))
for spp in (128, 256, 512):
    rgb = read(BENCH / f"912x1212_{spp}spp_adaptive.png")
    compare(f"3× adaptive {spp} vs fixed 512", rgb, high)
    compare(f"3× adaptive {spp} vs fixed 512 at panel size", at_panel_size(rgb), at_panel_size(high))
