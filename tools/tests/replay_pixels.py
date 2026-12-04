"""Pixel comparisons for host scanout replays."""


# Logical, unrotated XRGB8888 coordinates. Preserve the adjacent
# temperature readouts and Light button when ignoring minute changes.
TOPBAR_CLOCK = (526, 16, 650, 52)


def clock_overlap(rect, *, rotated=False):
    x0, y0, x1, y1 = rect
    left, top, right, bottom = TOPBAR_CLOCK
    if rotated:
        left, top, right, bottom = 800 - right, 480 - bottom, 800 - left, 480 - top
    x0, y0, x1, y1 = max(x0, left), max(y0, top), min(x1, right), min(y1, bottom)
    if x0 < x1 and y0 < y1:
        return x0, y0, x1, y1
    return None


def mask_topbar_clock(pixels, rect=(0, 0, 800, 480), *, stride=800 * 4, rotated=False):
    """Zero the clock in a replay sample, with rotated=True for 180° scanout."""
    overlap = clock_overlap(rect, rotated=rotated)
    if overlap is None:
        return pixels
    left, top, right, bottom = overlap
    masked = bytearray(pixels)
    blank = bytes((right - left) * 4)
    for y in range(top, bottom):
        start = (y - rect[1]) * stride + (left - rect[0]) * 4
        masked[start:start + len(blank)] = blank
    return bytes(masked)
