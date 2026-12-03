# Historical FULL-mode measurements

This report used one full-screen draw buffer and the 18:10 EST integration snapshot. Its interpretation applies to that FULL-mode workload. The stock PARTIAL results are published in [REPORT.md](REPORT.md).

| Metric | Before | After | How measured |
|---|---:|---:|---|
| `cold.home` instructions | 1,082,669,905 | 1,144,648,032 (+5.72%) | Host Callgrind, 3 repeats |
| `tabs.filament` instructions | 46,256,182 | 48,880,248 (+5.67%) | Host Callgrind, 3 repeats |
| `tabs.files` instructions | 42,790,222 | 45,163,982 (+5.55%) | Host Callgrind, 3 repeats |
| `tabs.controls` instructions | 41,877,709 | 45,193,042 (+7.92%) | Host Callgrind, 3 repeats |
| `tabs.settings` instructions | 20,473,960 | 22,142,939 (+8.15%) | Host Callgrind, 3 repeats |
| `tabs.home` instructions | 40,007,402 | 29,826,387 (-25.45%) | Host Callgrind, 3 repeats |
| `files.next` instructions | 61,137,920 | 55,965,771 (-8.46%) | Host Callgrind, 3 repeats |
| `files.previous` instructions | 60,624,439 | 55,335,144 (-8.72%) | Host Callgrind, 3 repeats |
| `dialog.open` instructions | 21,609,300 | 22,689,414 (+5.00%) | Host Callgrind, 3 repeats |
| `dialog.close` instructions | 17,457,263 | 17,706,954 (+1.43%) | Host Callgrind, 3 repeats |
| `hold.confirm` instructions | 124,079,075 | 192,105,314 (+54.82%) | Host Callgrind, 3 repeats |
| `live.tick` instructions | 4,973,562 | 5,103,922 (+2.62%) | Host Callgrind, 3 repeats |
| `idle.home` instructions | 10,228,214 | 63,821,992 (+523.98%) | Host Callgrind, 3 repeats |

## Baseline costs

**callgrind** · x86_64 · Python 3.12.3

| Interaction | Instructions | Max dev. | Wakeups | Timer callbacks | LVGL +/− | Traced blocks¹ | Peak KiB² | GC count | GC pause ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cold.home | 1,082,669,905 | 0.003% | 21 | 22 | 81/7 | 43392 | 33150.4 | 10 | 1.849 |
| tabs.filament | 46,256,182 | 0.000% | 16 | 16 | 72/70 | 1095 | 72.7 | 0 | 0.000 |
| tabs.files | 42,790,222 | 0.000% | 16 | 16 | 71/72 | 1162 | 82.0 | 0 | 0.000 |
| tabs.controls | 41,877,709 | 0.004% | 16 | 16 | 71/71 | 1048 | 67.1 | 0 | 0.000 |
| tabs.settings | 20,473,960 | 0.000% | 16 | 16 | 58/71 | 1016 | 64.0 | 0 | 0.000 |
| tabs.home | 40,007,402 | 0.000% | 16 | 16 | 70/58 | 1127 | 92.6 | 0 | 0.000 |
| files.next | 61,137,920 | 0.000% | 16 | 16 | 71/71 | 1115 | 80.6 | 0 | 0.000 |
| files.previous | 60,624,439 | 0.000% | 16 | 16 | 71/71 | 1104 | 69.2 | 0 | 0.000 |
| dialog.open | 21,609,300 | 0.000% | 16 | 17 | 21/0 | 631 | 40.0 | 0 | 0.000 |
| dialog.close | 17,457,263 | 0.000% | 17 | 18 | 0/21 | 359 | 24.2 | 0 | 0.000 |
| hold.confirm | 124,079,075 | 0.000% | 108 | 113 | 47/49 | 1030 | 64.3 | 0 | 0.000 |
| live.tick | 4,973,562 | 0.000% | 15 | 15 | 3/3 | 419 | 27.6 | 0 | 0.000 |
| idle.home | 10,228,214 | 0.000% | 327 | 326 | 0/0 | 297 | 19.9 | 0 | 0.000 |

¹ Sum of positive changes in retained tracemalloc block counts by source line.
² Peak traced bytes above the starting level.

| Interaction | Largest named native self costs |
|---|---|
| `cold.home` | `__memset_avx2_unaligned_erms`, `PyObject_Hash'2`, `_PyEval_EvalFrameDefault'2` |
| `tabs.filament` | `lv_draw_sw_blend_color_to_rgb888`, `lv_draw_sw_transform`, `lodepng_zlib_decompressv` |
| `tabs.files` | `lv_draw_sw_blend_color_to_rgb888`, `lodepng_zlib_decompressv`, `lv_draw_sw_transform` |
| `tabs.controls` | `lv_draw_sw_blend_color_to_rgb888`, `lodepng_zlib_decompressv`, `lv_draw_sw_transform` |
| `tabs.settings` | `lv_draw_sw_blend_color_to_rgb888`, `get_selector_style_prop`, `_PyEval_EvalFrameDefault'2` |
| `tabs.home` | `lv_draw_sw_transform`, `lv_draw_sw_blend_color_to_rgb888`, `lodepng_zlib_decompressv` |
| `files.next` | `lodepng_zlib_decompressv`, `lv_draw_sw_transform`, `lv_draw_sw_blend_color_to_rgb888` |
| `files.previous` | `lodepng_zlib_decompressv`, `lv_draw_sw_transform`, `lv_draw_sw_blend_color_to_rgb888` |
| `dialog.open` | `lv_draw_sw_blend_color_to_rgb888`, `get_selector_style_prop`, `_PyEval_EvalFrameDefault'2` |
| `dialog.close` | `lv_draw_sw_blend_color_to_rgb888`, `get_selector_style_prop`, `lv_draw_sw_blend` |
| `hold.confirm` | `lv_draw_sw_blend_color_to_rgb888`, `get_selector_style_prop`, `lv_draw_sw_blend_image_to_rgb888` |
| `live.tick` | `lv_draw_sw_blend_color_to_rgb888`, `_PyEval_EvalFrameDefault'2`, `get_selector_style_prop` |
| `idle.home` | `_PyEval_EvalFrameDefault`, `_PyEval_EvalFrameDefault'2`, `_Py_Dealloc` |

Spread, baseline 0.0039% and integration 0.0030%.

All 26 app and interaction combinations passed the ±1% requirement. Each
reported instruction count is the median of three fresh processes and the
spread is the largest absolute deviation from that median. The complete raw
counts, allocation sites, cProfile results and GC data are in the JSON.
[Baseline JSON](baseline-full.json) · [Integration JSON](integration-full.json)

## Baseline hit list

- **Cold Home** uses 1.083 billion instructions. Source compilation and CFFI
  binding initialization lead the Python profile. Import machinery and the
  generated binding supply most of the retained blocks. The cold window saw ten
  collections and 1.849 ms of measured GC pauses. CPython compiles the host
  binding from source during this window.
- **Stop hold** uses 124.1 million instructions, including 71.3 million in the
  software color blend routine. LVGL executed 113 timer callbacks during the
  gesture window. The allocation profile records object and label construction.
- **Files paging** uses about 61 million instructions in each direction. PNG
  decompression, image transforms and software blending account for about half
  of the Next count. Each direction creates and deletes 71 LVGL objects.
  Label construction and event callbacks are among the largest app allocation
  sites.
- **Rail taps and Tune** put most of their native cost into blending, with PNG
  decode and transforms also prominent on tabs with thumbnails. Opening Tune
  creates 21 objects, which closing Tune deletes. Color blending alone uses
  13.8 million instructions during each of those windows.
- **Live telemetry** spends 2.25 million of 4.97 million instructions in color
  blending. The baseline rebuilds three progress-bar objects. The published
  integration build updates the bar with zero object creates or deletes.
- **Home idle** records 327 simulated wakeups, 301 pointer timer callbacks
  and 25 Python timer callbacks over ten virtual seconds. Status-derived
  dictionaries in `st`, `gates` and `active_gate` appear in the allocation
  profile. GC starts from a collected heap before each measured window. All
  warm baseline windows recorded zero collections.

The published integration build does deferred rail view construction during its
first ten virtual seconds on Home. It creates 298 LVGL objects and runs three
collections in that window. The idle comparison includes that work.

## Method and provenance

The harness uses the design host renderer's XRGB8888 FULL display and stock
Python binding, with bench touch coordinates, fixed telemetry, and twelve
synthetic thumbnail files. A local replay handles Moonraker requests and
records the Stop POST. An app-wide virtual clock drives the real run loop and
motion timers. Callgrind counts instructions, cProfile and tracemalloc describe
Python work, and a native GC pass measures pauses. [Harness usage and boundaries](README.md)

The existing pthread-based host renderer reached 2.71% deviation on the
first baseline repeat set. The verified runs use a private rebuild with
`LV_USE_OS=LV_OS_NONE` and synchronous software drawing. WSL returned
`<not supported>` for `perf stat -e instructions:u`, so Callgrind 3.22.0
supplied user-space counts on x86-64 with Python 3.12.3.

Before is `/home/z/kobra/project/app`. After is the integration snapshot
published at 18:10:05 EST on December 2. During measurement, the live
`integ/app` gained pointer changes while its readiness marker still
identified the earlier snapshot. I re-created the published source at zero
patch fuzz, checked all four entries in `integ/SHA256SUMS`, and reran any
phases with uncertain provenance. The harness now checks for source edits
after each measured scenario. The live queued-pointer tree separately passed
cold Home, the Filament rail tap and Stop confirmation.

## Calibration and integration

The results are **uncalibrated** against panel CPU time. The shared panel queue
was oversubscribed, so calibration was left out of the sprint slot schedule.
The ARMv7 LVGL binary and development sysroot are cached. The runnable matching
Python 3.11/CFFI userland and a plugin-enabled QEMU ARM counter would require
additional setup, so the delivered instruction measurements are x86-64.

`PATCH.diff` adds the standalone harness and usage files under
`scratch/perf/perf-lab`. Shell and Python syntax checks passed, and the
generated patch applied cleanly with executable scripts in a fresh directory.
`READY` lists the commands used by the sprint tracks.
