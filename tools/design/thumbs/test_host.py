"""Exercise the Python decoder and render the converter's binary output in WSL."""

import argparse
import os
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import thumbs


HERE = Path(__file__).resolve().parent
SIZES = ((136, 136), (200, 96))
WELL = "111316"
OUTSIDE = "1c1f24"
RADIUS = 8
ZOOM = 4
LABELS = {"area": "Area", "lanczos": "Lanczos", "lanczos-unsharp": "Lanczos + unsharp 0.3"}


def _preview(path, w, h):
    blob = path.read_bytes()
    header = thumbs.HEADER.unpack_from(blob)
    assert header == (0x19, 0x11, 0, w, h, w * 4, 0), header
    pixels = blob[thumbs.HEADER.size:]
    assert len(pixels) == w * h * 4
    image = Image.frombytes("RGB", (w, h), pixels, "raw", "BGRX")
    assert image.getpixel((0, 0)) == (28, 31, 36)
    return image


def _verify_decoders(paths):
    for path in paths:
        png, info = thumbs._read_png(path)
        decoded = thumbs.decode_python(png, info)
        with Image.open(path) as reference:
            assert bytes(decoded) == reference.convert("RGBA").tobytes("raw", "BGRA"), path.name


def _verify_small(directory):
    src, dst = directory / "small.png", directory / "small.bin"
    source = Image.new("RGBA", (21, 15), (255, 0, 0, 0))
    source.paste((250, 110, 50, 255), (10, 7, 11, 8))
    source.paste((255, 0, 0, 8), (0, 0, 1, 1))
    source.paste((0, 200, 220, 128), (11, 7, 12, 8))
    source.save(src)
    _verify_decoders([src])
    thumbs.convert(src, dst, 8, 7, 0, "000000", OUTSIDE)
    blob = dst.read_bytes()
    image = Image.frombytes("RGB", (8, 7), blob[thumbs.HEADER.size:], "raw", "BGRX")
    assert image.getbbox() == (3, 3, 5, 4)
    assert image.getpixel((3, 3)) == (250, 110, 50)
    assert image.getpixel((4, 3)) == (0, 100, 110)

    old = thumbs.cache_path(directory, "a/small.png", 123, 8, 7, 0, WELL, OUTSIDE)
    kept = thumbs.cache_path(directory, "b/small.png", 123, 8, 7, 0, WELL, OUTSIDE)
    assert old != kept
    old.touch()
    kept.touch()
    assert thumbs.prune(directory, [thumbs.cache_prefix("b/small.png", 123)]) == 1
    assert kept.is_file() and dst.is_file()
    before = dst.read_bytes()
    try:
        thumbs.convert(kept, dst, 8, 7, 0, WELL, OUTSIDE)
    except ValueError:
        pass
    else:
        raise AssertionError("accepted invalid source")
    assert dst.read_bytes() == before


def _sheet(samples, previews):
    gutter, label_h, top = 24, 34, 76
    column = max(w for w, _ in SIZES) * ZOOM
    canvas_height = top + sum(len(samples) * (h * ZOOM + label_h + gutter) for _, h in SIZES)
    sheet = Image.new("RGB", (3 * column + 4 * gutter, canvas_height), "#1c1f24")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("DejaVuSans.ttf", 22)
    title = ImageFont.truetype("DejaVuSans-Bold.ttf", 24)
    for index, method in enumerate(thumbs.FILTERS):
        draw.text((gutter + index * (column + gutter) + column // 2, 36),
                  LABELS[method], font=title, fill="#ffffff", anchor="mm")
    y = top
    for w, h in SIZES:
        for sample in samples:
            draw.text((gutter, y), f"{sample.stem}  ·  {w} × {h}  ·  4× nearest neighbor",
                      font=font, fill="#b9bec6")
            for index, method in enumerate(thumbs.FILTERS):
                large = previews[sample, w, h, method].resize((w * ZOOM, h * ZOOM), Image.Resampling.NEAREST)
                x = gutter + index * (column + gutter) + (column - large.width) // 2
                sheet.paste(large, (x, y + label_h))
            y += h * ZOOM + label_h + gutter
    sheet.save(HERE / "compare_4x.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, default=HERE.parent / "evidence" / "src-thumbs")
    sample_dir = parser.parse_args().samples
    samples = sorted(sample_dir.glob("t?_plate_1.png"))
    if len(samples) != 3:
        parser.error("expected three PNGs named t0_plate_1.png through t2_plate_1.png")
    _verify_decoders(samples + sorted(sample_dir.glob("t?_plate_1_small.png")))
    output = HERE / "out"
    output.mkdir(exist_ok=True)
    previews = {}
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        work = Path(temp)
        _verify_small(work)
        for sample in samples:
            for w, h in SIZES:
                for method in thumbs.FILTERS:
                    os.environ["THUMBS_FILTER"] = method
                    stem = f"{sample.stem}_{w}x{h}_{method}"
                    binary = work / (stem + ".bin")
                    thumbs.convert(sample, binary, w, h, RADIUS, WELL, OUTSIDE)
                    image = _preview(binary, w, h)
                    image.save(output / (stem + ".png"))
                    if method == thumbs.DEFAULT_FILTER:
                        image.save(output / (stem + ".bmp"))
                    previews[sample, w, h, method] = image
    _sheet(samples, previews)
    print(f"Verified {len(previews)} conversions and wrote {HERE / 'compare_4x.png'}")


if __name__ == "__main__":
    main()
