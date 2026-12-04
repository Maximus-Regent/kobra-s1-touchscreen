"""Read the optional pose-grouped overlays for a bundled Home hero pack."""
import os
from struct import Struct
from zlib import crc32


PACK_NAME = 'overlays.pack'
MAGIC = b'KOBRAOV1'
# Per frame, light off then light on. Each record contains patch, mask, gain, UV.
ROW = Struct('<III')  # Absolute byte offset, record length, CRC32.


def pack_header(pack_id):
    if not isinstance(pack_id, str) or len(pack_id) != 64:
        raise ValueError('invalid hero overlay pack ID')
    identity = bytes.fromhex(pack_id)
    if len(identity) != 32:
        raise ValueError('invalid hero overlay pack ID')
    return MAGIC + identity


class OverlayPack:
    def __init__(self, source, pack_id, count):
        prefix = pack_header(pack_id)
        table_length = count * 2 * ROW.size
        data_start = len(prefix) + table_length
        header = source.read(data_start)
        if len(header) != data_start or not header.startswith(prefix):
            raise ValueError('invalid hero overlay pack header')
        self.rows = header[len(prefix):]
        offset = data_start
        for start, length, _ in ROW.iter_unpack(self.rows):
            if start != offset:
                raise ValueError('noncontiguous hero overlay pack')
            offset += length
        self.source = source
        self.fd = source.fileno()
        if offset != os.fstat(self.fd).st_size:
            raise ValueError('invalid hero overlay pack length')

    def read(self, index, light, sizes):
        offset, length, checksum = ROW.unpack_from(self.rows, (index * 2 + light) * ROW.size)
        if length != sum(sizes):
            raise ValueError('hero overlay record disagrees with manifest')
        data = os.pread(self.fd, length, offset)
        if len(data) != length or crc32(data) != checksum:
            raise ValueError('invalid hero overlay record')
        view = memoryview(data)
        start = 0
        layers = []
        for size in sizes:
            end = start + size
            layers.append(view[start:end] if size else None)
            start = end
        return layers
