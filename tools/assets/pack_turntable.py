"""Convert numbered PNGs to raw LVGL frame packs on the build machine."""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image


def pack(directory, output, width, height, pixel_format, background, step, expected_frames=None):
    if min(width, height, step) <= 0:
        raise ValueError("Width, height and step must be positive")
    paths = sorted(directory.glob("f[0-9][0-9][0-9].png"))
    if not paths:
        raise ValueError(f"No numbered PNG frames in {directory}")
    count = len(paths) if expected_frames is None else expected_frames
    if [path.name for path in paths] != [f"f{index:03d}.png" for index in range(count)]:
        raise ValueError(f"Expected {count} consecutive frames starting at f000.png")
    paths = paths[::step]
    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / output.name
        with staged.open("wb") as pack_file:
            for path in paths:
                with Image.open(path) as png:
                    rgba = png.convert("RGBA")
                if rgba.size != (width, height):
                    raise ValueError(f"{path} has size {rgba.size}, expected {(width, height)}")
                if pixel_format == "argb8888":
                    pack_file.write(rgba.tobytes("raw", "BGRA"))
                    continue
                rgb = Image.new("RGB", rgba.size, background)
                rgb.paste(rgba, mask=rgba.getchannel("A"))
                if pixel_format == "xrgb8888":
                    pack_file.write(rgb.convert("RGBA").tobytes("raw", "BGRA"))
                elif pixel_format == "rgb888":
                    pack_file.write(rgb.tobytes("raw", "BGR"))
                else:
                    values = np.asarray(rgb, dtype=np.uint16)
                    packed = ((values[:, :, 0] >> 3) << 11) | ((values[:, :, 1] >> 2) << 5) | (values[:, :, 2] >> 3)
                    pack_file.write(packed.astype("<u2", copy=False).tobytes())
            pack_file.flush()
            os.fsync(pack_file.fileno())
        staged.replace(output)
    print(f"{output}: {len(paths)} frames, {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=304)
    parser.add_argument("--height", type=int, default=404)
    parser.add_argument("--format", choices=("argb8888", "xrgb8888", "rgb888", "rgb565"), default="argb8888")
    parser.add_argument("--background", default="#101318", help="Matte color for formats without alpha")
    parser.add_argument("--step", type=int, default=1)
    parser.add_argument("--expected-frames", type=int, help="Number of PNGs before applying --step")
    args = parser.parse_args()
    pack(args.source, args.output, args.width, args.height, args.format, args.background,
         args.step, args.expected_frames)
