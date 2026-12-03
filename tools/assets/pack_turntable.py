"""Pack numbered PNGs for LVGL or transcode the base frames in a layered Home pack."""
import argparse
import hashlib
import json
import os
import shutil
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

def pack(directory, output, width, height, pixel_format, background, step, expected_frames=None):
    import numpy as np
    from PIL import Image

    if min(width, height, step) <= 0:
        raise ValueError("Width, height and step must be positive")
    paths = sorted(directory.glob("f[0-9][0-9][0-9].png"))
    if not paths:
        raise ValueError(f"No numbered PNG frames in {directory}")
    count = len(paths) if expected_frames is None else expected_frames
    if [path.name for path in paths] != [f"f{index:03d}.png" for index in range(count)]:
        raise ValueError(f"Expected {count} consecutive frames starting at f000.png")
    paths = paths[::step]
    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / output.name
        with staged.open("wb") as pack_file:
            for path in paths:
                with Image.open(path) as png:
                    rgba = png.convert("RGBA")
                if rgba.size != (width, height):
                    raise ValueError(f"{path} has size {rgba.size}, expected {(width, height)}")
                if pixel_format == "argb8888":
                    pack_file.write(rgba.tobytes("raw", "BGRA"))
                    continue
                rgb = Image.new("RGB", rgba.size, background)
                rgb.paste(rgba, mask=rgba.getchannel("A"))
                if pixel_format == "xrgb8888":
                    pack_file.write(rgb.convert("RGBA").tobytes("raw", "BGRA"))
                elif pixel_format == "rgb888":
                    pack_file.write(rgb.tobytes("raw", "BGR"))
                else:
                    values = np.asarray(rgb, dtype=np.uint16)
                    packed = ((values[:, :, 0] >> 3) << 11) | ((values[:, :, 1] >> 2) << 5) | (values[:, :, 2] >> 3)
                    pack_file.write(packed.astype("<u2", copy=False).tobytes())
            pack_file.flush()
            os.fsync(pack_file.fileno())
        staged.replace(output)
    print(f"{output}: {len(paths)} frames, {output.stat().st_size:,} bytes")


VARIANTS = ("light_on", "light_off")
HERO_FORMATS = {"lz4": "xrgb8888-lz4", "raw": "xrgb8888"}


def asset_path(root, name):
    path = Path(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError(f"invalid asset path {name}")
    return root / path


def transcode_hero(source, output, codec):
    """Keep the existing layer metadata and encode each base frame as one raw or LZ4 block."""
    from lz4_block import LZ4Blocks

    if output.exists():
        raise FileExistsError(f"output pack already exists: {output}")
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("layout") != "printer" or manifest.get("format") != "xrgb8888-zlib":
        raise ValueError("expected a zlib-compressed printer-only Home pack")
    width, height, count = (manifest[key] for key in ("width", "height", "frame_count"))
    frames = sorted(manifest["frames"], key=lambda row: row["index"])
    if (not 0 < width <= 800 or not 0 < height <= 480 or not 2 <= count <= 360
            or [row["index"] for row in frames] != list(range(count))):
        raise ValueError("invalid Home pack geometry or incomplete frames")
    size = width * height * 4
    encode = LZ4Blocks().compress if codec == "lz4" else bytes
    manifest["format"] = HERO_FORMATS[codec]
    manifest.get("formats", {}).pop("xrgb8888-zlib", None)
    manifest.setdefault("formats", {})[manifest["format"]] = (
        "one unframed LZ4-HC block per XRGB8888 frame, with encoded bytes and CRC32 in the manifest"
        if codec == "lz4" else "raw XRGB8888 bytes per frame"
    )
    manifest.pop("pack_id", None)

    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / "pack"
        staged.mkdir()
        for row in frames:
            row.pop("crc32", None)
            for variant in VARIANTS:
                old = asset_path(source, row[variant])
                blob = old.read_bytes()
                if len(blob) != row["bytes"][variant] or not 0 < len(blob) <= size + 4096:
                    raise ValueError(f"unexpected encoded base length for {old}")
                inflater = zlib.decompressobj()
                pixels = inflater.decompress(blob, size + 1)
                if len(pixels) != size or not inflater.eof or inflater.unused_data:
                    raise ValueError(f"invalid base frame {old}")

                name = f"{variant}/f{row['index']:03d}.{codec}"
                encoded = encode(pixels)
                target = staged / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(encoded)
                row[variant] = name
                row["bytes"][variant] = len(encoded)
                if codec == "lz4":
                    row.setdefault("crc32", {})[variant] = zlib.crc32(encoded)

                # The display UV block is shared by both light states.
                for layer in ("filament", "display"):
                    for entry in row.get(layer, {}).get(variant, {}).values():
                        name = entry["file"]
                        destination = asset_path(staged, name)
                        if destination.relative_to(staged).parts[0] != layer:
                            raise ValueError(f"invalid {layer} asset path {name}")
                        if not destination.exists():
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copyfile(asset_path(source, name), destination)
                        if destination.stat().st_size != entry["bytes"]:
                            raise ValueError(f"unexpected layer length for {name}")

        identity = hashlib.sha256(b"kobra-hero-codec-v1\0")
        identity.update(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode())
        for path in sorted(staged.rglob("*")):
            if path.is_file():
                identity.update(path.relative_to(staged).as_posix().encode() + b"\0")
                identity.update(hashlib.sha256(path.read_bytes()).digest())
        manifest["pack_id"] = identity.hexdigest()
        (staged / "manifest.json").write_text(
            json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n",
        )
        staged.rename(output)
    print(f"{output}: {count} frames, {manifest['format']}, pack {manifest['pack_id']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=304)
    parser.add_argument("--height", type=int, default=404)
    parser.add_argument("--format", choices=("argb8888", "xrgb8888", "rgb888", "rgb565"), default="argb8888")
    parser.add_argument("--background", default="#101318", help="Matte color for formats without alpha")
    parser.add_argument("--step", type=int, default=1)
    parser.add_argument("--expected-frames", type=int, help="Number of PNGs before applying --step")
    parser.add_argument("--hero-codec", choices=HERO_FORMATS,
                        help="transcode a complete layered zlib Home pack to a new output directory")
    args = parser.parse_args()
    if args.hero_codec:
        transcode_hero(args.source, args.output, args.hero_codec)
    else:
        pack(args.source, args.output, args.width, args.height, args.format, args.background,
             args.step, args.expected_frames)
