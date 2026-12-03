# Kobra S1 Combo Blender 5.3 port

Windows 11 · Blender 5.3.0 (`02f0899d78e3`) · NVIDIA GeForce RTX 3060 Laptop GPU (6,144 MiB) · driver 610.60

## Changes and checks

- `blender/kobra/rig.py` probes OptiX, then CUDA, then CPU. It enables only matching GPUs on a GPU backend and uses GPU Open Image Denoise when Cycles reports support. The Windows build and hero renders selected OptiX and GPU OIDN.
- The studio HDRI uses Blender's datafiles lookup with a fallback to the versioned resource roots. Blender 5.3 on this Windows install returned an empty string from the direct lookup. The fallback found the bundled `studio.exr`, and the render statistics listed it and `screen_ui.png` as loaded.
- `blender/compare.py` chooses Chrome by OS or honors `CHROME`, writes UTF-8 HTML, and passes Chrome a file URI. Chrome produced the six-row comparison sheet from a scratch fixture.
- `build_all.sh` uses Bash, honors `BLENDER` and `CHROME`, and supplies native paths to Windows Chrome. A Git Bash smoke test captured the existing quick-mode Blender arguments with a stub and produced all four mockup PNGs with the real Chrome binary. macOS execution was outside this Windows validation.
- `blender/render_device.py` guards its entry point so the benchmark can reuse the existing device camera fitting and frame state without starting an automatic render. CLI arguments and pass logic are identical.

## Blender 5.3 build and visual comparison

The original Blender 5.2.45 scene is preserved as `blender/kobra_s1_combo.mac52.blend`. Its SHA-256 is `DEBD06F33259BA54D702505361F23F704899FB8C756A7D140CAD9DB607BFC6D7`. The rebuilt scene is `blender/kobra_s1_combo.blend`.

The port removed the Metal-only preference and deprecated `get_devices()` call. The full headless build completed with body, interior, and ACE modules. The build log contained no errors, warnings, missing-input exceptions, or deprecation messages.

I compared the 64-sample front-right hero PNGs at 304 × 404 and 608 × 808 against the saved Mac references. This checkout had no device manifest, so the hero script used its existing camera defaults. The device fit returned the same lens and shift at the reported precision. Framing, glass transmission, chamber illumination, and major reflections matched visually. The door wordmark is thinner and the ACE mark differs slightly. The Mac scene references unpacked Avenir Next Bold and Futura Medium files that are absent on Windows, so the procedural scripts used their existing Blender font fallback. Small differences are visible along fine highlights. The comparison mixes Blender version, render backend, and sample count. Mean absolute displayed RGB differences were 2.23/255 at 1× and 1.81/255 at 2×. Principled shading, glass, light linking, and the Khronos PBR Neutral transform gave a consistent overall appearance.

## Benchmark method

The run used a single headless Blender process, with a warmup followed by one measured render per setting. It reused `render_device.py`'s fit at 304 × 404, then held the same camera and frame-0 angle at all four resolutions. The fit returned a 93.0 mm lens and −0.043 vertical shift. The chamber light was on and filament albedo was black, as in the device base pass. Adaptive sampling used the scene's 0.01 threshold, and Persistent Data was off. The log identified the RTX 3060 as the device for both OptiX rendering and Open Image Denoise. The matrix kept max and transmission bounces at 16. The paired bounce test varied both caps together and kept 16 transparent bounces.

Wall time surrounds the Blender render call and includes scene sync, BVH, denoising, and writing the PNG. The PNGs capture `render_to()` output before device postprocessing. Render-only time uses Cycles' reported render time excluding synchronization. VRAM is the sampled peak total GPU usage from `nvidia-smi` at 100 ms intervals, including Windows and other processes. The pre-render baseline was 241 MiB. [Cycles timing source](https://github.com/blender/blender/blob/02f0899d78e3/intern/cycles/blender/session.cpp#L436-L440)

## Results

Each cell gives wall seconds / render-only seconds / peak GPU MiB.

| Resolution | Samples | Adaptive on | Adaptive off |
|---|---:|---:|---:|
| 304 × 404 | 128 | 3.12 / 0.81 / 1,153 | 3.01 / 0.76 / 1,151 |
| 304 × 404 | 256 | 3.65 / 1.43 / 1,101 | 3.80 / 1.36 / 1,101 |
| 304 × 404 | 512 | 4.94 / 2.79 / 1,151 | 4.82 / 2.52 / 1,149 |
| 608 × 808 | 128 | 5.72 / 2.61 / 1,323 | 5.46 / 2.57 / 1,309 |
| 608 × 808 | 256 | 7.91 / 4.85 / 1,313 | 8.17 / 5.12 / 1,313 |
| 608 × 808 | 512 | 12.19 / 9.25 / 1,317 | 13.17 / 10.09 / 1,321 |
| 912 × 1212 | 128 | 9.97 / 5.73 / 1,595 | 9.84 / 5.75 / 1,573 |
| 912 × 1212 | 256 | 15.30 / 10.94 / 1,595 | 15.41 / 11.19 / 1,571 |
| 912 × 1212 | 512 | 23.87 / 19.82 / 1,569 | 26.01 / 21.83 / 1,547 |
| 1216 × 1616 | 128 | 15.87 / 10.14 / 1,963 | 15.80 / 10.05 / 1,925 |
| 1216 × 1616 | 256 | 24.40 / 18.86 / 1,963 | 25.13 / 19.64 / 1,925 |
| 1216 × 1616 | 512 | 39.63 / 34.42 / 1,963 | 44.64 / 39.19 / 1,925 |

Adaptive sampling made the largest difference at high sample counts. At 1216 × 1616 and 512 samples, it saved 5.01 seconds of wall time (11%). Peak GPU usage across all cases was 1,963 MiB, about 32% of the 6,144 MiB reported by the driver.

### Bounce comparison

Both renders used 912 × 1212, 512 fixed samples, and GPU OIDN.

| Max / transmission bounces | Wall s | Render-only s | Peak GPU MiB |
|---|---:|---:|---:|
| [8 / 8](bench/912x1212_512spp_fixed_bounces8.png) | 26.21 | 21.76 | 1,547 |
| [16 / 16](bench/912x1212_512spp_fixed_bounces16.png) | 26.23 | 21.89 | 1,573 |

The pair looked identical at full resolution. The largest per-channel difference was one 8-bit value, and the mean absolute difference was 0.020/255. The 0.02 seconds of wall-time savings was smaller than the 0.22 seconds between the two 16-bounce trials.

## Recommended settings

| Output | Resolution | Samples | Frame-0 wall time | 72 × 5 at this rate |
|---|---:|---:|---:|---:|
| 3× turntable | 912 × 1212 | 128 adaptive | 9.97 s | ~59 min 48 s |
| Detail hero still | 1216 × 1616 benchmark proxy | 512 adaptive | 39.63 s | ~3 h 58 min |

Use adaptive threshold 0.01, GPU OIDN, and 16 max/transmission/transparent bounces for both. For the turntable, `--w 912 --h 1212 --floor-px 48 --samples 128` preserves the panel framing. At 304 × 404 after box downsampling, the 128-sample render averaged 0.59/255 per channel away from the 512-sample fixed reference. The visible softening at 3× was mainly in fine lid and specular detail. Using 256 samples lowers that mean difference to 0.48/255 and raises the 360-render estimate to about 1 h 32 min. The hero script's 1200 × 1600 detail output is close to the measured 1216 × 1616 proxy.

The batch estimates multiply one frame-0 wall time by 360. Camera fitting, model build, mask extraction, and downsampling add time. The five-render assumption is a planning scenario. The current full device command issues seven renders per angle, including two bases, a mask baseline, and four slot passes. The mask group uses its own sample setting.

## Outputs

- [1× hero](heroes/hero_front_right_1x.png), [2× hero](heroes/hero_front_right_2x.png), and [detail hero](heroes/hero_front_right_detail.png)
- [Timing CSV](bench/timings.csv) and [VRAM trace](bench/vram-trace.csv). Each timing row names its PNG in `bench/`.
- [Build log](build.log), [hero log](heroes.log), and [benchmark log](benchmark-info.log)
- [Benchmark runner](benchmark.py), [timing extraction](summarize.py), and [PNG validation](compare_pixels.py)

All 26 measured PNGs decoded at their expected dimensions. The build, hero, and benchmark logs contained zero error or warning diagnostics. The Blender and benchmark VRAM sampler processes exited.
