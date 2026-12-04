"""Read the optional pose-grouped overlays for a bundled Home hero pack."""
from errno import ENOMEM
import logging
import os
from struct import Struct
from threading import Lock
import time
from zlib import crc32


PACK_NAME = 'overlays.pack'
MAGIC = b'KOBRAOV1'
# Per frame, light off then light on. Each record contains patch, mask, gain, UV.
ROW = Struct('<III')  # Absolute byte offset, record length, CRC32.
RECORD_WARNING_INTERVAL = 30
log = logging.getLogger(__name__)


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


class OverlayReader:
    """Retain the pack index and file between serialized Home frame reads."""

    def __init__(self, assets):
        self.assets = assets
        self.lock = Lock()
        self.epoch = 0
        self.pack = None
        self.closed = False
        self.unavailable = False
        self.warn_after = 0.

    @property
    def cached_bytes(self):
        with self.lock:
            return len(self.pack.rows) if self.pack is not None else 0

    def shed(self, *, close=False):
        with self.lock:
            self.epoch += 1
            self.closed = self.closed or close
            pack, self.pack = self.pack, None
        if pack is not None:
            pack.source.close()

    def _open(self):
        assets = self.assets
        if self.unavailable or assets.pack_id is None:
            return None
        try:
            source = (assets.root / PACK_NAME).open('rb', buffering=0)
            try:
                return OverlayPack(source, assets.pack_id, assets.count)
            except BaseException:
                source.close()
                raise
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as exc:
            if isinstance(exc, OSError) and exc.errno == ENOMEM:
                raise
            log.warning('Home overlay pack unavailable: %s', exc)
        self.unavailable = True
        return None

    def read(self, index, light, sizes, epoch):
        # The decoder owns the file during I/O. Shedding must never block on
        # storage or close an FD that the decoder could still pass to pread.
        with self.lock:
            if self.closed:
                return None
            pack, self.pack = self.pack, None
        if pack is None:
            pack = self._open()
            if pack is None:
                return None
        try:
            return pack.read(index, light, sizes)
        except (OSError, ValueError) as exc:
            if isinstance(exc, OSError) and exc.errno == ENOMEM:
                raise
            now = time.monotonic()
            if now >= self.warn_after:
                self.warn_after = now + RECORD_WARNING_INTERVAL
                log.warning('Home overlay record %d (light %s) unavailable: %s', index, light, exc)
            return None
        finally:
            with self.lock:
                retained = epoch == self.epoch and not self.closed
                if retained:
                    self.pack = pack
            if not retained:
                pack.source.close()
