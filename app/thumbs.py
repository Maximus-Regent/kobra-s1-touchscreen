"""Convert slicer thumbnails into opaque LVGL 9 XRGB8888 images."""

import os
import re
import struct
from pathlib import Path


HEADER = struct.Struct("<BBHHHHH")
MAGIC = 0x19
XRGB8888 = 0x11
MAX_PIXELS = 1024 * 1024
MAX_PNG_BYTES = 8 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PRINTER_FFMPEG = "/ac_lib/lib/third_bin/ffmpeg"
DEFAULT_FILTER = "area"
FILTERS = ("area", "lanczos", "lanczos-unsharp")
VISIBLE = re.compile(rb"[\x09-\xff]")
TRANSPARENT = re.compile(rb"\x00+")
PARTIAL = re.compile(rb"[\x01-\xfe]+")
CACHE_FILE = re.compile(r"[A-Za-z0-9.-]+-[0-9a-f]{16}_-?\d+_\d+x\d+_r\d+_[0-9a-f]{6}_[0-9a-f]{6}(?:_b\d+)?_v[123]\.bin")


PLATE_PREVIEW_ATTEMPTS = 3
PLATE_PREVIEW_STAGING = 'plate-preview.tmp'


class PlatePreviewDeferred(Exception):
    """The selected preview can be retried when there is room to decode it."""


def _png_dimensions(head):
    if len(head) == 24 and head[:16] == PNG_SIGNATURE + b'\0\0\0\rIHDR':
        width, height = struct.unpack_from('>II', head, 16)
        if 0 < width * height <= MAX_PIXELS and width <= 0x3FFF and height <= 0xFFFF:
            return width, height
    return None


def _plate_previews(archive, plate, wait, invalid_entry):
    """Rank a bounded set of size-eligible PNGs for the selected slicer plate."""
    from heapq import nlargest

    pattern = re.compile(rf'Metadata/{re.escape(plate)}(?:_[A-Za-z0-9-]+)*\.png$', re.I)
    default = f'Metadata/{plate}.png'.lower()

    def candidates():
        for entry in archive.infolist():
            if not pattern.fullmatch(entry.filename) or entry.file_size > 4 * MAX_PIXELS:
                continue
            wait()
            try:
                with archive.open(entry) as source:
                    dimensions = _png_dimensions(source.read(24))
            except invalid_entry:
                continue
            if dimensions is not None:
                width, height = dimensions
                yield (width * height, entry.filename.lower() == default), entry, dimensions

    return [item[1:] for item in nlargest(PLATE_PREVIEW_ATTEMPTS, candidates(), key=lambda item: item[0])]


def extract_plate_preview(archive, plate, path, wait, validate_plate=None):
    """Publish the first decodable preview atomically and return its dimensions."""
    try:
        with open(path, 'rb') as cached:
            dimensions = _png_dimensions(cached.read(24))
        if dimensions is not None:
            return dimensions
    except FileNotFoundError:
        pass

    import shutil
    import zipfile
    import zlib

    from thumb_cache import PngDecoder, admit_tint_safe_png

    invalid_entry = (zipfile.BadZipFile, EOFError, RuntimeError, zlib.error)
    entries = _plate_previews(archive, plate, wait, invalid_entry)
    if not entries:
        return None
    if validate_plate is None:
        try:
            decoder = PngDecoder()
        except (OSError, AttributeError):
            return None
        validate_plate = lambda validate: validate(decoder)

    directory = os.path.dirname(path)
    staging = os.path.join(directory, PLATE_PREVIEW_STAGING)

    def validate(decoder, entry, width, height):
        if decoder is None:
            return None
        overhead_kib = 512
        workspace_kib = (width * height * 4 + 1023) // 1024 + overhead_kib
        if not admit_tint_safe_png(workspace_kib):
            # Keep the largest eligible image pending on memory pressure so
            # a smaller image never becomes the persistent primary for this revision.
            raise PlatePreviewDeferred
        os.makedirs(directory, exist_ok=True)
        try:
            with archive.open(entry) as source, open(staging, 'wb') as target:
                shutil.copyfileobj(source, target, length=64 * 1024)
            decoded = decoder.decode_path(staging, overhead_kib=overhead_kib, admit=admit_tint_safe_png)
            if decoded is None:
                raise PlatePreviewDeferred
            dimensions = decoded[1:]
            del decoded
            os.replace(staging, path)
            return dimensions
        except (*invalid_entry, ValueError):
            return None
        finally:
            try:
                os.unlink(staging)
            except FileNotFoundError:
                pass

    for entry, (width, height) in entries:
        wait()
        dimensions = validate_plate(lambda decoder: validate(decoder, entry, width, height))
        if dimensions is not None:
            return dimensions
    return None


def _read_png(path):
    with open(path, "rb") as source:
        png = source.read(MAX_PNG_BYTES + 1)
    if len(png) < 33 or len(png) > MAX_PNG_BYTES or png[:16] != PNG_SIGNATURE + b"\0\0\0\rIHDR":
        raise ValueError("invalid or oversized PNG")
    info = struct.unpack_from(">IIBBBBB", png, 16)
    w, h = info[:2]
    if not (0 < w <= 0x3FFF and 0 < h <= 0xFFFF and w * h <= MAX_PIXELS):
        raise ValueError("PNG dimensions exceed the thumbnail limit")
    return png, info


def _unfilter(row, up, bpp, mode):
    if mode == 0:
        return
    if mode == 1:
        for i in range(bpp, len(row)):
            row[i] = (row[i] + row[i - bpp]) & 255
    elif mode == 2:
        # Add in two sets of alternating byte lanes, with room for each carry.
        mask = int.from_bytes(b"\xff\x00" * ((len(row) + 1) // 2), "little")
        a = int.from_bytes(row, "little")
        b = int.from_bytes(up, "little")
        low = ((a & mask) + (b & mask)) & mask
        high = (((a >> 8) & mask) + ((b >> 8) & mask)) & mask
        result = low | (high << 8)
        row[:] = result.to_bytes(len(row), "little")
    elif mode == 3:
        for i in range(bpp):
            row[i] = (row[i] + (up[i] >> 1)) & 255
        for i in range(bpp, len(row)):
            row[i] = (row[i] + ((row[i - bpp] + up[i]) >> 1)) & 255
    elif mode == 4:
        for i in range(bpp):
            row[i] = (row[i] + up[i]) & 255
        for i in range(bpp, len(row)):
            left, above, corner = row[i - bpp], up[i], up[i - bpp]
            da, db = above - corner, left - corner
            pa, pb, pc = abs(da), abs(db), abs(da + db)
            predictor = left if pa <= pb and pa <= pc else above if pb <= pc else corner
            row[i] = (row[i] + predictor) & 255
    else:
        raise ValueError("invalid PNG row filter")


def _to_bgra(raw, pixels, depth, color_type, palette, transparency):
    if color_type == 6 and depth == 8:
        bgra = bytearray(raw)
        bgra[0::4], bgra[2::4] = raw[2::4], raw[0::4]
        return bgra

    bgra = bytearray(b"\xff" * (pixels * 4))
    step = depth // 8
    if color_type == 2:
        bgra[0::4], bgra[1::4], bgra[2::4] = (raw[i * step::3 * step] for i in (2, 1, 0))
        if transparency:
            key = b"".join(v.to_bytes(step, "big") for v in struct.unpack(">HHH", transparency))
            for pixel in range(pixels):
                if raw[pixel * 3 * step:(pixel + 1) * 3 * step] == key:
                    bgra[pixel * 4 + 3] = 0
    elif color_type == 4:
        gray = raw[0::2 * step]
        bgra[0::4] = bgra[1::4] = bgra[2::4] = gray
        bgra[3::4] = raw[step::2 * step]
    elif color_type == 6:
        for target, channel in enumerate((2, 1, 0, 3)):
            bgra[target::4] = raw[channel * step::4 * step]
    else:
        # Packed samples have already been expanded to a byte per sample.
        if color_type == 3:
            if not palette or len(palette) % 3 or len(palette) > 768 or max(raw) >= len(palette) // 3:
                raise ValueError("invalid PNG palette")
            for target, channel in enumerate((2, 1, 0)):
                bgra[target::4] = raw.translate(palette[channel::3].ljust(256, b"\0"))
            bgra[3::4] = raw.translate(transparency.ljust(256, b"\xff"))
        else:
            gray = raw[::step] if depth >= 8 else raw.translate(
                bytes(i * 255 // ((1 << depth) - 1) for i in range(1 << depth)).ljust(256, b"\0")
            )
            bgra[0::4] = bgra[1::4] = bgra[2::4] = gray
            if transparency:
                sample, = struct.unpack(">H", transparency)
                if depth == 16:
                    key = transparency
                    for pixel in range(pixels):
                        if raw[pixel * 2:pixel * 2 + 2] == key:
                            bgra[pixel * 4 + 3] = 0
                elif sample < 256:
                    table = bytearray(b"\xff" * 256)
                    table[sample] = 0
                    bgra[3::4] = raw.translate(bytes(table))
    return bgra


def decode_python(png, info):
    """Decode PNG scanlines to straight-alpha BGRA, including Adam7 passes."""
    import zlib

    w, h, depth, color_type, compression, filtering, interlace = info
    channels_and_depths = {
        0: (1, (1, 2, 4, 8, 16)), 2: (3, (8, 16)), 3: (1, (1, 2, 4, 8)),
        4: (2, (8, 16)), 6: (4, (8, 16)),
    }
    channels, depths = channels_and_depths.get(color_type, (0, ()))
    if depth not in depths or compression or filtering or interlace not in (0, 1):
        raise ValueError("unsupported PNG header")
    idat = bytearray()
    palette = transparency = b""
    pos = 8
    while pos + 12 <= len(png):
        size, tag = struct.unpack_from(">I4s", png, pos)
        end = pos + 8 + size
        if end + 4 > len(png):
            raise ValueError("truncated PNG chunk")
        payload = memoryview(png)[pos + 8:end]
        if zlib.crc32(payload, zlib.crc32(tag)) != struct.unpack_from(">I", png, end)[0]:
            raise ValueError("invalid PNG chunk checksum")
        pos = end + 4
        if tag == b"IDAT":
            idat.extend(payload)
        elif tag == b"PLTE":
            palette = bytes(payload)
        elif tag == b"tRNS":
            transparency = bytes(payload)
        elif tag == b"IEND":
            break
    else:
        raise ValueError("missing PNG end marker")

    passes = ((0, 0, 1, 1),) if not interlace else (
        (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
        (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2),
    )
    bits = channels * depth
    bpp = max(1, bits // 8)
    layouts = []
    expected = 0
    for x, y, dx, dy in passes:
        columns, rows = len(range(x, w, dx)), len(range(y, h, dy))
        if columns and rows:
            stride = (columns * bits + 7) // 8
            layouts.append((x, y, dx, dy, columns, stride))
            expected += rows * (stride + 1)
    inflater = zlib.decompressobj()
    scanlines = inflater.decompress(idat, expected + 1)
    if len(scanlines) != expected or not inflater.eof or inflater.unused_data:
        raise ValueError("invalid PNG scanline data")

    raw = bytearray(w * h * bpp)
    pos = 0
    packed = (
        tuple(bytes((value >> shift) & ((1 << depth) - 1) for shift in range(8 - depth, -1, -depth))
              for value in range(256))
        if depth < 8 else None
    )
    for x, y, dx, dy, columns, stride in layouts:
        up = bytes(stride)
        for yy in range(y, h, dy):
            row = bytearray(scanlines[pos + 1:pos + 1 + stride])
            _unfilter(row, up, bpp, scanlines[pos])
            pos += stride + 1
            up = row
            samples = b"".join(map(packed.__getitem__, row))[:columns] if packed else row
            start = (yy * w + x) * bpp
            if dx == 1:
                raw[start:start + columns * bpp] = samples
            else:
                for channel in range(bpp):
                    raw[start + channel:(yy + 1) * w * bpp:dx * bpp] = samples[channel::bpp]
    return _to_bgra(raw, w * h, depth, color_type, palette, transparency)


def _geometry(w, h, radius):
    if not (0 < w <= 0x3FFF and 0 < h <= 0xFFFF and w * h <= MAX_PIXELS and radius >= 0):
        raise ValueError("invalid thumbnail dimensions or radius")


def _rgb(value):
    if isinstance(value, str):
        value = int(value.removeprefix("#"), 16)
    if not isinstance(value, int) or not 0 <= value <= 0xFFFFFF:
        raise ValueError("expected an RRGGBB color")
    return value


def _bgrx(value):
    return (_rgb(value) | 0xFF000000).to_bytes(4, "little")


def _alpha_box(alpha, width):
    first = VISIBLE.search(alpha)
    if first is None:
        return None
    y0 = first.start() // width
    y1 = (len(alpha) - 1 - VISIBLE.search(alpha[::-1]).start()) // width + 1
    x0, x1 = width, 0
    for row in range(y0 * width, y1 * width, width):
        scan = alpha[row:row + width]
        edge = VISIBLE.search(scan)
        if edge is not None:
            x0 = min(x0, edge.start())
            x1 = max(x1, width - VISIBLE.search(scan[::-1]).start())
    return x0, y0, x1, y1


def _crop_box(box, sw, sh, w, h):
    x0, y0, x1, y1 = box
    pad = (6 * max(x1 - x0, y1 - y0) + 99) // 100
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(sw, x1 + pad), min(sh, y1 + pad)
    cw, ch = x1 - x0, y1 - y0
    if cw <= w and ch <= h:
        return x0, y0, x1, y1
    if cw * h < ch * w:
        extent = min(sw, (ch * w + h - 1) // h)
        x0 = min(max(0, (x0 + x1 - extent) // 2), sw - extent)
        x1 = x0 + extent
    elif cw * h > ch * w:
        extent = min(sh, (cw * h + w - 1) // w)
        y0 = min(max(0, (y0 + y1 - extent) // 2), sh - extent)
        y1 = y0 + extent
    return x0, y0, x1, y1


def _flatten(pixels, source_width, box, well):
    x0, y0, x1, y1 = box
    pitch = source_width * 4
    crop = bytearray()
    for yy in range(y0 * pitch, y1 * pitch, pitch):
        crop.extend(pixels[yy + x0 * 4:yy + x1 * 4])
    alpha = crop[3::4]
    # Estimate the object's luma before flattening, with transparent pixels excluded.
    samples = range(0, len(crop), 64)
    weight = sum(crop[i + 3] for i in samples)
    if weight:
        luma = sum(crop[i + 3] * (19 * crop[i] + 183 * crop[i + 1] + 54 * crop[i + 2]) for i in samples)
        if luma < .2 * 255 * 256 * weight:
            gamma = bytes(round(255 * (channel / 255) ** .7) for channel in range(256))
            crop = crop.translate(gamma)
            crop[3::4] = alpha
            for index, opacity in enumerate(alpha):
                if opacity == 0:
                    continue
                i = index * 4
                luma = 19 * crop[i] + 183 * crop[i + 1] + 54 * crop[i + 2]
                deficit = 46 * 256 - luma
                if deficit > 0:
                    span = 255 * 256 - luma
                    for c in range(i, i + 3):
                        crop[c] += ((255 - crop[c]) * deficit + span - 1) // span
    for run in TRANSPARENT.finditer(alpha):
        a, b = run.span()
        crop[a * 4:b * 4] = well * (b - a)
    wb, wg, wr = well[:3]
    for run in PARTIAL.finditer(alpha):
        start, stop = run.span()
        for i in range(start * 4, stop * 4, 4):
            a = crop[i + 3]
            inverse = 255 - a
            crop[i] = (a * crop[i] + inverse * wb + 127) // 255
            crop[i + 1] = (a * crop[i + 1] + inverse * wg + 127) // 255
            crop[i + 2] = (a * crop[i + 2] + inverse * wr + 127) // 255
    crop[3::4] = b"\xff" * len(alpha)
    return crop


def _downscale(pixels, sw, sh, w, h, method):
    import subprocess

    binary = os.getenv("THUMBS_FFMPEG") or (PRINTER_FFMPEG if os.path.isfile(PRINTER_FFMPEG) else "ffmpeg")
    env = None
    if binary == PRINTER_FFMPEG:
        env = os.environ.copy()
        libraries = env.get("LD_LIBRARY_PATH")
        env["LD_LIBRARY_PATH"] = "/ac_lib/lib/third_lib" + (":" + libraries if libraries else "")
    kernel = "area" if method == "area" else "lanczos"
    chain = f"scale={w}:{h}:flags={kernel}"
    if method == "lanczos-unsharp":
        chain += ",format=yuv444p,unsharp=3:3:0.3"
    proc = subprocess.run(
        [binary, "-hide_banner", "-loglevel", "error", "-nostdin", "-filter_threads", "1",
         "-threads", "1", "-f", "rawvideo", "-pixel_format", "bgra", "-video_size", f"{sw}x{sh}",
         "-i", "pipe:0", "-vf", chain, "-frames:v", "1", "-threads", "1",
         "-c:v", "rawvideo", "-pix_fmt", "bgra", "-f", "rawvideo", "pipe:1"],
        input=pixels, capture_output=True, env=env, timeout=20,
    )
    if proc.returncode or len(proc.stdout) != w * h * 4:
        detail = proc.stderr.decode(errors="replace").strip()
        raise ValueError(f"ffmpeg scale failed ({proc.returncode}): {detail or 'incorrect output size'}")
    return proc.stdout


def _canvas(pixels, sw, sh, w, h, well):
    if (sw, sh) == (w, h):
        return bytearray(pixels)
    canvas = bytearray(well * (w * h))
    left, top = (w - sw) // 2, (h - sh) // 2
    for row in range(sh):
        start = ((row + top) * w + left) * 4
        canvas[start:start + sw * 4] = pixels[row * sw * 4:(row + 1) * sw * 4]
    return canvas


def _corners(pixels, w, h, radius, outside):
    r = min(radius, w // 2, h // 2)
    offsets = (1, 3, 5, 7)
    limit = (8 * r) ** 2
    for y in range(r):
        for x in range(r):
            # Distances are expressed in eighths of a pixel.
            if (8 * (r - x)) ** 2 + (8 * (r - y)) ** 2 <= limit:
                continue
            coverage = sum(
                (8 * (r - x) - sx) ** 2 + (8 * (r - y) - sy) ** 2 <= limit
                for sx in offsets for sy in offsets
            )
            for xx, yy in ((x, y), (w - 1 - x, y), (x, h - 1 - y), (w - 1 - x, h - 1 - y)):
                i = (yy * w + xx) * 4
                for c in range(3):
                    pixels[i + c] = (coverage * pixels[i + c] + (16 - coverage) * outside[c] + 8) // 16


def _write_bin(path, w, h, pixels):
    import tempfile

    path = Path(path)
    name = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".thumb-", suffix=".tmp", delete=False) as f:
            name = f.name
            f.write(HEADER.pack(MAGIC, XRGB8888, 0, w, h, 4 * w, 0))
            f.write(pixels)
        os.replace(name, path)
        name = None
    finally:
        if name is not None:
            os.unlink(name)


def convert(src, dst, w, h, radius, well, outside, band=0):
    """Write a thumbnail atomically. Colors are RRGGBB integers or hex strings. band > 0 keeps the bottom
    `band` rows empty (plain well) and fits the object into the area above it, for a chip drawn there."""
    _geometry(w, h, radius)
    if not 0 <= band < h // 2:
        raise ValueError("band must be below half the height")
    h, full_h = h - band, h
    well, outside = _bgrx(well), _bgrx(outside)
    method = os.getenv("THUMBS_FILTER", DEFAULT_FILTER)
    if method not in FILTERS:
        raise ValueError(f"THUMBS_FILTER must be one of {', '.join(FILTERS)}")
    png, info = _read_png(src)
    sw, sh = info[:2]
    pixels = decode_python(png, info)
    del png
    box = _alpha_box(pixels[3::4], sw)
    if box is None:
        canvas = bytearray(well * (w * full_h))
    else:
        crop = _crop_box(box, sw, sh, w, h)
        flat = _flatten(pixels, sw, crop, well)
        cw, ch = crop[2] - crop[0], crop[3] - crop[1]
        nw, nh = cw, ch
        if cw > w or ch > h:
            if cw * h >= ch * w:
                nw, nh = w, max(1, (ch * w + cw // 2) // cw)
            else:
                nw, nh = max(1, (cw * h + ch // 2) // ch), h
            flat = _downscale(flat, cw, ch, nw, nh, method)
        canvas = _canvas(flat, nw, nh, w, h, well) + well * (w * band)
    _corners(canvas, w, full_h, radius, outside)
    _write_bin(dst, w, full_h, canvas)


def cache_prefix(path_tag, mtime_ns):
    """Prefix for all rendered variants of one source and source revision."""
    from hashlib import blake2s

    tag = os.fsdecode(path_tag)
    stem = re.sub(r"[^A-Za-z0-9.-]+", "-", Path(tag).name).strip(".-")[:60] or "thumb"
    digest = blake2s(os.fsencode(tag), digest_size=8).hexdigest()
    return f"{stem}-{digest}_{int(mtime_ns)}_"


def cache_path(cache_dir, path_tag, mtime_ns, w, h, radius, well, outside, band=0):
    _geometry(w, h, radius)
    prefix = cache_prefix(path_tag, mtime_ns)
    b = f"_b{band}" if band else ""
    return Path(cache_dir) / f"{prefix}{w}x{h}_r{radius}_{_rgb(well):06x}_{_rgb(outside):06x}{b}_v3.bin"


def prune(cache_dir, keep_prefixes):
    """Remove recognized thumbnails whose names do not start with a retained prefix."""
    keep = tuple(keep_prefixes)
    removed = 0
    directory = Path(cache_dir)
    if directory.is_dir():
        for item in directory.iterdir():
            if CACHE_FILE.fullmatch(item.name) and not item.name.startswith(keep) and item.is_file():
                try:
                    item.unlink()
                except FileNotFoundError:
                    continue
                removed += 1
    return removed


def _main():
    import argparse
    import subprocess
    import zlib

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src")
    parser.add_argument("dst")
    parser.add_argument("w", type=int)
    parser.add_argument("h", type=int)
    parser.add_argument("radius", type=int)
    parser.add_argument("well")
    parser.add_argument("outside")
    parser.add_argument("band", type=int, nargs="?", default=0)
    args = parser.parse_args()
    try:
        convert(args.src, args.dst, args.w, args.h, args.radius, args.well, args.outside, args.band)
    except (OSError, ValueError, struct.error,
            zlib.error, subprocess.SubprocessError) as exc:
        parser.exit(1, f"thumbs: {exc}\n")


if __name__ == "__main__":
    _main()
