"""Run the OptiX matrix against the device frame-0 camera in one Blender session."""
import csv
import itertools
from pathlib import Path
import runpy
import subprocess
import sys
import threading
import time


HERE = Path(__file__).resolve().parent
DEVICE = HERE.parents[2] / "project" / "model3d" / "blender" / "render_device.py"
OUT = HERE / "bench"
OPTIONS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

# Reuse the actual device setup, camera fit, and black-filament light-on base state.
sys.argv = [str(DEVICE), "--", "--out", str(OUT), "--frames", "0", "--only", "base", *OPTIONS]
device = runpy.run_path(str(DEVICE), run_name="kobra_benchmark")
sc = device["sc"]
prefs = device["bpy"].context.preferences.addons["cycles"].preferences
assert prefs.compute_device_type == "OPTIX" and sc.cycles.device == "GPU"
assert sc.cycles.use_denoising and sc.cycles.denoising_use_gpu
assert not sc.render.use_persistent_data
device["fit_camera"]()
device["rig"].set_turntable(device["ANGLES"][0])
device["materials"].set_chamber_light(True)
device["filament_albedo"]({})

gpu = subprocess.Popen(
    ["nvidia-smi", "--query-gpu=timestamp,memory.used", "--format=csv,noheader,nounits", "-lms", "100"],
    stdout=subprocess.PIPE,
    text=True,
)
vram_readings = []
first_sample = threading.Event()


def sample_vram():
    for line in gpu.stdout:
        timestamp, _, mib = line.strip().rpartition(",")
        if mib.strip().isdigit():
            vram_readings.append((time.perf_counter(), timestamp, int(mib)))
            first_sample.set()


sampler = threading.Thread(target=sample_vram, daemon=True)
sampler.start()


def render(tag, width, height, spp, adaptive, bounces):
    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.cycles.use_adaptive_sampling = adaptive
    sc.cycles.max_bounces = bounces
    sc.cycles.transmission_bounces = bounces
    image_path = OUT / (tag + ".png")
    print(f"[bench] start {tag}", flush=True)
    start = time.perf_counter()
    device["render_to"](str(image_path), spp)
    end = time.perf_counter()
    assert image_path.is_file()
    vram = [mib for t, _, mib in vram_readings if start <= t <= end]
    peak = max(vram) if vram else None
    print(f"[bench] end {tag} {end - start:.3f}s peak={peak} MiB ({len(vram)} readings)", flush=True)
    return [tag, width, height, spp, adaptive, bounces, bounces,
            round(end - start, 3), peak, len(vram), image_path.name]


try:
    if not first_sample.wait(10):
        raise RuntimeError("nvidia-smi did not return a VRAM reading")
    print(f"[bench] baseline VRAM {vram_readings[-1][2]} MiB", flush=True)
    render("warmup", 304, 404, 32, False, 16)
    cases = [
        (f"{304 * scale}x{404 * scale}_{spp}spp_{'adaptive' if adaptive else 'fixed'}",
         304 * scale, 404 * scale, spp, adaptive, 16)
        for scale, spp, adaptive in itertools.product((1, 2, 3, 4), (128, 256, 512), (True, False))
    ]
    cases += [(f"912x1212_512spp_fixed_bounces{b}", 912, 1212, 512, False, b) for b in (8, 16)]
    with (OUT / "wall-vram.csv").open("w", encoding="utf-8", newline="") as file:
        results = csv.writer(file)
        results.writerow(["name", "width", "height", "samples", "adaptive", "max_bounces",
                          "transmission_bounces", "wall_seconds", "vram_peak_mib", "vram_samples", "png"])
        for case in cases:
            results.writerow(render(*case))
            file.flush()
finally:
    gpu.terminate()
    gpu.wait()
    sampler.join()
    with (OUT / "vram-trace.csv").open("w", encoding="utf-8", newline="") as file:
        trace = csv.writer(file)
        trace.writerow(["monotonic_seconds", "nvidia_timestamp", "used_mib"])
        trace.writerows(vram_readings)
