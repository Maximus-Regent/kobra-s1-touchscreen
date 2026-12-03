"""Join benchmark wall time and VRAM with Cycles' render-only timings."""
import csv
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
OUT = HERE / "bench"
LOG = HERE / "benchmark-info.log"
TIME = re.compile(r"Render time \(without synchronization\):\s*(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)")
TOTAL = re.compile(r"Total render time:\s*(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)")


def times_from_log():
    data = LOG.read_bytes()
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    current = None
    timings = {}
    for line in data.decode(encoding).splitlines():
        if line.startswith("[bench] start "):
            current = line.removeprefix("[bench] start ")
            timings[current] = {}
        elif current and (match := TOTAL.search(line)):
            timings[current]["cycles_total_seconds"] = float(match[1])
        elif current and (match := TIME.search(line)):
            timings[current]["render_seconds"] = float(match[1])
        elif line.startswith("[bench] end "):
            current = None
    return timings


with (OUT / "wall-vram.csv").open(encoding="utf-8", newline="") as file:
    cases = list(csv.DictReader(file))

timings = times_from_log()
assert len(cases) == 26
for case in cases:
    case.update(timings[case["name"]])
    assert 0 < case["render_seconds"] <= case["cycles_total_seconds"] <= float(case["wall_seconds"]) + 0.01
    assert int(case["vram_samples"]) > 0

with (OUT / "timings.csv").open("w", encoding="utf-8", newline="") as file:
    output = csv.DictWriter(file, fieldnames=list(cases[0]))
    output.writeheader()
    output.writerows(cases)

print("| Resolution | Samples | Adaptive on | Adaptive off |")
print("|---|---:|---:|---:|")
for on, off in zip(cases[:24:2], cases[1:24:2]):
    assert on["adaptive"] == "True" and off["adaptive"] == "False"
    assert all(on[k] == off[k] for k in ("width", "height", "samples"))
    cells = [
        f"{float(case['wall_seconds']):.2f} / {case['render_seconds']:.2f} / {int(case['vram_peak_mib']):,}"
        for case in (on, off)
    ]
    print(f"| {on['width']} × {on['height']} | {on['samples']} | {cells[0]} | {cells[1]} |")

print()
for case in cases[24:]:
    print(case["name"], case["wall_seconds"], case["render_seconds"], case["vram_peak_mib"])
