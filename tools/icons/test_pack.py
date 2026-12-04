#!/usr/bin/env python3
"""Decode both icon packs and compare the resulting pixels to every PNG."""
import json
from pathlib import Path

from PIL import Image

from build_spools import SIZES

ROOT = Path(__file__).resolve().parent


def decode(stem, bytes_per_pixel, previews):
    index = json.loads((ROOT / f"{stem}.json").read_text(encoding="utf-8"))
    pack = (ROOT / f"{stem}.pack").read_bytes()
    assert index.keys() <= previews.keys(), f"{stem}: missing preview PNGs"
    expected_offset = 0
    for name, entry in index.items():
        offset, width, height, stride = (entry[key] for key in ("off", "w", "h", "stride"))
        canvas = int(name.rsplit("_", 1)[1])
        assert (width, height) == (canvas, canvas), name
        assert offset == expected_offset and stride == width * bytes_per_pixel, (stem, name)
        expected_offset += stride * height
        data = pack[offset:expected_offset]
        assert len(data) == stride * height, (stem, name)
        if bytes_per_pixel == 1:
            image = Image.new("RGBA", (width, height), "white")
            image.putalpha(Image.frombytes("L", (width, height), data))
        else:
            image = Image.frombytes("RGBA", (width, height), data, "raw", "BGRA")
        with Image.open(previews[name]) as png:
            assert png.mode == "RGBA" and png.size == image.size, name
            assert png.tobytes() == image.tobytes(), (stem, name)
            *rgb, (clear, peak) = png.getextrema()
            assert rgb == [(255, 255)] * 3 and clear == 0, name
            # A 1.5 px diagonal can straddle every pixel it crosses.
            assert peak >= (224 if canvas == 16 else 255), name
    assert expected_offset == len(pack), f"{stem}: unexpected trailing bytes"
    return len(index), len(pack)


def main():
    previews = {path.stem: path for path in (ROOT / "png").glob("*.png")}
    assert previews, "No preview PNGs"
    for stem, bytes_per_pixel in (("icons", 1), ("icons_argb", 4)):
        count, size = decode(stem, bytes_per_pixel, previews)
        print(f"{stem}.pack: {count} bitmaps, {size:,} bytes, all PNG pixels match")

    a8 = json.loads((ROOT / "icons.json").read_text(encoding="utf-8"))
    argb = json.loads((ROOT / "icons_argb.json").read_text(encoding="utf-8"))
    assert a8.keys() == argb.keys()
    assert {"files_48", "unplug_24", "check_16", "sort_az_24"} <= a8.keys()
    for size in (24, 28):
        left, right, down = (
            Image.open(previews[f"{name}_{size}"]).getchannel("A") for name in ("back", "fwd", "down"))
        assert left.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes() == right.tobytes()
        assert left.transpose(Image.Transpose.ROTATE_90).tobytes() == down.tobytes()

    spools = (ROOT / "spools.pack").read_bytes()
    start = 0
    for size in SIZES:
        area = size * size
        mask = Image.frombytes("L", (size, size), spools[start + 2 * area:start + 3 * area])
        assert mask.getextrema() == (0, 255), size
        assert mask.tobytes() == mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes(), size
        assert mask.tobytes() == mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes(), size
        start += 10 * area
    assert start == len(spools)


if __name__ == "__main__":
    main()
