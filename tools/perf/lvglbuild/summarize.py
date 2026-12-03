"""Summarize measured refresh latency and compare captured RGB pixels."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shlex
from statistics import median
from struct import iter_unpack


def percentile_95(samples):
    return sorted(samples)[(len(samples) * 95 + 99) // 100 - 1]


def timing(rows, key):
    samples = [sample for row in rows for sample in row.get(key, [])]
    if not samples:
        return "—"
    medians = [median(row[key]) for row in rows if key in row]
    return f"{median(samples):.2f} / {percentile_95(samples):.2f} ({min(medians):.2f}–{max(medians):.2f})"


def compare_pixels(stock, tuned):
    left, right = gzip.decompress(stock.read_bytes()), gzip.decompress(tuned.read_bytes())
    if len(left) != len(right) or len(left) != 800 * 480 * 4:
        raise ValueError("Expected two complete XRGB8888 panel captures")
    changed = large = max_delta = 0
    for a, b in zip(iter_unpack("<BBBB", left), iter_unpack("<BBBB", right)):
        if a == b:
            continue
        delta = max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))
        changed += bool(delta)
        large += delta > 1
        max_delta = max(max_delta, delta)
    return changed, large, max_delta


def verify_decoded_pixels(rows):
    decode_rows = [row for row in rows if row["scene"] == "decode"]
    if not decode_rows:
        return

    from PIL import Image

    folder = Path(__file__).resolve().with_name("fixtures")
    expected = []
    for index in range(8):
        with Image.open(folder / f"frame{index}.png") as fixture:
            expected.append(hashlib.sha256(fixture.convert("RGBA").tobytes()).hexdigest())
    for row in decode_rows:
        if row["frame_sha256"] != expected:
            raise ValueError(f"{row['binding']} decoder output differs from the fixture pixels")
    print(f"All {len(decode_rows) * len(expected)} decoded-frame hashes match the fixture pixels.\n")


def main(folder):
    rows = [json.loads(line) for line in (folder / "panel.jsonl").read_text().splitlines() if line]
    # Older samples recorded the cache state but omitted explicit overrides.
    log = folder / "session.log"
    if log.is_file():
        cases = [shlex.split(line) for line in log.read_text().splitlines() if line.startswith("Benchmark ")]
        for row, case in zip(rows, cases):
            if "--cache-bytes" in case:
                row.setdefault("cache_override_bytes", int(case[case.index("--cache-bytes") + 1]))
    invalid = folder / "invalid-scenes.txt"
    if invalid.is_file():
        excluded = set(invalid.read_text().split())
        rows = [row for row in rows if row["scene"] not in excluded]
        print(f"Excluded invalid cases: {', '.join(sorted(excluded))}\n")
    verify_decoded_pixels(rows)
    print("| Scene | Rotation | Variant | Processes | Samples | Wall ms med / p95 (run median range) | CPU ms med / p95 (run median range) | Peak RSS MiB |")
    print("|---|---:|---|---:|---:|---:|---:|---:|")
    for scene, rotation in [(s, 180) for s in ("full", "partial", "text", "images")] + [("full", 0), ("decode", None)]:
        for mode in ("stock", "scalar", "tuned"):
            for override in (None, 0, 2 * 1024 * 1024):
                subset = [r for r in rows if r["scene"] == scene and r.get("rotation") == rotation
                          and r["binding"] == mode and r.get("cache_override_bytes") == override]
                if not subset:
                    continue
                wall = timing(subset, "samples_ms")
                cpu = timing(subset, "samples_cpu_ms")
                rss = max(row["peak_rss_kib"] for row in subset) / 1024
                cache = "cache" if subset[0]["image_cache"] else "no cache"
                label = f"{mode}, {cache}{' forced' if override is not None else ''}"
                count = sum(len(r["samples_ms"]) for r in subset)
                degrees = "—" if rotation is None else rotation
                print(f"| {scene} | {degrees} | {label} | {len(subset)} | {count} | {wall} | {cpu} | {rss:.1f} |")

    captures = folder / "captures"
    if not captures.is_dir():
        return
    print("\n| Scene and rotation | RGB pixels changed | Pixels with a channel delta >1 | Max channel delta |")
    print("|---|---:|---:|---:|")
    for stock in sorted(captures.glob("stock-*.xrgb.gz")):
        name = stock.name.removeprefix("stock-")
        tuned = captures / f"tuned-{name}"
        if tuned.is_file():
            print(f"| {name.removesuffix('.xrgb.gz')} | %d | %d | %d |" % compare_pixels(stock, tuned))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    main(parser.parse_args().folder)
