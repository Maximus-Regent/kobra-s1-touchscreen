"""Host-side raw LZ4 blocks for the Home asset pipeline."""
import ctypes as c
from ctypes.util import find_library


class LZ4Blocks:
    def __init__(self):
        library = find_library("lz4")
        if not library:
            raise RuntimeError("Install liblz4 on the build host to process LZ4 assets")
        self.library = c.CDLL(library)
        self.library.LZ4_compressBound.argtypes = [c.c_int]
        self.library.LZ4_compressBound.restype = c.c_int
        self.library.LZ4_compress_HC.argtypes = [c.c_char_p, c.c_void_p, c.c_int, c.c_int, c.c_int]
        self.library.LZ4_compress_HC.restype = c.c_int
        self.library.LZ4_decompress_safe.argtypes = [c.c_char_p, c.c_void_p, c.c_int, c.c_int]
        self.library.LZ4_decompress_safe.restype = c.c_int

    def compress(self, pixels):
        capacity = self.library.LZ4_compressBound(len(pixels))
        if capacity <= 0:
            raise ValueError("invalid LZ4 source length")
        output = c.create_string_buffer(capacity)
        size = self.library.LZ4_compress_HC(pixels, output, len(pixels), capacity, 9)
        if size <= 0:
            raise ValueError("could not encode LZ4 block")
        return output.raw[:size]

    def decompress(self, payload, expected):
        capacity = self.library.LZ4_compressBound(expected)
        if not 0 < len(payload) <= capacity:
            raise ValueError("invalid LZ4 block length")
        output = c.create_string_buffer(expected)
        if self.library.LZ4_decompress_safe(payload, output, len(payload), expected) != expected:
            raise ValueError("invalid LZ4 block")
        return output.raw
