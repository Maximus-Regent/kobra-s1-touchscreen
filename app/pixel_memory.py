"""Pixel storage whose residency follows its buffer references."""

import mmap
import zlib


def buffer(size):
    # Linux's anonymous shared mapping gives each allocation its own
    # shmem-backed VMA, distinct from the process allocator in smaps.
    return mmap.mmap(-1, size)


def fill(target, pixel):
    block = pixel * (4096 // len(pixel))
    for offset in range(0, len(target), len(block)):
        count = min(len(block), len(target) - offset)
        target[offset:offset + count] = block[:count]


def inflate(chunks, target):
    """Decode one zlib stream using at most 32 KiB of Python output at a time."""
    decoder = zlib.decompressobj()
    offset = 0
    for chunk in chunks:
        while chunk:
            data = decoder.decompress(chunk, min(32768, len(target) - offset + 1))
            end = offset + len(data)
            if end > len(target) or decoder.unused_data:
                raise ValueError('wrong zlib payload')
            target[offset:end] = data
            offset = end
            chunk = decoder.unconsumed_tail
    if offset != len(target) or not decoder.eof:
        raise ValueError('wrong zlib payload')
