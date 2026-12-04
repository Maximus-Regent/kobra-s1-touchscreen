"""Geometry shared by the Files display and its background thumbnail converter."""


WIDTH, HEIGHT, BAND, RADIUS = 200, 100, 32, 8
WELL, OUTSIDE = 0x111316, 0x1C1F24


class FallbackPaused(Exception):
    """The file page changed or input arrived while a tile was in progress."""
