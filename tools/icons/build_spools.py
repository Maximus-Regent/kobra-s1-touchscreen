#!/usr/bin/env python3
"""Generate native-size spool shading and fixed-detail masks with Pillow."""
from math import atan2, cos, hypot, pi, sin
from pathlib import Path

from PIL import Image

SIZES = (28, 32, 40, 48, 56, 88)
SAMPLE = 16
WELL = (17, 19, 22)
S3 = (54, 59, 67)
HUB_RIM = (92, 98, 107)


def bake(size):
    extent = size * SAMPLE
    radius = (size - 1) / 2
    rim = 1.5 + (size >= 56) * .5
    shade, lift, coverage, flange, dark_flange, highlight = [
        Image.new("L", (extent, extent)) for _ in range(6)
    ]
    hub = Image.new("RGBA", (extent, extent))
    bore = radius * .19
    tick_axes = [(sin(a), -cos(a)) for a in (0, 2 * pi / 3, 4 * pi / 3)]
    for py in range(extent):
        for px in range(extent):
            x, y = (px + .5) / SAMPLE - size / 2, (py + .5) / SAMPLE - size / 2
            r = hypot(x, y)
            if r > radius:
                continue
            pt = px, py
            coverage.putpixel(pt, 255)
            light = cos(atan2(y, x) + 3 * pi / 4)
            value = 1 + .025 * light
            if r >= radius - rim:
                value = 1 + .18 * max(0, light) - .20 * max(0, -light)
                flange.putpixel(pt, 255)
            if r >= radius - 2:
                dark_flange.putpixel(pt, 255)
                if light >= cos(pi / 4):
                    highlight.putpixel(pt, 255)
            for winding, strength, lighter in ((.78, .06, 18), (.66, .10, 28), (.54, .06, 18)):
                distance = abs(r - winding * radius)
                if r < radius - rim and distance <= max(.35, size / 145):
                    value -= strength
                if r < radius - 2 and distance <= .5:
                    lift.putpixel(pt, lighter)
            shade.putpixel(pt, round(value * 200))
            if bore <= r < bore + 2:
                hub.putpixel(pt, (*HUB_RIM, 255))
            elif r < bore:
                tick = any(bore * .35 <= x * dx + y * dy <= bore * .35 + min(4, bore * .52)
                           and abs(x * dy - y * dx) <= min(1, bore * .21) for dx, dy in tick_axes)
                hub.putpixel(pt, (*(S3 if tick else WELL), 255))
    target = (size, size)
    # Average coverage over each output pixel without ringing at the rim or hub.
    shading = [layer.resize(target, Image.Resampling.BOX).tobytes()
               for layer in (shade, lift, coverage, flange, dark_flange, highlight)]
    fixed = hub.resize(target, Image.Resampling.BOX).tobytes()
    return b"".join(shading) + fixed


if __name__ == "__main__":
    output = Path(__file__).with_name("spools.pack")
    output.write_bytes(b"".join(bake(size) for size in SIZES))
    print(f"{output.name}: {len(SIZES)} sizes, {output.stat().st_size:,} bytes")
