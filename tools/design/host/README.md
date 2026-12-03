# Host renderer (headless, WSL)

Renders the screen app on the laptop with pixel output that matches the panel, so visual work can iterate in
seconds without the panel lock. Any track can use it.

**What it is.** An x86-64 build of the printer's exact LVGL (Rinkhals fork `b9fafb8`, the port's `lv_conf.h`;
the only change is vector graphics/ThorVG/Lottie off, which the app doesn't use), loaded through the stock
Python binding (byte-identical `__init__.py`, the `.so` symlinked under the name it expects). LVGL renders in
FULL mode into an XRGB8888 buffer; `sim.py` drives touches from a script and saves PNGs. The app (`main.py`)
runs unchanged.

**Data.** `fakemoon_host.py` listens on :7199. GETs go to the real Moonraker through an ssh tunnel
(127.0.0.1:17125 → printer :7125, reads only), with print state overlaid from `fake.json`; every POST/DELETE is
swallowed and logged. Reads are recorded under `/home/z/design-host/rec` and replayed when the tunnel is down
(e.g. while the printer reboots), so renders keep working offline.

## Setup (once)
```
bash build.sh        # → /home/z/design-host/liblvgl-host.so (clang-18)
bash setup_py.sh     # → /home/z/design-host/pylv/lvgl (prints "ok …" when the binding loads)
```
Needs `/home/z/venv-design` with cffi, Pillow and imageio-ffmpeg (FFmpeg for the thumbnail converter).

## Round 5

Run `bash tools/host-r5.sh host` from the design folder in WSL. This prepares synthetic thumbnails and
runs the full round-four matrix plus round-five cases. `bash tools/host-r5.sh panel` rehearses the exact
re-capture order against the same isolated :7199 fixture. The runner checks text fit and apostrophes,
and measures at least 16 px between visible top-bar items in each captured scenario.
Run `python3 tools/measure-r5.py host` to check the rendered pixels with the round-three review tools.
The same command with `panel` checks the physical PNGs.

## Round 4

Run `bash tools/prepare-r4.sh` from the design folder in WSL. Then run
`bash tools/host-r4.sh all`, or choose `browse`, `printing`, `finish` or `system`.
The fixture uses synthetic data on :7199. The renderer checks problem-chip width and long mode
and verifies that the Print frame stays unchanged beneath Tune as telemetry updates.

## Round 3 archive

From the design folder in WSL, run `bash tools/prepare-r3.sh`. This builds the fixture thumbnails from
the already extracted plate images in `/home/z/design-host/cache`. Then run `bash tools/host-r3.sh browse`,
`bash tools/host-r3.sh printing` or `bash tools/host-r3.sh system`, one at a time. Round 3 uses a synthetic
local server on :7199 with the same scenarios and label checks as the panel driver. The printing group also
compares the framebuffer before and after telemetry changes with Tune open.

## Earlier rounds
```
bash run.sh SCRIPT OUTDIR [APPDIR]     # APPDIR defaults to scratch/design/app
bash run.sh s_all.txt ../after-host     # every screen and state, h01–h31
```
Script lines: `wait S` · `tap X Y` · `hold X Y S` · `press X Y` · `release` · `shot NAME` · `fake JSON`
(replaces `fake.json`, e.g. a printing or paused state) · `# comment`. Coordinates are panel pixels, the same
as the panel capture scripts (`../tools/cap_r.sh`).

`run.sh` prints the swallowed POSTs and the `Traceback` count from the app log (`/tmp/kobra-ui.log` in WSL).

## Limits
- Timing and FPS mean nothing here (x86, FULL render mode). Measure motion and performance on the panel.
- Fonts come from `../assets/src-fonts` (the same Inter files the printer loads).
- The clock is pinned to US Eastern so shots are comparable.
