"""Compare all row kernels with reference XRGB8888 results."""
import argparse
import ctypes as ct
from pathlib import Path
import random


def check(library):
    rng = random.Random(472)
    lib = ct.CDLL(str(library))
    lib.fx_slide_row.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_char_p, *([ct.c_uint] * 4)]
    lib.fx_fade_row.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_char_p, ct.c_uint, ct.c_uint]
    lib.fx_slide_row.restype = lib.fx_fade_row.restype = None
    for width in (17, 696, 800):
        size = width * 4
        a, b = (rng.randbytes(size) for _ in range(2))
        out = ct.create_string_buffer(size + 16)
        for reverse in (False, True):
            for bursts in (False, True):
                for shift in (0, 1, 15, 16, width // 2, width - 1, width):
                    moved = shift * 4
                    remain = size - moved
                    expected = a[moved:] + b[:moved] if reverse else b[remain:] + a[:remain]
                    for offset in (0, 4, 8, 12):
                        out.raw = b'\x9d' * (size + 16)
                        lib.fx_slide_row(ct.byref(out, offset), a, b, width, shift, reverse, bursts)
                        assert out[offset:offset + size] == expected
                        assert out[:offset] == b'\x9d' * offset
                        assert out[offset + size:] == b'\x9d' * (16 - offset)
        for alpha in (0, 1, 63, 127, 128, 191, 255, 256):
            lib.fx_fade_row(out, a, b, size, alpha)
            expected = bytes((x * (256 - alpha) + y * alpha + 128) >> 8 for x, y in zip(a, b))
            assert out[:size] == expected
    print('XRGB8888 slide and blend match the reference', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    check(parser.parse_args().library.resolve())
