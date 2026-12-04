#!/usr/bin/env python3
"""Build the filename fonts from the pinned Noto variable TTFs (see NOTICE.md)."""

import argparse
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont


RANGES = {
    'Arabic': ((0x600, 0x6ff), (0x750, 0x77f), (0x8a0, 0x8ff), (0xfb50, 0xfdff), (0xfe70, 0xfefc)),
    'Hebrew': ((0x590, 0x5ff), (0xfb1d, 0xfb4f)),
}


def build(source, output, script):
    font = instantiateVariableFont(TTFont(source, recalcTimestamp=False), {'wdth': 100, 'wght': 500})
    options = subset.Options()
    # tiny_ttf uses the Unicode cmap and outlines. Contextual Arabic forms are
    # resolved before passing text to LVGL, which does not apply OpenType layout.
    options.drop_tables += ['GDEF', 'GPOS', 'GSUB']
    options.hinting = False
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes={cp for first, last in RANGES[script] for cp in range(first, last + 1)})
    sub.subset(font)
    for name_id in (1, 4, 6, 16):
        name = f'Kobra Filename {script}'
        font['name'].setName(name.replace(' ', '') if name_id == 6 else name, name_id, 3, 1, 0x409)
    font.save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arabic', type=Path)
    parser.add_argument('hebrew', type=Path)
    args = parser.parse_args()
    output = Path(__file__).resolve().parents[2] / 'app' / 'fonts'
    for script in RANGES:
        build(getattr(args, script.lower()), output / f'Filename-{script}.ttf', script)


if __name__ == '__main__':
    main()
