# perf-lab

Measure Kobra S1 UI work on the WSL host with a fixed catalog, touch sequence and
virtual clock. The default run prints a Markdown table and writes full JSON.

~~~sh
cd /home/z/kobra/scratch/perf/perf-lab
./run.sh /home/z/kobra/project/app --repeat 3 --json baseline.json
./run.sh /path/to/app tabs files.next --json candidate.json
./compare.sh /path/to/baseline/app /path/to/candidate/app tabs files live --repeat 3
./run.sh /path/to/app live --render-mode full --json full.json
~~~

With no scenario arguments both scripts run all 13 interactions. Select a group
with cold, tabs, files, dialog, hold, live or idle, or give a full name from the
table. Put the scenario arguments before the options. --no-python skips the
Python and GC passes for a quicker instruction comparison. --repeat 3 retains
the three raw measurements, takes their median and exits 2 if any is more than
1% away from the median. --json sets the output path, which defaults to
perf-lab-run.json or perf-lab-compare.json in the current directory.
Both commands default to `--render-mode partial`. Use `--render-mode full`
to reproduce the earlier headless rendering setup with one full-screen buffer.

## Setup

Use the existing [host renderer setup](../../design/host/README.md), including
~/design-host/pylv and ~/venv-design/bin/python. Run ./setup.sh once. It builds
the same LVGL source and renderer config with LV_USE_OS=LV_OS_NONE so drawing
executes synchronously and instruction counts are independent of native draw
thread scheduling. The output goes to ~/.cache/kobra-perf-lab. Set
PERF_LAB_DESIGN_HOST to locate the original renderer, PERF_LAB_HOST to relocate
the synchronous build, or PERF_LAB_PYTHON to use a different Python. The harness
needs clang-18, a C compiler, binutils, Valgrind and its headers.

The harness probes perf stat instructions:u first and falls back to Callgrind
when the PMU cannot count it. Select a backend with --backend callgrind or
--backend perf. PERF_LAB_PERF can point to a kernel-specific perf binary.
Native LVGL counters and hotspots come from Callgrind in either mode.

## Measurement boundaries

- A fresh Python process, LVGL display and private cache start each sample.
  Cold Home includes app/LVGL import, app initialization, the first offline
  frame, synthetic catalog hydration and the initial Home render within a
  650 ms virtual window. Python interpreter startup precedes the window.
- Taps include 110 ms down and 320 ms after release. The Stop hold includes
  1,230 ms down and 320 ms after release. The harness verifies the resulting
  fake cancel POST after closing the measurement window. Dialog is Print → Tune.
- Files next/previous use a fixed 12-file catalog with six real PNG thumbnails
  on each page. Navigation setup is outside the measured window.
- The live interaction applies a fixed progress, layer and temperature update
  immediately before a 400 ms window. Idle Home advances 10,000 ms of virtual
  time from the first Home setup, including any deferred view construction.
  Wakeups count simulated wait returns through the app's run loop.
- The headless display uses the stock fbdev PARTIAL configuration on an
  800×480 XRGB8888 display. The pinned driver specifies two 1,080-row draw
  buffers of 3,456,000 bytes each. The host build's fbdev config supplies those
  sizes. Both app snapshots use the stock driver. The display uses local
  fonts, generated PNGs and a synthetic pointer. DRM, framebuffer
  scanout, software rotation and physical I/O are absent. The in-process
  Moonraker replay serves fixed JSON and records writes. Socket connects are
  blocked. Worker thread inputs are delivered at explicit boundaries, so cost
  primarily reflects UI work.
- GC pauses come from their own native pass. cProfile and tracemalloc share a
  second native pass, so the profile timings include tracer overhead.
  Tracemalloc reports positive differences in retained blocks by source
  line and peak extra traced bytes. Temporary allocation events that disappear
  before the ending snapshot are represented only in the peak. It measures Python
  allocator activity and excludes native LVGL allocation.

Each JSON row includes the raw instruction counts, top native and Python
functions, allocation sites, GC counts and pause duration, LVGL object
lifecycle call counts, timer callbacks and display flushes. `flushed_pixels`
is the sum of rectangle areas, counting repeated pixels on each flush.
`flush_rectangles` lists each LVGL flush in order as inclusive logical
`[x1, y1, x2, y2]` coordinates. A separate replay records the geometry and
checks its flush and wakeup totals against the instruction pass. The Markdown
tables show flushed-pixel totals, and the JSON identifies the render mode,
draw buffers and LVGL build. Use the same renderer and backend for both arms.
The harness checks the app's Python source hashes before the run and after
each scenario to catch edits during measurement.
