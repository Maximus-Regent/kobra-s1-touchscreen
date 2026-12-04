#!/usr/bin/env python3
"""Verify Home transcodes and reproduce the shipped boot assets."""
from filecmp import cmp
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zlib

from PIL import features

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "native/boot_player"))
sys.path.insert(0, str(ROOT / "tools/assets"))

from build_frames import HERO, bgrx, load_frames
from pack_hero_overlays import build as build_overlays
from hero_layers import OverlayPack, PACK_NAME
from pack_turntable import HERO_FORMATS, VARIANTS, transcode_hero


class HomePackTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source"
        for folder in (*VARIANTS, "display", "filament"):
            (self.source / folder).mkdir(parents=True, exist_ok=True)
        width, height = HERO[2:]
        self.manifest = dict(
            layout="printer", format="xrgb8888-zlib", width=width, height=height,
            frame_count=2, step_deg=180, pack_id="a" * 64, frames=[],
        )
        self.gain = zlib.compress(b"+")
        self.uv = zlib.compress(bytes((60, 42)))
        self.patch = zlib.compress(bytes((6, 7, 8, 220)))
        layers = {"display/uv_f000.uv.z": self.uv, "filament/light_on_patch_f000.argb.z": self.patch}
        self.off = []
        for index in range(2):
            row = {"index": index, "bytes": {}, "display": {}}
            for variant in VARIANTS:
                frame = bytes((index, 200 if variant == "light_on" else 20, 30, 255)) * (width * height)
                name = f"{variant}/f{index:03d}.z"
                blob = zlib.compress(frame)
                (self.source / name).write_bytes(blob)
                row[variant] = name
                row["bytes"][variant] = len(blob)
                if variant == "light_off":
                    self.off.append(frame)
                if index == 0:
                    gain = f"display/{variant}_gain_f000.a8.z"
                    layers[gain] = self.gain
                    uv_name = "display/uv_f000.uv.z"
                    row["display"][variant] = {"gain": self.layer(gain, self.gain),
                                                "uv": self.layer(uv_name, self.uv)}
            if index == 0:
                name = "filament/light_on_patch_f000.argb.z"
                row["filament"] = {"light_on": {"patch": self.layer(name, self.patch)}}
            self.manifest["frames"].append(row)
        for name, data in layers.items():
            (self.source / name).write_bytes(data)
        self.layers = layers
        self.write_manifest()

    def write_manifest(self):
        (self.source / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")

    @staticmethod
    def layer(name, data):
        return dict(file=name, x=1, y=2, w=1, h=1, bytes=len(data))

    def test_transcodes_feed_boot(self):
        _, original_digests, _, _ = load_frames(self.source, partial=False)
        for codec, fmt in HERO_FORMATS.items():
            with self.subTest(codec=codec):
                output = self.root / codec
                transcode_hero(self.source, output, codec)
                packed = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(packed["format"], fmt)
                self.assertNotEqual(packed["pack_id"], self.manifest["pack_id"])
                for row in packed["frames"]:
                    for variant in VARIANTS:
                        payload = (output / row[variant]).read_bytes()
                        self.assertEqual(len(payload), row["bytes"][variant])
                        if codec == "lz4":
                            self.assertEqual(zlib.crc32(payload), row["crc32"][variant])
                        else:
                            self.assertNotIn("crc32", row)
                self.assertEqual(packed["frames"][0]["display"], self.manifest["frames"][0]["display"])
                self.assertEqual(packed["frames"][0]["filament"], self.manifest["frames"][0]["filament"])
                for name, data in self.layers.items():
                    self.assertEqual((output / name).read_bytes(), data)
                self.assertEqual(len(list((output / "light_on").iterdir())), 2)
                images, digests, identity, full = load_frames(output, partial=False)
                self.assertTrue(full)
                self.assertEqual(identity, packed["pack_id"])
                self.assertEqual(digests, original_digests)
                self.assertEqual([bgrx(image) for image in images], self.off)

    def test_boot_rejects_corrupt_lz4_payload(self):
        output = self.root / "lz4"
        transcode_hero(self.source, output, "lz4")
        frame = output / "light_off/f000.lz4"
        payload = bytearray(frame.read_bytes())
        payload[-1] ^= 1
        frame.write_bytes(payload)
        with self.assertRaisesRegex(ValueError, "wrong LZ4 length or checksum"):
            load_frames(output, partial=False)

    def test_truncated_base_leaves_no_output(self):
        frame = self.source / self.manifest["frames"][0]["light_off"]
        truncated = frame.read_bytes()[:-2]
        frame.write_bytes(truncated)
        self.manifest["frames"][0]["bytes"]["light_off"] = len(truncated)
        self.write_manifest()
        output = self.root / "bad"
        with self.assertRaisesRegex(ValueError, "invalid base frame"):
            transcode_hero(self.source, output, "raw")
        self.assertFalse(output.exists())

    def test_overlay_reads_recheck_integrity(self):
        path = self.source / PACK_NAME
        data = build_overlays(self.source)
        path.write_bytes(data)
        off_sizes = (0, 0, len(self.gain), len(self.uv))
        on_sizes = (len(self.patch), *off_sizes[1:])
        with path.open('rb', buffering=0) as source:
            pack = OverlayPack(source, self.manifest['pack_id'], 2)
            self.assertEqual(pack.read(0, False, off_sizes), [None, None, self.gain, self.uv])
            self.assertEqual(pack.read(0, True, on_sizes), [self.patch, None, self.gain, self.uv])
            data[-1] ^= 1
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'invalid hero overlay record'):
                pack.read(0, True, on_sizes)
            self.assertEqual(pack.read(0, False, off_sizes), [None, None, self.gain, self.uv])

    def test_shipped_overlay_pack_is_reproducible(self):
        root = ROOT / 'app/hero/kobra_printer'
        self.assertTrue((root / PACK_NAME).read_bytes() == build_overlays(root))


class BootAssetsTest(unittest.TestCase):
    @unittest.skipUnless(features.check_feature('raqm'), 'boot asset rebuild requires Pillow with Raqm')
    def test_rebuild_matches_shipped_assets(self):
        shipped = ROOT / 'app/boot-assets'
        with TemporaryDirectory(prefix='kobra-boot-assets-') as directory:
            work = Path(directory)
            output = work / 'assets'
            subprocess.run([sys.executable, '-B', ROOT / 'native/boot_player/build_frames.py',
                            '--output', output, '--preview', work / 'preview'], check=True)
            self.assertEqual(sorted(p.name for p in output.iterdir()),
                             sorted(p.name for p in shipped.iterdir()))
            for file in sorted(output.iterdir()):
                with self.subTest(asset=file.name):
                    self.assertTrue(cmp(file, shipped / file.name, shallow=False),
                                    f'{file.name} differs from a fresh boot build')


if __name__ == "__main__":
    unittest.main()
