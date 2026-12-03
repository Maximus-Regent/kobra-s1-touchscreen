"""Benchmark an eight-frame PNG LRU with one background decoder."""
import ctypes as ct
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import os
import time


class PngImage(ct.Structure):
    _fields_ = [('opaque', ct.c_void_p), ('version', ct.c_uint32),
                ('width', ct.c_uint32), ('height', ct.c_uint32),
                ('format', ct.c_uint32), ('flags', ct.c_uint32),
                ('colormap_entries', ct.c_uint32), ('warning_or_error', ct.c_uint32),
                ('message', ct.c_char * 64)]


class PngNeighborhood:
    def __init__(self, lv, directory, count, width, height, limit=8):
        self.lv = lv
        self.directory = directory
        self.count = count
        self.width, self.height = width, height
        self.limit = limit
        self.decoder = ct.CDLL('libpng16.so.16')
        self.decoder.png_image_begin_read_from_file.argtypes = (ct.POINTER(PngImage), ct.c_char_p)
        self.decoder.png_image_finish_read.argtypes = (ct.POINTER(PngImage), ct.c_void_p, ct.c_void_p, ct.c_int32,
                                                       ct.c_void_p)
        self.decoder.png_image_free.argtypes = (ct.POINTER(PngImage),)
        self.decoder.png_image_free.restype = None
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.decoded = OrderedDict()
        self.pending = None
        self.decode_ms = []

    def _decode(self, index):
        start = time.perf_counter_ns()
        png = PngImage(version=1)
        path = self.directory / f'f{index:03d}.png'
        try:
            if not self.decoder.png_image_begin_read_from_file(ct.byref(png), os.fsencode(path)):
                raise ValueError(png.message.decode(errors='replace'))
            if (png.width, png.height) != (self.width, self.height):
                raise ValueError(f'Unexpected PNG dimensions: {png.width}x{png.height}')
            png.format = 0x13  # PNG_FORMAT_BGRA
            pixels = (ct.c_uint8 * (self.width * self.height * 4))()
            if not self.decoder.png_image_finish_read(ct.byref(png), None, pixels, 0, None):
                raise ValueError(png.message.decode(errors='replace'))
        finally:
            self.decoder.png_image_free(ct.byref(png))
        return index, pixels, (time.perf_counter_ns() - start) / 1e6

    def _remember(self, result):
        index, pixels, elapsed = result
        self.decode_ms.append(elapsed)
        lv = self.lv
        source = lv.ffi.new('lv_image_dsc_t *')
        source.header.magic = 0x19
        source.header.cf = lv.COLOR_FORMAT.ARGB8888.value
        source.header.w = self.width
        source.header.h = self.height
        source.header.stride = self.width * 4
        source.data_size = len(pixels)
        source.data = lv.ffi.cast('uint8_t *', ct.addressof(pixels))
        self.decoded[index] = pixels, source
        while len(self.decoded) > self.limit:
            self.decoded.popitem(last=False)

    def warm(self, indices):
        for index in indices:
            self._remember(self._decode(index))

    def request(self, index, direction):
        if self.pending and self.pending.done():
            self._remember(self.pending.result())
            self.pending = None
        if index in self.decoded:
            self.decoded.move_to_end(index)
        if self.pending is None:
            for distance in range(4):
                neighbor = (index + distance * direction) % self.count
                if neighbor not in self.decoded:
                    self.pending = self.worker.submit(self._decode, neighbor)
                    break
        return self.decoded.get(index)
