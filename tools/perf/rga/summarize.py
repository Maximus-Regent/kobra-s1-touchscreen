"""Summarize a single, interleaved panel session."""

import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


METRICS = ("flush CPU", "flush wall", "refresh CPU", "refresh wall", "refresh to flip")


def summarize(path):
    lines = [json.loads(line) for line in path.read_text().splitlines() if line.startswith("{")]
    results = [row for row in lines if "mode" in row]
    for case in ("full", "small", "tiny"):
        runs = [row for row in results if row["case"] == case]
        if not runs:
            continue
        print(f"{case}: {len(runs)} runs")
        hashes = runs[0]["rgb_sha256"]
        assert hashes and len(set(hashes.values())) == len(hashes)
        for run in runs:
            assert run["rgb_sha256"] == hashes, (case, run["mode"], "RGB mismatch")
        print(f"  {len(hashes)} distinct framebuffer RGB checkpoints matched in all runs")
        if any(row["mode"] == "cpu" for row in runs):
            paired = []
            for first, second in zip(runs[::2], runs[1::2]):
                assert {first["mode"], second["mode"]} == {"cpu", "rga"}
                paired.extend((first, second))
            print(f"  {len(paired) // 2} complete pairs, {len(runs) - len(paired)} unmatched controls")
            runs = paired
        for mode in ("stock", "fused", "cpu", "rga"):
            subset = [run for run in runs if run["mode"] == mode]
            if not subset:
                continue
            print(f"  {mode}: {len(subset)} runs, {sum(len(run['samples']) for run in subset)} samples")
            print("    idle per run: " + ", ".join(f"{run['system_idle_pct']:.1f}%" for run in subset))
            for index, name in enumerate(METRICS[:len(subset[0]["samples"][0])]):
                samples = [[sample[index] for sample in run["samples"]] for run in subset]
                medians = [median(group) for group in samples]
                pool = sorted(value for group in samples for value in group)
                p95 = pool[ceil(len(pool) * .95) - 1]
                print(f"    {name}: {median(pool):.3f}/{p95:.3f} ms median/p95 "
                      f"({min(medians):.3f}–{max(medians):.3f} ms median range)")
    if results:
        print(f"Lowest available memory: {min(r['min_available_kib'] for r in results)} KiB")
        print(f"Peak process RSS: {max(r['peak_rss_kib'] for r in results)} KiB")


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
