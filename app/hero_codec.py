"""Native LZ4 blocks and filament mask expansion for Home hero assets."""
import ctypes as c
from functools import lru_cache
import os
from pathlib import Path
import zlib


BASE_EXT = {'xrgb8888': 'raw', 'xrgb8888-zlib': 'z', 'xrgb8888-lz4': 'lz4'}


def encoded_limit(size, codec):
    return size + (size // 255 + 16 if codec == 'lz4' else 4096)


def frame_crc(row, variant, codec):
    if codec != 'lz4':
        return None
    value = (row.get('crc32') or {}).get(variant)
    if type(value) is not int or not 0 <= value <= 0xffffffff:
        raise ValueError(f'missing or invalid LZ4 CRC for frame {row["index"]}, {variant}')
    return value


def verify_crc(encoded, expected):
    if zlib.crc32(encoded) != expected:
        raise ValueError('LZ4 frame CRC mismatch')


@lru_cache(maxsize=1)
def library():
    path = os.environ.get('KOBRA_HERO_CODEC_LIB') or Path(__file__).with_name('libhero_codec.so')
    try:
        lib = c.CDLL(str(path))
        decode, encode, expand = lib.kobra_lz4_decode, lib.kobra_lz4_encode, lib.kobra_expand_mask
    except (OSError, AttributeError):
        return None
    for fn in (decode, encode):
        fn.argtypes = [c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t]
        fn.restype = c.c_int
    expand.argtypes = [c.c_void_p, c.c_void_p, c.c_uint, c.c_uint, c.c_int]
    expand.restype = None
    return lib


def decode(src, size, dst, expected):
    lib = library()
    if lib is None or lib.kobra_lz4_decode(src, size, dst, expected):
        raise ValueError('invalid LZ4 block or missing hero codec')


def encode_block(pixels):
    lib = library()
    if lib is None:
        raise ValueError('missing hero codec')
    target = c.create_string_buffer(encoded_limit(len(pixels), 'lz4'))
    src = (c.c_uint8 * len(pixels)).from_buffer(pixels)
    size = lib.kobra_lz4_encode(src, len(pixels), target, len(target))
    if not size:
        raise ValueError('cannot encode LZ4 block')
    return target.raw[:size]
