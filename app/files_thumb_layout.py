"""Shared thumbnail geometry and native library bindings."""


WIDTH, HEIGHT, BAND, RADIUS = 200, 100, 32, 8
WELL, OUTSIDE = 0x111316, 0x1C1F24


class FallbackPaused(Exception):
    """The file page changed or input arrived while a tile was in progress."""


def bind_symbol(library, name, argtypes, restype):
    try:
        symbol = getattr(library, name)
    except (OSError, AttributeError) as error:
        raise AttributeError(f'{name}: {error}', name=name) from error
    symbol.argtypes = argtypes
    symbol.restype = restype
    return symbol
