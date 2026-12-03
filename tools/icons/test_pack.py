#!/usr/bin/env python3
"""Decode both icon packs and compare the resulting pixels to every PNG."""
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent


def decode(stem, bytes_per_pixel, previews):
    index = json.loads((ROOT / f"{stem}.json").read_text(encoding="utf-8"))
    pack = (ROOT / f"{stem}.pack").read_bytes()
    assert index.keys() == previews.keys(), f"{stem}: PNG names differ from manifest"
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
            assert peak >= (224 if name == 'chip-dark-winding_12' else 255), name
    assert expected_offset == len(pack), f"{stem}: unexpected trailing bytes"
    return len(index), len(pack)


def main():
    previews = {path.stem: path for path in (ROOT / "png").glob("*.png")}
    assert previews, "No preview PNGs"
    for stem, bytes_per_pixel in (("icons", 1), ("icons_argb", 4)):
        count, size = decode(stem, bytes_per_pixel, previews)
        print(f"{stem}.pack: {count} bitmaps, {size:,} bytes, all PNG pixels match")


if __name__ == "__main__":
    main()
