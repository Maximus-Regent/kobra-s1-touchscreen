"""Generate eight deterministic 136x96 RGBA PNG thumbnails."""

from pathlib import Path
import struct
import zlib

WIDTH, HEIGHT = 136, 96


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def thumbnail(index, width=WIDTH, height=HEIGHT):
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            dx, dy = x * WIDTH // width - 68, y * HEIGHT // height - 48
            distance = dx * dx + dy * dy
            alpha = max(0, 255 - max(0, distance - 1830) // 3)
            stripe = (x * 2 + y * 3 + index * 9) % 31
            rows.extend((
                (x * 2 + index * 27) % 256,
                (y * 3 + index * 43) % 256,
                (stripe * 4 + index * 19 + 65) % 256,
                alpha,
            ))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "fixtures"
    folder.mkdir(exist_ok=True)
    for i in range(8):
        (folder / f"thumb{i}.png").write_bytes(thumbnail(i))
        (folder / f"frame{i}.png").write_bytes(thumbnail(i, 304, 404))
