# ACE Pro and Filament prototype

The Filament screen uses the 368 × 280 ACE Pro at (104, 72), four fixed slot rows, the detail and dryer line, and the existing action handlers. The slot rows and photographed bays share one selection state. Printing and loading select the matching slot and tint its LED with the prototype accent. An idle selection uses white. The prototype Home uses a static frame from the printer-only render, fitted offline to the existing 304 × 404 `hero.bin` size.

## Compositor

Rinkhals’ LVGL binding exposes the canvas layer API, including an image draw descriptor with blend mode and recolour. The widget inflates the base, draws contiguous empty runs with NORMAL, then draws the loaded-spool masks and selected LED with ADDITIVE. The hidden canvas writes into the same buffer that the visible `lv.image` reads. Each scratch layer is released after synchronous drawing, and the canvas is deleted after each composite. The visible image retains 412,160 pixel bytes. Four transparent hit targets share the manifest’s split bounds, including their outer edges.

The widget carries its image across Filament rebuilds. It recomposites when the colours, selected bay or LED colour changes. A missing manifest or unreadable layer hides the ACE and leaves the flat rows and actions usable. A failed composite detaches the image source and releases its buffer. Host checks started from a visible render, forced a same-length corrupt zlib patch, verified the image and buffer were cleared, then recovered in another state. Repeated requests for that corrupt patch and repeated mounts with an absent manifest each emitted one warning.

The first supplied pack disagreed with the PNG reference at partial alpha. The lead corrected the shared pack and PNG masters. The delivered prototype uses ACE v4, pack `06b5baa9d74382a5eba302977bc0faa6d7f792b6da7272aa9d752326583d33bd`. The base and empty patches carry the lead’s RGB666 dither, black frame edges, clearer lid and wound-filament texture. The widget uses the supplied XRGB, straight-alpha patches and masks directly.

## Host evidence

| Reference state | Changed RGB pixels in the 368 × 280 framebuffer crop |
|---|---:|
| `FFFFFF / 9EA6B4 / 212721 / empty`, selected 1, LED `FFFFFF` | 0 |
| `E53935 / F2C200 / empty / 2E7D32`, selected 2, LED `4FD88A` | 0 |
| All empty, LED off | 0 |
| `FFFFFF / 9EA6B4 / 212721 / A442EB`, selected 4, LED `FF6A1A` | 0 |

All seven Filament screenshots also matched the corresponding reference crops with zero differing RGB pixels. A separate buffer check matched all 16 slot-occupancy combinations, including disjoint empty runs. The owner fixture uses `F2F2EE / 9EA6B4 / 212721 / empty`. A bay 3 tap moved the selection to slot 3. A tap on row 4 selected the empty bay and lit its LED. The injected bay tap left the selection on slot 2 while loading and printing. The all-empty screen retains a selected row and its idle LED. The isolated test also exercises all empty with selection cleared. [Host captures](host) · [Widget exactness](host/exactness.json) · [Screen exactness](host/screen-exactness.json)

The WSL-native v4 benchmark used 40 warm state changes, with framebuffer captures outside the timed interval. The LVGL compositor took **1.66 ms median / 2.20 ms p90**. A NumPy-free comparison using the existing tint worker’s channel tables took **25.36 ms / 49.32 ms** and produced the same buffer hashes. Host RSS was 28,660 KiB before the widget and 28,756 KiB after the timed changes, a process-level delta of **+96 KiB** that includes LVGL and allocator behavior. The image itself retains 412,160 bytes. [LVGL samples](host/host-widget.json) · [Python samples](host/host-python.json)

## Panel verification

The first preflight saw no `K3SysUi` process during the lead’s stockload trial. Panel work paused under `scratch/perf/BRIEF-COMMON.md` and resumed after the restoring reboot and clearance. The run used ACE v3 (`c3bb183f…`) and the six-hunk patch available at the time. The live Moonraker read differed from the specified palette or occupancy. The owner screenshots use the requested `F2F2EE / 9EA6B4 / 212721 / empty` through the local fixture. The bay 3 tap and row 4 tap landed and updated the row ring and LED. Loading and printing left selection on slot 2 after a bay tap. [Owner](panel/01-owner.png) · [Bay 3](panel/02-bay-3.png) · [Empty slot selected](panel/07-empty-slot-selected.png)

| Panel measure | Result |
|---|---:|
| Composite, 40 warm state changes | 31.62 ms median / 104.51 ms p90 |
| First Filament entry, screen body / full render | 470.79 / 487.64 ms |
| Re-entry with a new ACE widget, screen body / full render | 164.20 / 185.92 ms |
| Warm Filament rebuild, 7 samples, screen body / full render median | 147.42 / 158.48 ms |
| Isolated benchmark RSS, before / after | 20,916 / 20,528 KiB (−388 KiB) |
| Test application RSS, Home / first Filament capture | 26,236 / 26,280 KiB (+44 KiB) |
| MemAvailable, before test / after restore | 84,904 / 85,988 KiB |
| Lowest sampled MemAvailable during the run | 70,676 KiB |

Composite time includes file reads, zlib inflate and synchronous LVGL drawing. The screen body measurement covers `scr_filament()` and the full render includes layout and screen loading. The first-entry and re-entry measurements use new widget instances. The warm builds reuse the visible image. Process RSS includes allocator and renderer activity, and the retained pixel allocation is 412,160 bytes. [Composite samples](panel/panel-widget.json) · [App build samples](panel/app-metrics.json) · [Memory log](panel/memory.log)

All four isolated 368 × 280 crops had zero differing pixels against `ace_preview.compose()`. Six full Filament screenshots also matched in their ACE region. The all-empty screen request accepted fresh telemetry before repaint and stored the previous framebuffer. That screenshot is marked as pre-repaint. The isolated all-empty panel proof passed. The capture guard now waits for the rendered view signature to match. The panel comparisons use the retained v3 masters. [All-empty widget crop](panel/exact-empty.png) · [Widget exactness](panel/exactness.json) · [Screen exactness](panel/screen-exactness.json)

The runner verified one restored `python main.py` with cwd `/useremain/home/rinkhals/apps/90-kobra-ui`. The printer lacked `rmdir`, so release required a separate removal of the verified empty lock after restore. The runner now uses the brief’s `rm -rf` release after checking the lock owner. The lead directed that v4 remain a host-only update. The unused recapture entry and printer-side test copy were removed. [Session log](panel/session.log)

## Layout

The current spec aligns the status with the material line and gives the caption the full remaining row width, so `Yellow` fits beside `In toolhead`. The updated design baseline shows `45° · 3 materials` in the three-material dryer action. The lead’s current patch is applied as supplied, including the r4 detail strings. The newer baseline’s `accent()` renders silver for yellow in the v4 loading and printing captures. The earlier v3 panel captures retain the yellow accent and detail copy from that baseline. [Colourful capture](host/03-colourful-toolhead.png)

## Handoff

`PATCH.diff` applies to the UI prototype’s `main.py` with `patch -p1`. Install `ace_widget.py` alongside `main.py` and copy the corrected ACE pack under `assets/ace/`. `KOBRA_ACE_DIR` can point to an alternate pack. For test copies, `KOBRA_PID_PATH` and `KOBRA_LOG_PATH` set isolated paths. The local Home asset was replaced only in `proto_fil`; the lead’s printer-only Home runtime is separate from the Filament patch. [Patch](PATCH.diff)
