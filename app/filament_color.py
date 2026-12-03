"""Perceptual comparison of slicer and ACE sRGB filament colors."""

from functools import lru_cache
from math import atan2, cos, degrees, exp, hypot, radians, sin, sqrt


def dark_tube(color):
    if color is None:
        return False
    channels = color >> 16, (color >> 8) & 255, color & 255
    return max(channels) + min(channels) < 153


@lru_cache(maxsize=32)
def _lab(color):
    rgb = [(color >> shift & 255) / 255 for shift in (16, 8, 0)]
    r, g, b = (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb)
    xyz = ((.4124564 * r + .3575761 * g + .1804375 * b) / .95047,
           .2126729 * r + .7151522 * g + .0721750 * b,
           (.0193339 * r + .1191920 * g + .9503041 * b) / 1.08883)
    k = 6 / 29
    x, y, z = (v ** (1 / 3) if v > k ** 3 else v / (3 * k ** 2) + 4 / 29 for v in xyz)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def delta_e_2000(lab1, lab2):
    """CIEDE2000 with unit lightness, chroma and hue factors."""
    l1, a1, b1 = lab1
    l2, a2, b2 = lab2
    c = (hypot(a1, b1) + hypot(a2, b2)) / 2
    g = .5 * (1 - sqrt(c ** 7 / (c ** 7 + 25 ** 7)))
    a1, a2 = (1 + g) * a1, (1 + g) * a2
    c1, c2 = hypot(a1, b1), hypot(a2, b2)
    h1, h2 = degrees(atan2(b1, a1)) % 360, degrees(atan2(b2, a2)) % 360
    dh = h2 - h1
    if c1 * c2 == 0:
        dh, h = 0, h1 + h2
    elif abs(dh) <= 180:
        h = (h1 + h2) / 2
    else:
        dh += -360 if dh > 0 else 360
        h = (h1 + h2 + (360 if h1 + h2 < 360 else -360)) / 2
    mean_l, mean_c = (l1 + l2) / 2, (c1 + c2) / 2
    t = (1 - .17 * cos(radians(h - 30)) + .24 * cos(radians(2 * h))
         + .32 * cos(radians(3 * h + 6)) - .20 * cos(radians(4 * h - 63)))
    sl = 1 + .015 * (mean_l - 50) ** 2 / sqrt(20 + (mean_l - 50) ** 2)
    sc, sh = 1 + .045 * mean_c, 1 + .015 * mean_c * t
    rotation = (-2 * sqrt(mean_c ** 7 / (mean_c ** 7 + 25 ** 7))
                * sin(radians(60 * exp(-((h - 275) / 25) ** 2))))
    lightness = (l2 - l1) / sl
    chroma = (c2 - c1) / sc
    hue = 2 * sqrt(c1 * c2) * sin(radians(dh / 2)) / sh
    return sqrt(lightness ** 2 + chroma ** 2 + hue ** 2 + rotation * chroma * hue)


@lru_cache(maxsize=32)
def colors_match(wanted, loaded):
    # UI tolerance for a close visual match. Keep the planner's assignment policy separate.
    return wanted == loaded or delta_e_2000(_lab(wanted), _lab(loaded)) < 15
