# Kobra S1 LVGL build

Use the tuned build as an opt-in private app package with the stock fallback. On the printer, it reduced median full-redraw CPU time by 35%. The eight-thumbnail scene used 45% less CPU with the shipped cache settings. Most of the thumbnail gain came from the decoded-image cache. The app loaded the package and reached Home. The shared test hit the memory floor before completing navigation, so check memory during integrated navigation before shipping the package by default.

The build uses the pinned Rinkhals LVGL and Linux port sources, the installed binding, and a read-only copy of the printer's headers and libraries. Compilation runs in Ubuntu 24.04 on the laptop. The benchmark uses deterministic scenes and the printer's fbdev driver. The deployed app is restored before the panel lock is released.

## Hardware and stock library

- The printer reports implementer `0x41` and part `0xc07`, a single ARM Cortex-A7 r0p5 with NEON and VFPv4 with 32 registers. Rinkhals supplies uClibc-ng `1.0.44`. The framebuffer exposes 800 × 480 XRGB8888 at a 3,200-byte pitch.
- The stock `.so` has the same SHA-256 as Rinkhals commit `371b00fd14259b7d8e0ff2223fa4919111047fa6`. The pinned Linux port, `82904b3c672ac03ea7e03e34d05ee174b3052307`, points to Rinkhals LVGL `b9fafb836e1645d5936d48f34be0991d68c40d03` (`9.3.0-dev`). The device binding is a separate byte-for-byte snapshot with its own SHA-256. [Rinkhals](https://github.com/jbatonnet/Rinkhals/commit/371b00fd14259b7d8e0ff2223fa4919111047fa6) · [Linux port](https://github.com/jbatonnet/lv_port_linux/commit/82904b3c672ac03ea7e03e34d05ee174b3052307) · [LVGL fork](https://github.com/jbatonnet/lvgl/commit/b9fafb836e1645d5936d48f34be0991d68c40d03)
- Stock ELF attributes show ARMv7 Application profile, EABI5 hard float, `7VE`, VFPv4-D16, 32-bit enums, and no Advanced SIMD tag. Its compiler note names Buildroot `2023.02.6-dirty` GCC `11.4.0`. The surviving debug producer flags describe bundled libgcc objects. The stock LVGL optimization level is unverified.
- Stock uses one pthread-backed software draw unit, scalar blending, ThorVG vector support, Tiny TTF with a 4,096-entry glyph cache, and LodePNG. The default build color depth is RGB565. The fbdev driver overrides the display format to XRGB8888 for this 32 bpp panel. Stock allocates two 1,080-row partial draw buffers and a temporary rotation buffer. The pinned Linux port config agrees with those disassembly findings and is newer than `scratch/rk/lv_conf.h`.

## Compatibility evidence

- Both rebuilt variants match all 2,032 defined `lv_*` and `tvg_*` dynamic exports, including exported data sizes. ELF headers show the same hard-float ABI and the same `libc.so.0`, `libstdc++.so.6`, and `libgcc_s.so.1` dependencies. Build and ABI evidence is in `results/`.
- Clang's ARM record layouts match 68 complete records from the installed CFFI binding, including every field offset and bit-field width. The other two records also match the stock binary. Stock uses a 16-byte large glyph descriptor while CFFI declares an 8-byte compact descriptor. Stock's pthread synchronization record uses offsets `0/24/72` for mutex, condition, and flag and occupies 80 bytes with 8-byte alignment. The CFFI declaration uses a 12-byte `cs/cv/v` layout. Both mismatches predate this build and neither type is instantiated or dereferenced by the app. The verifier requires the known stock library digest before accepting these stock layouts.

## Final binary on the panel

`results/synthetic4/panel.jsonl` contains the final single-buffer library's paired render measurements. Each scene ran in three consecutive stock/tuned pairs in one panel slot, alternating the build order. The same 800 × 480 XRGB8888 framebuffer, 180° rotation, Inter font, fixture PNGs, and `nice -n 10` applied to both. Each process had eight untimed warmups and 36 measured frames, for 108 per build and scene. Wall and process CPU time cover invalidation or label changes and synchronous `lv.refr_now` render and flush. Process CPU includes the LVGL draw worker. The timing excludes timer pacing, widget construction, and scanout.

| Scene | Stock CPU median (run range) | Tuned CPU median (run range) | CPU reduction | Stock wall median / p95 | Tuned wall median / p95 |
|---|---:|---:|---:|---:|---:|
| Full redraw with translucent overlay | 26.81 ms (26.67–26.87) | 17.39 ms (17.29–17.48) | 35% | 32.23 / 65.04 ms | 21.09 / 36.38 ms |
| Partial button and label update | 1.74 ms (1.67–1.81) | 1.46 ms (1.44–1.49) | 16% | 2.12 / 19.84 ms | 1.76 / 2.84 ms |
| 48 text labels | 20.67 ms (20.65–20.69) | 18.85 ms (18.68–18.95) | 9% | 25.15 / 40.73 ms | 22.67 / 47.44 ms |
| Eight scaled PNG thumbnails | 65.92 ms (65.66–66.35) | 36.26 ms (35.91–36.41) | 45% | 81.73 / 214.67 ms | 43.56 / 86.38 ms |

All three paired runs favored the tuned build on median CPU time for all four scenes. Wall medians varied more. Stock full redraw ranged from 31.96 to 32.65 ms across the three runs, versus 20.87–21.46 ms tuned. The thumbnail medians ranged from 80.69 to 82.44 ms stock and 43.03–43.75 ms tuned. Text p95 wall time rose in this slot despite the CPU improvement. `summarize.py` computes the remaining median ranges and tails from the raw samples.

Equal-cache controls separate the cache and renderer effects. With both caches forced to 2 MiB, the eight-thumbnail median CPU time was 38.81 ms stock and 36.05 ms tuned, a 7% reduction. With both caches disabled it was 65.23 and 62.45 ms, a 4% reduction. Each control has 36 frames per variant. Most of the default thumbnail gain is available by enabling the cache on stock with `lv.image_cache_resize(2 * 1024 * 1024, True)`.

With rotation disabled, a full redraw used 22.50 ms median CPU on stock and 12.86 ms on tuned, a 43% reduction. The 180° comparisons cost about 4.3 ms more CPU per full redraw on stock and 4.5 ms on tuned across these runs. Both still use the LVGL two-pass rotate-and-copy flush.

The pixel comparisons ignore XRGB's padding byte. The largest channel difference was 3 of 255 in full redraws, text, and thumbnails, and 2 of 255 in partial updates. Stock reported a 3,456,000-byte active draw buffer and allocates two of them. Tuned reported one 1,536,000-byte buffer, saving 5.13 MiB of reserved draw storage. Across valid render processes, peak RSS was 25.8 MiB stock and 29.0 MiB tuned. Sampled `MemAvailable` stayed at or above 75.4 MiB in those cases. The runner verified exactly one deployed app after restoration.

## PNG decoding and the Home turntable

Stock and tuned both use the bundled LodePNG with `LV_USE_LIBPNG=0`. In `results/synthetic5/panel.jsonl`, two adjacent stock/tuned pairs in alternating order opened and decoded eight 304 × 404 RGBA fixtures repeatedly. The LVGL decoded cache was disabled and each process warmed the file cache on the same eight paths. Each variant contributed 72 timed decodes. `lodepng_decode32_file` measures warm flash file I/O and decode up to the returned buffer. It omits LVGL's subsequent channel swizzle and compositing.

| Measurement | Stock | Tuned |
|---|---:|---:|
| Median CPU and per-process median range | 29.86 ms (29.73–30.08) | 26.01 ms (25.96–26.04) |
| CPU p95 | 31.08 ms | 26.54 ms |
| Median wall and per-process median range | 39.60 ms (35.99–61.15) | 31.59 ms (31.24–32.15) |

Median CPU time fell 13%. The probe compared all 32 decoded-frame hashes to the source RGBA pixels. They matched exactly. Available RAM stayed at or above 73.6 MiB during the corrected probe. A 72-frame turntable is 33.7 MiB of decoded ARGB8888 pixels, and the 2 MiB cache fits about four such frames. A sequential 72-frame loop would still decode on demand, at a median CPU cost of about 26 ms per synthetic frame before swizzling, blending, rotation, or flush. The measured decoder leaves insufficient CPU time for a fresh decode at 60 Hz. Output complexity and compressed sizes of the final art can change the absolute time.

The initial direct probe treated the fork's returned `lv_draw_buf_t` as a pixel array, then freed the descriptor without destroying its backing buffer. Its four decoder rows in `synthetic4` are excluded. The corrected probe checks the stride and data size, hashes the actual pixels, and calls `lv_draw_buf_destroy`. The ordinary LVGL thumbnail path already handles the descriptor correctly.

## Optional fused 180° flush

The pipeline track already built the separate `fb_rotate.so` helper for CFFI. Its two interleaved full-frame trials measured median flush times of 2.20–2.22 ms for the direct NEON helper and 7.73–32.13 ms for the stock rotate-to-scratch and copy path. The pipeline also measured 2.26–2.47 ms using `lv_draw_sw_rotate` directly into the mapped framebuffer and selected that route for its patch. These timings describe the pipeline's separate flush trials, with substantial scheduling noise in one stock repeat. The private LVGL package ships the standard fbdev flush. [Pipeline measurements](../pipeline/REPORT.md#fused-display-copy) · [NEON helper](../pipeline/fb_rotate.so) · [Source](../pipeline/fb_rotate.c)

## Initial panel run

The first candidate retained both stock-sized draw buffers. Fresh processes ran each scene in both orders, with eight untimed warmups and 60 measured refreshes per process. The median dropped from 33.1 to 21.5 ms for full redraws, 2.01 to 1.58 ms for partial updates, 25.2 to 23.0 ms for text, and 80.6 to 44.3 ms for thumbnails. The largest RGB delta was 3 of 255. The scalar thumbnail control hit its 20-second timeout before the PNG controls ran. The app restored successfully. The printer lacked `rmdir`, which left an empty lock directory. The empty directory was removed after verifying the deployed app, and the runner now uses Python to release the lock.

The lead reported a later OOM kill of K3SysUi during shared testing and scheduled a reboot. Our staged files and repeated loader-check copies occupied 15.6 MB of RAM-backed `/tmp` at that point. The runner now stores code, libraries, fixtures, captures, and synthetic logs on flash under `/useremain/tmp/lvglbuild/`. The synthetic runner checks K3SysUi and requires more than 60 MiB of `MemAvailable` before the session and at intervals during each case. Memory samples are recorded outside the timed sections.

## Build and load

Run these in WSL Ubuntu 24.04 from this track directory. The build needs `clang-18`, `lld-18`, `binutils-arm-linux-gnueabihf`, Git, Python 3, and `ssh kobra`. The host PNG hash check uses Pillow. `LVGL_WORK` defaults to `/home/z/lvglbuild-work`. `probe-stock.sh` copies the stock binary to that cache and writes the ARM CFFI layout table without initializing LVGL.

```sh
bash probe-stock.sh
bash build.sh tuned
bash check-build.sh tuned
bash run-panel.sh synthetic-review
python3 summarize.py results/synthetic-review
```

`bash build.sh scalar` rebuilds the compiler-only control, which uses `-O3` with VFPv4-D16 and the stock blending and buffer settings. The tuned package uses Clang `-O3 -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard`, GNU as for the original ARM NEON blend source, and LLD linked to the installed Rinkhals sysroot. It compiles out assertions and log calls, retains the logging API and record layout, uses one 480-row draw buffer, and sets a 2 MiB decoded-image cache and 32 header entries.

Use the following only in an app copy. The deployed app is managed by the integration owner.

```sh
track=/home/z/kobra/scratch/perf/lvglbuild
cd /path/to/app-copy
patch -p1 < "$track/PATCH.diff"
mkdir -p artifacts
cp -a "$track/artifacts/tuned" artifacts/
```

The resulting `artifacts/tuned/lvgl/` contains the exact installed Python binding and the candidate binary. The entry point prepends `artifacts/tuned` when both files exist. It uses the installed library after an import or ELF load error. Set `KOBRA_LVGL_STOCK=1` in the app process environment or remove the private package to switch back at the next restart. Package selection, missing and invalid private binaries, and the stock override passed on the printer. The package is tied to the ARM firmware and binding fingerprints in `results/stock-sha256.txt`. Native crashes require restarting with the stock override.

## App startup and memory limit

`bash run-app-smoke.sh app-review` uses the shared Bench harness and a throwaway app copy with PID and log paths under `/tmp/lvglbuild/`. The `app-smoke1` log confirmed the selected ELF was the staged `artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so`. The copy reached Home and obtained an exclusive touchscreen grab. The watchdog stopped the instrumented session at 59,360 KiB of `MemAvailable` before tab and Tune coverage finished. The shared harness confirmed exactly one deployed app and supervisor after restoration. This test provides startup and input-grab evidence. Complete navigation and its memory headroom remain unverified.
