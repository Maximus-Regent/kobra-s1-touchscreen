#!/usr/bin/env python3
"""Bake Inter's tabular digit cmap for tiny_ttf. Requires fontTools.

Run from any directory with the original (or previously processed) bundled
Inter files in app/fonts. Non-digit mappings and typography tables stay intact.
"""

from io import BytesIO
from pathlib import Path
from string import digits

from fontTools.ttLib import TTFont


def bake(path):
    original = path.read_bytes()
    font = TTFont(BytesIO(original), recalcTimestamp=False)
    gsub = font['GSUB'].table
    alternates = {}
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag == 'tnum':
            for index in record.Feature.LookupListIndex:
                for subtable in gsub.LookupList.Lookup[index].SubTable:
                    alternates.update(subtable.mapping)
    cmap = font.getBestCmap()
    for char in digits:
        code = ord(char)
        glyph = cmap[code]
        replacement = alternates.get(glyph, glyph)
        if replacement not in alternates.values():
            raise ValueError(f'{path.name} has no tabular figure for {char}')
        for table in font['cmap'].tables:
            if table.isUnicode():
                table.cmap[code] = replacement
    advance = font['hmtx'].metrics
    if {advance[cmap[ord(char)]][0] for char in digits} != {advance[cmap[0x2007]][0]}:
        raise ValueError(f'{path.name} needs matching digit and figure-space advances')

    baked = BytesIO()
    font.save(baked)
    if baked.getvalue() != original:
        path.write_bytes(baked.getvalue())


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    for weight in ('Medium', 'SemiBold', 'ExtraBold'):
        bake(root / 'app' / 'fonts' / f'Inter-{weight}.ttf')
