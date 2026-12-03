| Interaction | Baseline instructions | Integration instructions | Δ | Flushed pixels A → B | How measured |
|---|---:|---:|---:|---:|---|
| `cold.home` | 1,079,359,158 | 1,150,716,431 | +6.61% | 768,000 → 768,000 | Host PARTIAL, 3 repeats |
| `tabs.filament` | 21,484,919 | 24,111,338 | +12.22% | 390,992 → 390,992 | Host PARTIAL, 3 repeats |
| `tabs.files` | 38,027,227 | 40,525,240 | +6.57% | 390,992 → 390,992 | Host PARTIAL, 3 repeats |
| `tabs.controls` | 17,732,100 | 21,111,369 | +19.06% | 390,992 → 390,992 | Host PARTIAL, 3 repeats |
| `tabs.settings` | 17,533,516 | 19,199,621 | +9.50% | 390,992 → 390,992 | Host PARTIAL, 3 repeats |
| `tabs.home` | 36,303,942 | 26,675,802 | -26.52% | 390,992 → 390,992 | Host PARTIAL, 3 repeats |
| `files.next` | 36,971,794 | 31,062,192 | -15.98% | 387,840 → 201,600 | Host PARTIAL, 3 repeats |
| `files.previous` | 36,468,333 | 30,407,868 | -16.62% | 387,840 → 201,600 | Host PARTIAL, 3 repeats |
| `dialog.open` | 18,438,783 | 19,813,133 | +7.45% | 396,672 → 396,672 | Host PARTIAL, 3 repeats |
| `dialog.close` | 4,835,088 | 7,065,230 | +46.12% | 420,432 → 420,432 | Host PARTIAL, 3 repeats |
| `hold.confirm` | 28,779,715 | 16,801,235 | -41.62% | 549,600 → 52,320 | Host PARTIAL, 3 repeats |
| `live.tick` | 3,451,129 | 3,325,761 | -3.63% | 168,662 → 153,758 | Host PARTIAL, 3 repeats |
| `idle.home` | 10,184,230 | 60,386,078 | +492.94% | 0 → 0 | Host PARTIAL, 3 repeats |

## Repeatability

The largest deviation from the median across all three repeats was 0.0482% for baseline and 0.0394% for integration.

## Baseline PARTIAL costs

**PARTIAL** · callgrind · x86_64 · Python 3.12.3

| Interaction | Instructions | Max dev. | Flushes | Flushed pixels | Wakeups | Timer callbacks | LVGL +/− | Traced blocks¹ | Peak KiB² | GC count | GC pause ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cold.home | 1,079,359,158 | 0.048% | 2 | 768,000 | 21 | 22 | 81/7 | 43400 | 33150.3 | 10 | 1.620 |
| tabs.filament | 21,484,919 | 0.000% | 2 | 390,992 | 16 | 16 | 72/70 | 1095 | 72.6 | 0 | 0.000 |
| tabs.files | 38,027,227 | 0.000% | 2 | 390,992 | 16 | 16 | 71/72 | 1165 | 82.2 | 0 | 0.000 |
| tabs.controls | 17,732,100 | 0.000% | 2 | 390,992 | 16 | 16 | 71/71 | 1043 | 67.2 | 0 | 0.000 |
| tabs.settings | 17,533,516 | 0.000% | 2 | 390,992 | 16 | 16 | 58/71 | 1023 | 63.9 | 0 | 0.000 |
| tabs.home | 36,303,942 | 0.000% | 2 | 390,992 | 16 | 16 | 70/58 | 1114 | 92.2 | 0 | 0.000 |
| files.next | 36,971,794 | 0.000% | 2 | 387,840 | 16 | 16 | 71/71 | 1116 | 80.6 | 0 | 0.000 |
| files.previous | 36,468,333 | 0.002% | 2 | 387,840 | 16 | 16 | 71/71 | 1111 | 69.0 | 0 | 0.000 |
| dialog.open | 18,438,783 | 0.000% | 2 | 396,672 | 16 | 17 | 21/0 | 619 | 39.8 | 0 | 0.000 |
| dialog.close | 4,835,088 | 0.000% | 2 | 420,432 | 17 | 18 | 0/21 | 372 | 24.3 | 0 | 0.000 |
| hold.confirm | 28,779,715 | 0.000% | 31 | 549,600 | 108 | 113 | 47/49 | 1033 | 64.2 | 0 | 0.000 |
| live.tick | 3,451,129 | 0.000% | 8 | 168,662 | 15 | 15 | 3/3 | 430 | 27.6 | 0 | 0.000 |
| idle.home | 10,184,230 | 0.000% | 0 | 0 | 327 | 326 | 0/0 | 306 | 19.9 | 0 | 0.000 |

¹ Sum of positive changes in retained tracemalloc block counts by source line.
² Peak traced bytes above the starting level.

## Rendering mode and Stop hold

| App pair | Mode | Baseline instructions | Integration instructions | Δ | Baseline → integration flushed pixels |
|---|---|---:|---:|---:|---:|
| Published 18:10 snapshot | FULL | 124,079,075 | 192,105,314 | +54.82% | 11,904,000 → 21,504,000 |
| Published 18:10 snapshot | PARTIAL | 28,779,715 | 14,964,864 | -48.00% | 549,600 → 50,644 |
| Published 18:23 snapshot | PARTIAL | 28,779,715 | 16,801,235 | -41.62% | 549,600 → 52,320 |

The earlier **+54.82%** comparison used FULL redraws. Its flushed-pixel totals
above are derived from the historical flush counts and the 800×480 FULL frame
size. Replaying the same 18:10 app pair in PARTIAL changes the comparison to
**−48.00%**. The retained hold animation flushes small regions around the
progress indicator, such as a 6×4-pixel rectangle at `[642, 452, 647, 455]`.
[Historical FULL report](REPORT-FULL.md) · [Matched PARTIAL hold replay](hold-partial-18-10.json)

In the current integration hold, `get_selector_style_prop`, `get_prop_core`
and `lv_event_send` each account for more self instructions than the leading
color blend routine. The two integration snapshots flushed 50,644 and 52,320
pixels in PARTIAL, respectively. The newer snapshot executed more callbacks
and recorded higher style, event-send and layout self costs.

## Baseline hit list

- **Cold Home** uses 1.079 billion instructions. Source compilation and CFFI
  binding initialization lead the Python profile. Import machinery and the
  generated binding account for most retained blocks. The cold window saw
  ten GC collections and 1.620 ms of measured pauses.
- **Files paging** uses 36.5–37.0 million instructions. PNG decompression,
  image transforms, and blending lead the native profiles. Each direction
  creates and deletes 71 LVGL objects, and label construction and callback
  registration are prominent app allocation sites. The current integration
  creates and deletes 25 objects and flushes roughly half the pixels.
- **Stop hold** uses 28.8 million instructions. Software color and image
  blending account for 10.2 million self instructions across the three
  largest blend routines. Style lookup and event dispatch also contribute.
- **Tune close** uses 4.84 million instructions. The current integration
  flushes the same total area, with higher color blend and Python interpreter
  self costs. Both arms flush more than a full frame's worth of pixels
  across their two flushes.
- **Home idle** runs 326 timer callbacks and flushes zero pixels during the
  baseline window. All warm baseline windows recorded zero GC collections.
  The integration's first ten virtual seconds on Home include deferred
  construction of 298 LVGL objects and three GC collections. It also flushes
  zero pixels in that window.

## Method and provenance

Both snapshots ran on the synchronous x86-64 LVGL build with Callgrind 3.22.0.
The stock fbdev configuration uses PARTIAL rendering, XRGB8888, two
1,080-row draw buffers of 3,456,000 bytes each, and an 800×480 display.
The harness reads the buffer dimensions from the pinned host build config.
The measured runs exercise host drawing and the app's run loop. The
results remain uncalibrated against ARM or panel CPU time.
[Stock binary configuration evidence](../lvglbuild/REPORT.md) · [Harness usage](README.md)

Each interaction has three fresh instruction samples and a separate geometry
replay checked against the counted run's flush and wakeup totals. Flushed
pixels sum the areas of all flushes, including repeats. The JSON records
each flush in order as inclusive logical `[x1, y1, x2, y2]` coordinates,
along with GC, allocation, Python and native profiles. The 18:23:18 EST
integration source was staged privately and verified against all five
hashes published with its readiness marker.
[Baseline JSON](baseline.json) · [Integration JSON](integration.json)

The smoke test booted both apps, verified the baseline live tick used dirty
rectangles in PARTIAL, and verified FULL emitted full-screen rectangles.
`PATCH.diff` contains the standalone harness source and usage files.
