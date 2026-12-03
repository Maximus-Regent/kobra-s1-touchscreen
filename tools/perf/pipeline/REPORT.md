# Kobra S1 display and input pipeline

## Fix round

`PATCH.diff` applies with `patch -p1` to `project/app` and `scratch/perf/baseline`. The resulting files match the track copies byte for byte. The host checks use the native Rinkhals LVGL fork and Python binding for clicks, wake, and thumbnail pixels, and simulated DRM for failure and recovery. [Patch](PATCH.diff) · [Local checks](verify-local.sh)

| Finding | Status | Evidence |
| --- | --- | --- |
| F1 · Crash frame | Confirmed on the panel | The final flush mirrors damage into fb0 before it queues the flip. An idle frame retained the same digest across SIGKILL and fbcon restore. SIGTERM and `hard_exit(3)` restored fbcon before the helper ran. |
| F2 · Disabled plane after process death | Confirmed on the panel | With a non-master card0 fd held open, SIGKILL left the primary plane at fb ID 0. `kms_restore.py` reapplied the recorded fbcon route and restored fb ID 73 while that fd was still open. The supervisor invokes it after the child exits, and `app.sh stop` invokes it before writing the stopped frame. |
| F3 · Partial-frame fallback | Implemented, host checked | Forced mid-flush and missing-flip paths both copied the full shadow to fb0, preserved untouched regions and invalidated the active screen and top layer before the next refresh. |
| F4 · Backlight | Confirmed on the panel | SIGTERM, `hard_exit(3)` and the SIGKILL recovery helper restored brightness to 255 from 70. Startup sets it to 255 before initialization. Wake waits for presentation before increasing brightness. |
| F5 · Pacing and rotation | Panel cadence measured | A 2 s forced small-damage run presented 82 frames. Adjacent flip timestamps were 13.12 ms median and 78.72 ms p95. The long gaps cover multiple vblanks. Full-width damage rotates once and copies contiguous rows. Narrow damage retains direct rotation into both destinations. |
| F6 · Thumbnails | Implemented, native host checked | Picked the 200×70 source for 194×66 and the full source for 232×70. The libpng worker ran at nice +19, and decode stayed deferred under 72 MiB. Native LVGL showed the expected BGRA pixel. The 2 MiB LRU pins live descriptors and drops a native cache entry before eviction. It leaves all entries intact if a reservation cannot succeed. |
| F7 · Compatibility and API | Implemented | `thumb_box` keeps the legacy signature, including `small=True`. The KMS API and transition ownership are below. |
| F8 · Second page | Implemented, host checked | Both pages matched the initial fb0 bytes before the first flush. Alternating partial flips preserved preceding damage. |
| F9 · Retry | Confirmed on the panel | A foreign DRM master held the app on fbdev at 81,008 KiB available. After that master closed, the app took KMS over on its next 10 s retry and scanned page 71 at 81,992 KiB. The retry seeds both pages from fb0 and checks memory above 60 MiB after allocation. Settings reports the active path. |
| F10 · Pack publication | Implemented, host checked | Pack generation flushes and fsyncs a temporary file before rename. Flash staging also verifies size and renames a sibling temporary file. A held mmap still hashed to the old bytes after replacement, and a new reader saw the new bytes. Five-angle trimming still passed. |
| F11 · Existing behavior | Preserved | Exclusive touch grab, calibration, rotation, startup rendering, and bounded flip wait remain in use. The axis-reset packet is still sent at startup. |
| P0 · Lost taps | Reproduced and fixed on host and panel | Physical stock → queued results were **0/2 → 2/2** at 50 ms, **0/4 → 4/4** at 150 ms and **0/6 → 6/6** at 300 ms. The larger native host bursts delivered **0/3 → 3/3**, **0/7 → 7/7** and **0/12 → 12/12**, with PRESSED, RELEASED and CLICKED checked for each tap. |
| Wake ownership | Host and panel checks passed | The physical app reached brightness 255 during the wake contact. That contact caused no click, and the tap sent 150 ms after release caused one. The pointer owns the contact through lift. |
| Main loop | Host checked | One `select()` takes the evdev and DRM fds and the deadline from `lv.timer_handler()`. The fbdev driver's monotonic tick stays in place. The LVGL pointer timer runs only during a contact for long-press and scroll handling. |
| Nice +10 vs 0 | Paired on the panel | Nice 0 reduced pooled scanout median from 10.63 to 7.43 ms and p95 from 157.74 to 12.44 ms across 24 taps each. Idle gklib CPU was 8.23–8.29% at +10 and 8.23–8.45% at 0. Median query RTT rose at nice 0. The app sets `oom_score_adj` to +250 and leaves the launch priority choice with the lead. [Kernel report](../kernel/REPORT.md) |

The 72 MiB thumbnail gate defers cache misses until there is headroom, so a tile can show an empty thumbnail box in the meantime. PNG decoding uses one worker and caps a source at 4 MiB decoded. Scaling and LVGL descriptor calls run on the UI thread, one result per background timer tick. The pointer preserves the order of reports delivered by evdev. If the kernel reports `SYN_DROPPED` after a ring overflow, the app resets the interrupted contact and waits for a new tracking ID.

An uncatchable process death can interrupt a full fb0 mirror or briefly leave the plane disabled before the supervised helper runs. The implementation reduces that interval by mirroring before the flip and restoring immediately after the child exits. A true foreign DRM master retains ownership until it releases the device.

### Physical verification

The successful slot interleaved six runs in the order below. Each run warmed the Home view, injected 12 taps on the same inert button and used the review's DRM probe to follow the CRTC framebuffer ID and sample the button pixel. Each arm had 24 attempted taps. Per-run p95 uses nearest rank, so it equals the largest observed value in a 12-tap run. The latency includes the pixel sampler's polling delay. Klipper responsiveness is the round-trip time through fake Moonraker for `GET /printer/objects/query`. The fixture verified `oom_score_adj=250` on the test app and `nice=-5` on gklib throughout. The lowest MemAvailable sampled during the six latency runs was 75,668 KiB. The slot restored one deployed app, PID 3818, then released the lock. [Physical trace](results/fix-round/panel.log) · [Scanned-pixel probe](fix_panel_probe.py)

| Run | Scanned-pixel samples | Touch-to-pixel median / p95, ms | gklib CPU | Query RTT median / p95, ms |
| --- | ---: | ---: | ---: | ---: |
| Baseline +10, run 1 | 12/12 | 25.61 / 52.70 | 7.83% | 186.43 / 381.32 |
| Pipeline +10, run 1 | 12/12 | 10.44 / 202.87 | 8.29% | 198.59 / 370.29 |
| Pipeline 0, run 1 | 12/12 | 7.33 / 12.44 | 8.45% | 238.71 / 329.06 |
| Baseline +10, run 2 | 11/12 | 28.81 / 96.17 | 8.67% | 212.33 / 285.34 |
| Pipeline 0, run 2 | 12/12 | 7.54 / 20.21 | 8.23% | 220.51 / 429.65 |
| Pipeline +10, run 2 | 12/12 | 11.53 / 157.74 | 8.23% | 197.11 / 338.95 |

Pooled observed medians were **27.42 ms** for baseline, **10.63 ms** for pipeline at nice +10, and **7.43 ms** for pipeline at nice 0. Pooled p95 was 81.68, 157.74 and 12.44 ms respectively. One baseline sample did not change the probe pixel within 1 s and is excluded from its percentiles.

The earlier bimodality recurred at nice +10. Five of 24 candidate samples took 53.71–202.87 ms. Their flush intervals consumed 28–101 ms wall time and only 1.6–2.4 ms of UI-thread CPU. In the 202.87 ms case, the press reached LVGL at 10.22 ms and the app began the flip ioctl at 200.05 ms. In the 157.74 ms case those points were 1.45 ms and 155.81 ms. The matching phase traces show no GC or thumbnail decode/publish overlap in those five windows. Most of the delay occurred before flip submission while the UI thread was off CPU. The trace does not identify which competing process or kernel work held it off CPU. [Phase summary tool](summarize_panel.py) · [First candidate trace](results/fix-round/candidate-r1.trace.json) · [Second candidate trace](results/fix-round/candidate-r2.trace.json)

Recommend evaluating nice 0 for idle UI use. It substantially shortened the touch tail with similar measured idle gklib CPU. Median Moonraker query RTT increased by 23.40 and 40.12 ms in the paired runs. Keep +10 for printing or unknown state pending a loaded comparison. The supervisor still defaults to +10.

The focused replay used the same panel slot for stock and queued burst injection. The stock app delivered zero clicks in all three valid windows. The candidate delivered all 12 and repeated the wake check. A SIGKILL with another, non-master card0 fd open reproduced the disabled primary plane at fb ID 0. The restore helper switched it to fbcon, raised brightness to 255 and preserved the idle fb0 digest `17e49363526010366c90b1280af6b2e0`. The graceful SIGTERM and `hard_exit(3)` cases restored fbcon and brightness before the external helper ran. The replay restored one deployed app, PID 3936, and released the lock. The runner copied the raw traces to the workspace before removing its staged printer files. [Focused panel trace](results/fix-round/recovery/panel.log)

The first two holds ended before the deployed app stopped. The first fake proxy readiness check was too early, and the second hold hit the memory guard at 61,712 KiB while the proxy overlapped the deployed UI. The third reached a ready baseline, then stopped on the vendor's `timeout` syntax and restored one deployed app, PID 2299. The runner now stages after locking, stops the deployed UI before launching the fake proxy, and uses the vendor's `timeout -t` flag. The Bash waiter checks the FIFO via one shell-only SSH request every 45 s. [Memory guard trace](results/fix-round/reserve-hold.log) · [Timeout trace](results/fix-round/timeout-abi-hold.log) · [Panel runner](fix-panel.sh)

The previous Opus panel review measured an earlier pipeline revision at nice +10. These are touch-to-scanned-pixel measurements. [Original panel trace](../../review/pipeline/session.log)

| Earlier run, 12 taps per run | Touch-to-scanned-pixel median | p95 |
| --- | ---: | ---: |
| Baseline 1 | 30.74 ms | 96.23 ms |
| Candidate 1 | 11.46 ms | 64.16 ms |
| Baseline 2 | 39.26 ms | 73.16 ms |
| Candidate 2 | 43.11 ms | 170.23 ms |

The earlier candidate's slow samples clustered near the beginning of run 2, including 170.23, 93.25 and 70.82 ms. A single 13.12 ms vblank wait cannot account for those delays. The trace lacks matching app-side timestamps for GC, thumbnail work, flush and flip submission, so it does not identify the cause. The new fixture logs those phases using the same monotonic clock as the scanned-pixel probe. The paired order is baseline/+10, candidate/+10, candidate/0, baseline/+10, candidate/0, candidate/+10, with 12 taps per run. It also logs gklib CPU, nice and `/printer/objects/query` RTT through the fake proxy. [Panel runner](fix-panel.sh) · [Trace summary](summarize_panel.py)

## Historical experiments before the fix round

Tests use the 800 × 480 Kobra S1 panel, the installed Rinkhals LVGL binding and a separate app copy connected to the fake Moonraker proxy. The deployed app is restored after each session.

## Panel and driver

- `rockchipdrmfb` exposes a single XRGB8888 page with 3,200 bytes per row and 1,536,000 total framebuffer bytes.
- The sole DRM plane exposes no programmable rotation or reflection property. Its active mode reports a 31.25 MHz pixel clock and 820 × 500 totals, about 76 Hz from those timing registers.
- The installed LVGL binary configures two 1,080-row draw buffers in PARTIAL mode and rotates the damaged rectangle through a temporary buffer before copying to fbdev. These LVGL draw buffers are separate from hardware scanout.
- This fbdev driver installs its own `CLOCK_MONOTONIC` LVGL clock. The original Python `tick_inc` loop therefore makes redundant calls.

## Method

`panel_bench.py` runs the app's actual LVGL and evdev code on the printer. It timestamps each refresh with at least one completed fbdev flush and sums flush callback durations for that frame. A separate process injects touch packets at irregular intervals to a no-op button, recording time immediately before the evdev write. The app records when LVGL sends the pressed event and when the following flush completes. This measures kernel-input-to-framebuffer latency and excludes touch-controller and scanout timing.

The workload includes quiet Home, a continuously invalidated 240 × 72 region on Home, forced full Home redraws, synthetic taps, and alternating Home and Files. Forced invalidation feeds the renderer as fast as the configured refresh deadline permits. Process and UI-thread CPU time are sampled independently over each phase. The same fake proxy serves read-only Moonraker data in all runs. Each figure reflects the named workload under the services running on the panel at the time.

## Initial panel run

Stock LVGL, nice +10, existing print catalog and real read-only telemetry behind the fake proxy. Timings are median / p95 in milliseconds. The small dirty rectangle intersects the visible Home thumbnail, so it measures the cost of redrawing that thumbnail as well as the new control.

| Variant | Small redraw FPS | Full redraw FPS | Touch presses seen | Input to press | Input to flush | Full flush |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline, 33 ms timers | 13.88 | 6.45 | 13/20 | 19.03 / 30.74 | 88.13 / 448.06 | 8.18 / 12.35 |
| Honor handler deadline, 33 ms timers | 14.26 | 6.96 | 19/20 | 28.03 / 34.30 | 78.34 / 154.10 | 7.92 / 10.82 |
| Handler deadline, 16 ms refresh and input | 16.58 | 6.94 | 20/20 | 8.84 / 15.68 | 63.73 / 113.54 | 8.10 / 23.52 |

The third run captured all touches but its harness stopped before navigation because the last synthetic release process had not yet exited. The harness now waits for that process to finish before advancing. The normal app was restored after the run. Full-screen redraws used one flush in all three variants. That shows LVGL submitted a complete screen, while the single active scanout page may still be read during the software copy.

## Candidate patch

`PATCH.diff` changes `main.py` and adds `fbdev_180.py`, `kms_display.py` and `thumb_cache.py`. Apply it with `patch -p1` at the app root. It uses 16 ms display and LVGL animation timers, 8 ms evdev reads, and the deadline returned by the timer handler. The first frame is rendered and submitted before restoring brightness. Wake-up schedules a refresh at the end of the current handler iteration before raising brightness.

The framebuffer helper uses the installed LVGL rotation routine. It can rotate directly into a single mapped fbdev page or assemble complete frames for a DRM flip. One complete software draw buffer remains available for a whole-screen change. The display-size thumbnail cache keys files by identity, modification time and target geometry. Its 2 MiB budget includes live descriptors borrowed by images, and the hidden renderer can retain one target-size working buffer. It prefers the full embedded plate thumbnail and caps scaling at the source's pixel dimensions. If an image cannot use the cache, the app draws it through the original LVGL source path. The turntable helper and packer are separate files for the Home integration. [Merge patch](PATCH.diff)

The benchmark uses 48 available 304 × 404 light-off frames from the trial export. Its raw packs are staged under `/useremain/tmp/pipeline/turntable` on flash. The newer master manifest specifies 72 frames per light state at 320 × 428 with a black background and separate cropped spool masks. The final set was still incomplete during validation. At that size the two base sets need 75.23 MiB in ARGB/XRGB8888, 56.43 MiB in RGB888 or 37.62 MiB in RGB565. A five-frame ARGB/XRGB window for one light state needs 2.61 MiB of pixel pages. Mask assets and draw work add to those amounts. [Master manifest](../../../project/model3d/device/kobra_combo_master/manifest.json)

Subsequent panel preflight recorded working fbdev and DRM vblank intervals of approximately 13.1 ms. The following app run had a concurrent deployed process and did not acquire exclusive evdev access. I canceled it and verified normal-app restoration. I excluded those performance samples. The benchmark now checks that the deployed app stopped and requires a successful exclusive grab on LVGL's own descriptor before injecting touches.

| Turntable format | Bytes per frame | 72 frames, one light state | 144 frames, two light states |
| --- | ---: | ---: | ---: |
| ARGB8888 | 491,264 | 33.73 MiB | 67.46 MiB |
| RGB888 | 368,448 | 25.30 MiB | 50.60 MiB |
| RGB565 | 245,632 | 16.87 MiB | 33.73 MiB |

An eight-frame ARGB8888 LRU accounts for 3.75 MiB of pixel data. Five ARGB8888 neighbors account for 2.34 MiB. The file-backed helper retains one stable LVGL descriptor per frame and can discard mapped pages outside the active neighborhood. RGB888 and RGB565 packs are composited against a fixed background during conversion. ARGB8888 preserves transparency.

The KMS probe found support for dumb buffers and monotonic vblank timestamps. The stock UI holds `/dev/fb0` and a newly opened DRM descriptor was master. The CRTC selected the requested framebuffer after a 3.79 ms flip. It returned to the original framebuffer on explicit restore and on a test process exit with its live scanout descriptor still open. [KMS probe trace](results/integrated/panel.log)

The queued performance run encountered an SSH timeout and connection reset while the render track held the lock. It did not acquire the lock or stop the app. Later status checks succeeded and showed continuous printer uptime. A subsequent attempt found the deployed supervisor still bringing up the app after another track released the panel and stopped before drawing. The harness now gives an ongoing restoration up to 20 seconds to produce the normal app process.

### Turntable helper

Run `python3 pack_turntable.py path/to/light_off light-off.raw --format argb8888` on the build machine. Pass `--expected-frames 72` for the completed master. `--step 2` retains every other numbered view. Target storage is a regular file on flash. Use a separate pack per light state. On the panel, create `Turntable(lv, asset_path, 304, 404)` for the measured assets and call `pack.show(image, frame_index)` from the LVGL thread. Use `320, 428, 'xrgb8888', expected_frames=72` for the opaque master. Keep `pack` alive while the image references its descriptors. The helper trims mapped pages outside the five-angle window every fourth source change. Preserve a live reference to the previous pack until the image has changed source when switching light state.

The design3d track separately measured cold/warm median reads of 5.97/1.10 ms for 320 × 428 XRGB8888 on this printer. Its corresponding RGB888 numbers were 4.70/0.85 ms and its RGB565 numbers were 3.54/0.55 ms. Those are flash read times for the padded frames and precede decoding, rendering and flush. [Design3d I/O trace](../../design3d/perf/formats/io.log)

In the design3d panel sweep, median update times for 320 × 428 were 8.20 ms for XRGB8888, 8.58 ms for RGB888 and 9.49 ms for RGB565. PNG with an eight-frame cache took 35.23 ms across all angles and 7.34 ms when cycling just eight already decoded angles. Raw process RSS stayed near 19 MiB in that single-image benchmark. The warm PNG loop ended near 23 MiB. These figures independently compare formats at the larger Home dimensions. [Design3d panel trace](../../design3d/perf/formats/session.log)

The 1:1 hero crop comes from design3d's 320 × 428 XRGB panel format trial at logical coordinates (104, 52). It shows the test asset at the display size without resampling. [Hero crop](results/design3d/hero-320x428.png) · [Original panel capture](../../design3d/perf/formats/design3d-xrgb8888-zlib-f000.png)

### 304 × 404 panel sweep

On the printer, `turntable_bench.py` swapped 96 frames through one LVGL image and called `lv.refr_now` after each swap. Saturated throughput counts completed framebuffer updates and can exceed the panel's 76 Hz scanout. The isolated benchmark uses nice +10 and the stock rotated fbdev path unless marked otherwise. RSS is the maximum sampled process RSS before taking a verification screenshot.

| Format and access | Median / p95 frame, ms | Updates/s | RSS, MiB |
| --- | ---: | ---: | ---: |
| File PNG, cache disabled | 34.16 / 69.67 | 25.81 | 20.26 |
| Eight PNG angles, all already cached | 6.89 / 10.34 | 127.11 | 23.34 |
| Sweep 48 PNG angles, first eight prewarmed | 39.54 / 286.61 | 13.09 | 23.93 |
| ARGB8888, whole 48-frame set read into RAM | 5.95 / 62.32 | 74.34 | 42.54 |
| ARGB8888, flash mmap without trimming | 6.58 / 41.46 | 90.16 | 42.59 |
| ARGB8888, flash mmap with five-angle window | 6.34 / 8.35 | 137.83 | 22.66 |
| RGB888, flash mmap without trimming | 7.27 / 31.40 | 100.36 | 36.96 |
| RGB565, flash mmap without trimming | 7.60 / 27.18 | 93.17 | 31.36 |
| RGB565, flash mmap with five-angle window | 7.24 / 11.34 | 125.40 | 21.46 |

The final ARGB8888 framebuffer hashes match native PNG decoding exactly. Even a file-backed mapping accumulated roughly 22 MiB of resident pages over a full sweep at 48 frames without periodic trimming. The five-angle window added 2.28 MiB to this process. Per-run tail times are sensitive to other CPU activity.

### Decoded thumbnail cache

In a separate diagnostic session, the 16 ms refresh, 8 ms input timer and 2 MiB LVGL decoded-image cache presented 51.40 small redraws/s and 19.14 full Home redraws/s. All 20 presses reached LVGL, with 6.16/9.87 ms median/p95 input-to-press and 12.59/48.45 ms to the following recorded flush. Full framebuffer flush time with the stock driver was 7.97/30.97 ms. Navigation from `App.go()` to a completed flush was 164.09 ms median. These are standalone run numbers. The paired session alternates variants while keeping the panel slot and reports run-to-run spread.

The CFFI NEON test initially failed to resolve its exported symbol because the test `.so` only had a GNU hash table. The WSL build now emits both ELF hash tables for the printer's uClibc loader. The separate fused-copy run stopped at setup because the benchmark parsed an empty draw-buffer count as an integer. It now defaults to one buffer when the override is empty. The tables below use the corrected harness.

Moonraker worker traces collected 44 JSON reads and 12 ZIP entry reads during the cached run. JSON took 0.83/1.17 ms thread CPU and 0.84/7.37 ms elapsed. ZIP took 1.71/3.31 ms thread CPU and 4.46/8.48 ms elapsed. The elapsed times include I/O and CPU scheduling and bound the time spent inside each call. The trace does not measure time other threads actually spent waiting for the GIL.

### Memory incident and limits

The normal app did return after the reserved session, once its supervisor finished the stock UI timeout. The lead diagnosed an OOM kill of `K3SysUi` earlier in the afternoon and initiated a maintenance reboot. The newer rules require more than 60 MiB of `MemAvailable`, small `/tmp` usage, and roughly 10–15 MiB maximum decoded-image residency. The benchmark now monitors `MemAvailable`, stores large captures and frame packs on flash, and runs only bounded turntable variants. The whole-set RAM and untrimmed mmap results above are historical experiments. The reusable helper exposes the bounded mmap path.

The first post-reboot slot tripped the memory gate before the deployed app was stopped. The lead subsequently found an orphaned deployed app after a test copy reused the deployed PID path. The pipeline harness now rewrites PID and log paths in every staged app copy, verifies the deployed process stopped before drawing, and checks the number of deployed processes after restoration. It stops and alerts the lead if `K3SysUi` is missing.

## Paired post-reboot panel run

The same slot alternated unchanged baseline, 16/8 ms timing with a 2 MiB native PNG cache, display-size thumbnail cache, and nice levels. Each quick run warmed Home for four seconds, then forced the same small dirty area and full frame for two seconds each. Frame duration spans LVGL refresh start through completed flush. The ranges below are the spread across runs. Each run also reports its own p95 and maximum in the trace.

| Variant | Small updates/s | Small refresh median, ms | Full updates/s | Full refresh median, ms |
| --- | ---: | ---: | ---: | ---: |
| Baseline, nice +10, 2 runs | 13.01–13.33 | 50.50–51.16 | 2.35–4.11 | 156.85–324.96 |
| 16/8 ms timers and native PNG cache, nice +10, 4 runs | 49.18–53.88 | 4.83–4.90 | 22.51–23.18 | 34.88–36.37 |
| 16/8 ms timers and display-size thumbnail cache, nice +10, 2 runs | 54.83–57.41 | 2.64–2.65 | 20.94–27.45 | 27.47–28.20 |
| 16/8 ms timers and native PNG cache, nice 0, 2 runs | 56.04–60.75 | 5.20–6.57 | 20.71–21.91 | 36.54–38.55 |

The native PNG cache and the display-size cache were separate variants. The latter cut median small-refresh work from about 4.9 to 2.6 ms with lower UI process CPU in these runs. Its full redraw rate varied despite lower median refresh work. The baseline's own repeated full-frame medians varied by over 2×. The unchanged runs, alternatives, and CPU fields are in the paired trace. [Paired panel trace](results/paired/panel.log)

Nice 0 reduced the small-frame tail in the idle workload. Its small-frame p95 work was 9.75–19.66 ms, versus 13.24–40.00 ms across nice +10 cache runs. It did not improve sustained full redraws. `gklib` ran at nice −5 and `mjpg_streamer` at 0 throughout. Idle `gklib` CPU during small redraws used 7.86–7.97% at nice 0 and 7.92–8.98% across the nice +10 cache runs. Camera CPU also overlapped. The test left the printer idle, so these samples cannot establish print-time scheduling guarantees. The patch keeps the supervisor's nice +10 setting. An idle-only boost would need reliable transitions out of elevated priority before starting a job or while the state is unknown.

The display-size cache's first pixel comparison exposed a one-pixel alignment difference in an odd 193 × 67 holder. The candidate now uses LVGL's independent integer division of parent and child dimensions. The repeated panel comparison showed at most a one-LSB RGB delta at 440 × 178, 194 × 66, and odd 193 × 67, and exact RGB at 304 × 404. [LVGL alignment source](https://raw.githubusercontent.com/jbatonnet/lvgl/b9fafb836e1645d5936d48f34be0991d68c40d03/src/core/lv_obj_pos.c)

The paired slot reached its restoration deadline after the generated Rinkhals flush callback adapter raised `UnboundLocalError` before it could signal `flush_ready`. The native test now installs a typed CFFI callback and signals completion in `finally`. The deployed app returned after the timeout. A status check found one deployed app and confirmed continuous uptime following an SSH disconnect.

The integrated app and display-size cache passed the restart and dim-wake check. The framebuffer changed before the startup brightness call. Injected touch to brightening took 10.65 ms in the wake trial. The first tap only woke the panel, the second clicked the inert control once, and the backlight read 255. Test time and RGB samples describe application restart on the device and framebuffer state. Appliance boot and optical scanout are separate checks. [Native and wake trace](results/native/panel.log)

### Fused display copy

The native session alternated the same startup/load, 2 MiB source cache, 16/8 ms timers, and Home test with stock and fused flushes. Two repeats per mode gave these ranges. Every full-frame sample below used one LVGL flush.

| Flush path | Median full flush, range across runs | Sustained full redraws/s, range |
| --- | ---: | ---: |
| Stock rotate to scratch, then copy | 7.73–32.13 ms | 3.12–23.69 |
| LVGL rotate directly to the mapped framebuffer | 2.26–2.47 ms | 8.77–22.25 |
| Custom NEON copy directly to the framebuffer | 2.20–2.22 ms | 23.16–28.15 |
| Custom NEON plus a full-frame fbdev vblank wait | 10.46–10.72 ms | 6.21–7.48 |

One stock whole-frame phase was heavily preempted and recorded only seven updates. Overall FPS is sensitive to that noise. The direct LVGL copy removes the rotation scratch pass with almost the same median transfer time as the custom ARM binary, so the candidate uses the LVGL routine. It keeps one complete 800 × 480 software buffer for full-view invalidations. A 32-row test split each full update into 15 chunks, with a 10.08 ms median cumulative flush and 10.83 updates/s in that run. The main path keeps the full software buffer to avoid submitting an unfinished screen in stripes. One fbdev scanout page still permits a physical tear during the memory copy. Vblank wait delayed the write and cannot guarantee an atomic flip on that page. [Native trace](results/native/panel.log)

### Paced turntable and PNG neighbor preload

The same 304 × 404 hardware test requested 96 angle changes at 60 Hz. The bounded ARGB8888 mapping presented all 96 requests at 54.64 updates/s, with 6.86/21.22 ms median/p95 draw and flush and about 2.28 MiB extra sampled RSS. Alternating angles presented all 96 at 55.18 updates/s with 7.31/22.93 ms. Halving the unique views cuts storage and angular resolution. The paced test showed similar throughput. The hash for all angles matched native PNG output.

The libpng background test prewarmed four angles and held eight decoded entries. It matched 4/96 exact requested angles in the full sweep and 3/96 while skipping alternate angles. The strict target held the last shown frame on a miss. It measured 25.06/169.81 ms median/p95 decode elapsed for the full sweep, with about 4.3 MiB additional sampled RSS. That preload policy fell short of 60 distinct requested angles per second. A viewer that skips to the nearest decoded frame may update more often. For arbitrary-angle swipes, use the trimmed raw mapping. For the opaque black-background master, produce XRGB8888 with `--width 320 --height 428 --format xrgb8888 --background '#000000'`. Budget separately for the four spool masks. [Native trace](results/native/panel.log)

## Integrated fbdev comparison

One baseline and one complete fused-fbdev run ran consecutively at nice +10 with the same forced-redraw and evdev workloads. The candidate used the 480-row buffer and held 68.0 MiB or more available through the test. The deployed app returned as PID 3497. [Integrated trace](results/integrated/panel.log)

| Metric | Baseline | Fused fbdev with 16/8 ms timing and sized thumbnails |
| --- | ---: | ---: |
| Small redraws/s | 13.42 | 47.57 |
| Full redraws/s | 5.51 | 30.93 |
| Full flush, median / p95 ms | 7.82 / 24.68 | 2.60 / 4.53 |
| Touch presses seen | 13/20 | 20/20 |
| Input to press, median / p95 ms | 17.07 / 31.75 | 5.78 / 8.68 |
| Input to next flush, median / p95 ms | 71.02 / 336.17 | 10.05 / 30.75 |
| Home/Files request to next flush, median / p95 ms | 219.30 / 739.15 | 137.14 / 1,548.81 |

The sustained redraws and touch feedback improved in this pair. Navigation stayed noisy. Candidate Files navigation had a 377.85 ms median, versus 219.30 ms for baseline, and the top candidate build times exceeded one second before LVGL had anything to flush. Rendering the newly constructed view is separate from the touch feedback measurement. In the separate boot check in the same slot, the first touch below normal brightness woke the app in 11.11 ms and the second touch fired the no-op control once. [Integrated trace](results/integrated/panel.log)

The first startup capture shows the app's intended startup notice. The wake capture shows Home with the benchmark's gray no-op touch target. Both images came from the framebuffer at full brightness. [Startup capture](results/integrated/captures/boot.png) · [Wake capture](results/integrated/captures/wake.png)

### Glyph and font changes

The installed ARM binary passes 4,096 as the default per-font tiny_ttf cache limit. The two quick native-image-cache controls delivered 50.86–53.85 small redraws/s. Reducing the glyph limit to 256 delivered 54.92 and 6.13. The first run had a 4.87 ms median small refresh compared with 4.86–5.04 ms in the controls. The mapped-font experiment raised initial RSS by about 0.8 MiB and its only complete run was preempted. Its 29.49 ms median small refresh did not establish a gain. The candidate keeps the current tiny_ttf configuration. [Installed binary disassembly](results/stock-lvgl-font-abi.txt) · [tiny_ttf source](https://raw.githubusercontent.com/jbatonnet/lvgl/b9fafb836e1645d5936d48f34be0991d68c40d03/src/libs/tiny_ttf/lv_tiny_ttf.c) · [Integrated trace](results/integrated/panel.log)

## Atomic display updates

The first two-page prototype blocked in every flush and mirrored changes by reading the scanout page. Its median full flush was 91.02 ms. The selected path rotates into the inactive DRM page and into a cached software image. The cached image repairs previous damage when the other page becomes writable. Each refresh submits one page after the final LVGL flush. The next refresh waits for completion before reusing the other page. Startup and dim wake wait for a submitted page before brightening. The two scanout pages and software image add 4.39 MiB for the target dimensions. KMS setup checks available memory and falls back to fused fbdev if the reserve, device or mode do not support it. Fallback returns to a single physical scanout page. [Graphics implementation](kms_display.py)

The shared bench runner reads `/dev/fb0` and blocks app writes outside its staging directories. A DRM page is different memory, and the shared guard causes the candidate's custom framebuffer setup to fall back. The pipeline runner timestamps real DRM completion events and verifies the selected CRTC framebuffer directly for its captured screenshots. [Shared measurement rules](../bench/README.md)

The candidate's startup and wake checks both found the DRM scanout page selected in the CRTC after submission. Touch to full brightness took 15.85 ms. The first tap woke the panel and the second fired one click on the inert test control. This measures application startup and dim recovery on the device. Cold boot and an optical tear check still require a camera or an observer at the panel. [Atomic panel trace](results/atomic/panel.log)

The app startup capture contains the complete startup notice. The wake capture contains the full Home view and the gray inert touch target. The 198 × 70 file thumbnail crop comes from the actual Files view on the candidate's selected DRM page at native resolution. [Startup](results/atomic/captures/boot.png) · [Wake](results/atomic/captures/wake.png) · [Files](results/atomic/captures/files.png) · [File thumbnail crop](results/atomic/captures/file-thumbnail.png)

### Back-to-back baseline and first asynchronous DRM variant

The full workload ran the baseline immediately followed by the asynchronous DRM variant that rotated into cached RAM and then copied to scanout. Both ran at nice +10 using the same forced Home invalidations, 20 evdev taps and alternating Home/Files switches. The queued and presented counts matched for every candidate phase. `MemAvailable` stayed above 63.5 MiB, and the normal app returned as PID 4086. [Atomic panel trace](results/atomic/panel.log)

| Metric | Baseline | Atomic candidate |
| --- | ---: | ---: |
| Small redraws/s | 5.86 | 49.90 |
| Full redraws/s | 6.48 | 2.92 |
| Input to press, median / p95 ms | 20.11 / 45.93 | 6.13 / 12.12 |
| Input to LVGL flush completion, median / p95 ms | 71.03 / 137.22 | 11.00 / 41.53 |
| Input to next scanout flip, median / p95 ms | — | 17.64 / 39.97 |
| Home/Files request to LVGL flush completion, median / p95 ms | 304.50 / 920.09 | 162.20 / 546.46 |

All 20 presses reached LVGL in both arms. The candidate full phase got 9.31% app CPU and produced only 12 frames. Its two same-slot quick full phases used 41.5–42.5% app CPU and delivered 16.89–17.33 redraws/s. Candidate quick small redraws varied from 15.58 to 43.53/s. The two matched quick fused-fbdev trials measured 49.85–54.87 small and 21.45–25.90 full redraws/s. Median full flush was 8.88–8.91 ms with KMS and 2.57–2.75 ms with fused fbdev in those quick trials. Full-screen redraws remained below 60/s. [Atomic panel trace](results/atomic/panel.log)

### Direct rotation into the DRM page

The final patch uses a second call to the native rotation routine to write the new damage directly to the DRM page. The first writes the rotated software image, which supplies unchanged areas for the next page. This saves per-row writes from Python when consecutive refreshes invalidate the same rectangle. Both app startup and dim wake selected the intended DRM page in the direct-write trial. The first tap was swallowed and brightened in 8.74 ms, and the second tapped the inert control once. [Direct-write startup](results/copy-check/captures/boot.png) · [Direct-write wake](results/copy-check/captures/wake.png) · [Panel trace](results/copy-check/panel.log)

Two 60 Hz turntable sweeps in the same slot presented 96/96 of the same 304 × 404 ARGB8888 requests from the bounded mapping. The test waited for vblank presentation for each frame, and the final RGB hashes matched. Times below include rendering and the flip. Sampled process RSS includes the presenter and the test UI. [Direct-write panel trace](results/copy-check/panel.log)

| KMS transfer | Median / p95 frame, ms | Presented/s | Sampled peak RSS, MiB | Extra RSS over empty scene, MiB |
| --- | ---: | ---: | ---: | ---: |
| Rotate to cached RAM, then copy to scanout | 22.56 / 84.86 | 28.88 | 28.50 | 2.82 |
| Rotate into both cached RAM and scanout | 13.08 / 39.69 | 49.65 | 28.62 | 2.82 |

In the same-slot Home redraws, the two RAM-copy controls delivered 35.12–52.72 small and 7.65–18.19 full redraws/s. The completed direct-write run delivered 51.32 small and 14.79 full redraws/s. It cut median small flush to 1.35 ms from a 2.10–2.27 ms control range. Its 8.68 ms median full flush sits within the 8.46–9.77 ms control range. Both page transfers had under 1.5% system idle CPU during at least one full redraw phase. The second direct-write run timed out in its initial idle phase and supplied no redraw figures. [Direct-write panel trace](results/copy-check/panel.log)

### Python switch interval and smaller glyph caches

The last slot compared the default Python switch interval with 1 ms. Both arms ran the same 16/8 ms timers, native PNG cache, nice +10 and stock flush. The two controls measured 35.56–53.75 small and 17.37–19.33 full redraws/s. The 1 ms runs measured 34.25–53.17 small and 11.74–20.77 full. The median small refresh ranges overlapped at 4.80–4.96 ms for the controls and 4.88–4.95 ms for 1 ms. Small phase system idle ranged 19.31–30.48% for the controls and 18.93–33.33% for 1 ms. The patch keeps the Python switch interval and Moonraker worker code. [Direct-write panel trace](results/copy-check/panel.log)

The 64-entry glyph trial had a 4.91 ms median small refresh and reached 55.66 small, 16.14 full redraws/s. Its sampled RSS was similar to the native PNG cache controls. The 1,024-entry trial reached setup but supplied no complete redraw samples. Combined with the 256-entry checks, the results did not establish a smaller cache benefit. The harness verified one deployed `python main.py` at restoration, PID 2600, and released the slot. The track's staged printer-side test files were removed after collecting the results. [Direct-write panel trace](results/copy-check/panel.log)

## Reproducing the runs

On WSL, `make-patch.sh` generates the app-root patch and applies it to a temporary baseline. `verify-local.sh` checks the timer and wake order, the bounded thumbnail cache and the order of updates to alternating scanout pages. `check-pack.sh` checks the packer and mapped-frame trimming. [Build and patch check](make-patch.sh) · [Local tests](verify-local.sh) · [Pack tests](check-pack.sh)

`requeue-panel.sh` appends the track's name to the panel FIFO. `test-panel.sh` stages isolated copies and observes the track cooldown and lock. A minimum app and panel comparison uses `test-panel.sh review-a drm-probe boot-drm baseline candidate-drm` from WSL. The probe and comparison test an idle printer through the write-blocking proxy. `stage-turntable.sh` stages the measured 304 × 404 assets if they have been removed. [Panel instructions](../BRIEF-COMMON.md) · [Panel runner](test-panel.sh) · [Turntable staging](stage-turntable.sh)

The lead's merge needs the changed `thumb_box` function and its two call sites together. Files now uses the full embedded thumbnail when it is available. Design3d can reuse `turntable.py` and `pack_turntable.py` independently of the app patch. [Thumbnail call sites and app patch](PATCH.diff) · [Turntable loader](turntable.py) · [Turntable packer](pack_turntable.py)

### Integration

Merge in order **render → pipeline → motion**. Keep render's retained widget lifetime, region refresh and async release deferral. Port the pipeline init, run loop, brightness and fallback scheduling onto that app. Point every render and motion hard exit to `hard_exit`. Merge `_meta_moonraker`'s thumbnail variants with render's worker pacing and `wait()` callback. Keep one contact model. Use `QueuedPointer` to discard the wake press through lift, keep motion's normal-contact and gesture handling for delivered input, and have render's attention path call `wake()`. Use the 13 ms timer for animation updates and keep motion's immediate refresh when KMS ownership is with LVGL.

| Public call | Contract |
| --- | --- |
| `DisplayPipeline.drm_fd` or `Scanout.drm_fd` | Borrow for `select()`. Only the scanout owner consumes flip events. Pipeline returns `None` on fbdev fallback. |
| `DisplayPipeline.flip_deadline` or `Scanout.flip_deadline` | Absolute monotonic seconds while a flip is pending, or `None`. A loop that parks its idle timers can use this to bound `select()` and call `service()` on timeout. |
| `DisplayPipeline.pause_flushes()` / `resume_flushes()` | Claim/release display ownership for a transition on the UI thread. A claim can fail if KMS is unavailable. Release schedules a full LVGL redraw. Avoid `lv.refr_now()` during ownership and leave invalidation enabled. |
| `Scanout.begin_frame() → Page` | Wait for an outstanding flip, then borrow the inactive page. `Page` provides `fb_id`, `pixels`, `pitch` and `handle`. Pixels are already in panel orientation and are write-combined. |
| `Scanout.shadow_ptr()` | Borrow the cached, rotated 800×480 XRGB8888 shadow. Snapshot it before changing it if the transition needs the outgoing frame. |
| `Scanout.submit(page, wait=True, shadow_current=False)` | Queue the filled back page. By default wait for vblank and return its monotonic timestamp in ns. With `wait=False`, service the DRM fd and call `wait_idle()` before reusing either page. When the producer has updated the shadow with matching pixels, set `shadow_current=True` to mirror that frame into fb0. |
| `Scanout.export_dmabuf(page)` | Export each page once per scanout instance for RGA. Release the RGA handle and fd on fallback or teardown. |

Have fx60-kms and fx60-neon paint through the borrowed pages. Have fx60-rga export them and finish its DMA fence before submitting. For a transition rendered entirely by RGA, retain the last recoverable shadow until a new matching shadow is available or LVGL hands off a full frame. Keep the pipeline's canonical `kms_display.py` and port transition algorithms to it. Variable-width VOP pan would need a separate public extension. Diagnostic tools should read the named DRM debugfs `state` file when they can, and close any card0 descriptors before app restart or stop.
