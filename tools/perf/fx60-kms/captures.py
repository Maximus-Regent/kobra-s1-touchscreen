"""Create PNGs from the direct scanout aperture, excluding optical effects."""
from pathlib import Path
import sys

from PIL import Image, ImageDraw


def main(directory):
    full = directory / 'scanout-x400-y0.ppm'
    if full.is_file():
        with Image.open(full) as image:
            image.transpose(Image.Transpose.ROTATE_180).save(directory / 'scanout-x400.png')
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0)]
    scale = 12
    crop = Image.new('RGB', (390, 5 * 66), 'white')
    paint = ImageDraw.Draw(crop)
    for x in range(5):
        with Image.open(directory / f'scanout-x{x}-y0.ppm') as source:
            observed = [source.getpixel((i, 0)) for i in range(12)]
            assert observed == [colors[(x + i) % len(colors)] for i in range(12)], x
            paint.text((12, x * 66 + 26), f'SRC_X {x}', fill='black')
            pixels = source.crop((0, 0, 24, 4)).resize((24 * scale, 4 * scale), Image.Resampling.NEAREST)
            crop.paste(pixels, (95, x * 66 + 8))
    crop.save(directory / 'scanout-offsets.png')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
