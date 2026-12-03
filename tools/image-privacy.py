#!/usr/bin/env python3
"""Audit documentation image containers and strip PNG metadata without re-encoding."""
import argparse
from pathlib import Path
import re
import tempfile
import zlib

PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
PNG_METADATA = {b'tEXt', b'zTXt', b'iTXt', b'eXIf'}
PNG_PIXELS = {b'IDAT', b'fdAT'}
WEBP_METADATA = {b'EXIF', b'XMP '}
WEBP_PIXELS = {b'VP8 ', b'VP8L', b'ALPH'}
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp'}
PRIVATE_TEXT = re.compile(
    rb'[a-z]:[\\/]|\busers\b|[/\\](?:home|root|mnt[/\\][a-z])[/\\]|'
    rb'file://|~[/\\]|\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b',
    re.IGNORECASE,
)


def chunks(data, offset, *, png=False):
    """Yield the kind, payload and unmodified container bytes of each chunk."""
    while offset < len(data):
        if len(data) - offset < 8:
            raise ValueError('truncated chunk header')
        if png:
            size = int.from_bytes(data[offset:offset + 4], 'big')
            kind = data[offset + 4:offset + 8]
            end = offset + 12 + size
        else:
            kind = data[offset:offset + 4]
            size = int.from_bytes(data[offset + 4:offset + 8], 'little')
            end = offset + 8 + size + (size % 2)
        if end > len(data):
            raise ValueError('truncated chunk payload')
        yield kind, data[offset + 8:offset + 8 + size], data[offset:end]
        offset = end


def png_chunks(data):
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError('expected PNG data (check that Git LFS objects are present)')
    ended = False
    for kind, payload, contents in chunks(data, len(PNG_SIGNATURE), png=True):
        if ended:
            raise ValueError('data after PNG end')
        yield kind, payload, contents
        ended = kind == b'IEND'
    if not ended:
        raise ValueError('missing PNG end')


def strip_png(data):
    """Keep every non-metadata chunk byte-for-byte, including compressed pixels."""
    return PNG_SIGNATURE + b''.join(
        contents for kind, _, contents in png_chunks(data) if kind not in PNG_METADATA)


def check_text(payload):
    if PRIVATE_TEXT.search(payload) or PRIVATE_TEXT.search(payload.replace(b'\0', b'')):
        raise ValueError('path or email in image metadata')


def audit_jpeg(data):
    if not data.startswith(b'\xff\xd8'):
        raise ValueError('expected JPEG data')
    offset = 2
    while (marker := data.find(b'\xff', offset)) != -1 and marker + 1 < len(data):
        code = data[marker + 1]
        if code == 0xFF:  # Marker padding
            offset = marker + 1
            continue
        offset = marker + 2
        if code in (0, 1) or 0xD0 <= code <= 0xD7:  # Stuffed bytes and standalone markers
            continue
        if code == 0xD9:
            if offset != len(data):
                raise ValueError('data after JPEG end')
            return
        size = int.from_bytes(data[offset:offset + 2], 'big')
        if size < 2 or offset + size > len(data):
            raise ValueError('invalid JPEG segment length')
        if code in (0xE1, 0xFE):
            raise ValueError('JPEG has APP1 (EXIF/XMP) or comment metadata')
        if 0xE0 <= code <= 0xEF:
            check_text(data[offset + 2:offset + size])
        offset += size
    raise ValueError('missing JPEG end')


def audit_webp(data):
    if (data[:4] != b'RIFF' or data[8:12] != b'WEBP'
            or int.from_bytes(data[4:8], 'little') + 8 != len(data)):
        raise ValueError('invalid WebP container (check that Git LFS objects are present)')

    def check(container, offset, *, allow_frames):
        for kind, payload, _ in chunks(container, offset):
            if kind in WEBP_METADATA:
                raise ValueError('WebP has EXIF or XMP metadata')
            if kind == b'ANMF':
                if not allow_frames or len(payload) < 16:
                    raise ValueError('invalid WebP animation frame')
                check(payload, 16, allow_frames=False)
            elif kind not in WEBP_PIXELS:
                check_text(payload)

    check(data, 12, allow_frames=True)


def audit(path, data):
    suffix = path.suffix.lower()
    if suffix == '.png':
        for kind, payload, _ in png_chunks(data):
            if kind in PNG_METADATA:
                raise ValueError(f'PNG has {kind.decode()} metadata')
            if kind == b'iCCP':
                name, separator, profile = payload.partition(b'\0')
                if not separator or not profile.startswith(b'\0'):
                    raise ValueError('invalid PNG colour profile')
                check_text(name)
                try:
                    check_text(zlib.decompress(profile[1:]))
                except zlib.error as error:
                    raise ValueError('invalid compressed PNG colour profile') from error
            elif kind not in PNG_PIXELS:
                check_text(payload)
    elif suffix == '.webp':
        audit_webp(data)
    elif suffix in ('.jpg', '.jpeg'):
        audit_jpeg(data)
    else:
        raise ValueError('unsupported image format')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', type=Path, nargs='+')
    parser.add_argument('--strip-png', action='store_true', help='Remove text, EXIF and XMP chunks from PNGs')
    args = parser.parse_args()
    files = {
        image
        for path in args.paths
        for image in (path.rglob('*') if path.is_dir() else (path,))
        if image.suffix.lower() in IMAGE_EXTENSIONS
    }
    if not files:
        parser.error('no PNG, JPEG or WebP files found')
    failures = []
    for path in sorted(files):
        try:
            original = path.read_bytes()
            clean = strip_png(original) if args.strip_png and path.suffix.lower() == '.png' else original
            audit(path, clean)
            if clean != original:
                with tempfile.TemporaryDirectory(dir=path.parent) as directory:
                    staged = Path(directory) / path.name
                    staged.write_bytes(clean)
                    staged.replace(path)
        except (OSError, ValueError) as error:
            failures.append(f'{path}: {error}')
    if failures:
        parser.exit(1, '\n'.join(failures) + '\n')
    print(f'ok ({len(files)} images)')


if __name__ == '__main__':
    main()
