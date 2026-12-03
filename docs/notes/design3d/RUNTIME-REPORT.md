# Kobra S1 Home hero runtime

The current Home implementation uses the printer-only pack. Sections 1–3 record the earlier combo work and the startup changes carried forward. The current scope and verification are in section 4.

## 1. Panel frame formats

The panel benchmark uses the app's stock fbdev setup, software rotation through 180°, a black screen, and one 320 × 428 LVGL image at (104, 52). It steps through the full available 48-frame turntable for four seconds per run. In each run the image is invalidated and flushed synchronously using `lv.refr_now`. Per-frame timings are wall-clock median and p90. CPU is process CPU time divided by elapsed wall time on the single-core printer. The RSS samples include the LVGL display buffers and the benchmark process. The 72-frame flash figures extrapolate from the 48 trial renders. The four cropped masks are shared across the on/off variants.

Warm reads immediately follow a streaming warm-up. Cold-read samples use `POSIX_FADV_DONTNEED` on the individual file followed by an unbuffered read. The PNG refresh figure includes decode on cache misses. The bounded PNG cache trial reserves space for approximately eight decoded frames and measures both a full sweep and a hot eight-frame loop. Paired uncached and cached refreshes estimate the decode overhead.

The input files are 304 × 404. The packer adds black padding without resampling and shifts the mask offsets by (8, 12). The 48-frame trial has no source manifest, so its mask positions are approximate. The final packer uses the render manifest's actual offsets and dimensions. Its RGB565 conversion uses an offline void-and-cluster dither. It preserves the RGB samples of the final 8-bit PNGs in the full-color formats.

Frame files and masks are staged on `/useremain`. Page-cache memory can be reclaimed by the kernel. `/tmp` is tmpfs and would keep the assets in RAM.

The printer's file-only preflight gave the following read and inflate times with the normal UI running. Draw measurements follow from the exclusive-panel run. Times are median / p90 in milliseconds, and flash figures are decimal MB for both 72-frame light variants before masks.

| Format | Cold read | Warm read | Inflate | Flash |
| --- | ---: | ---: | ---: | ---: |
| PNG | 1.73 / 3.04 | 0.22 / 0.66 | — | 12.15 |
| XRGB8888 | 5.97 / 7.46 | 1.10 / 1.59 | — | 78.89 |
| RGB888 | 4.70 / 5.26 | 0.85 / 1.79 | — | 59.17 |
| RGB565 | 3.54 / 5.11 | 0.55 / 1.15 | — | 39.44 |
| XRGB8888 + zlib | 2.06 / 2.62 | 0.31 / 0.92 | 15.56 / 32.43 | 16.96 |
| RGB565 + zlib | 1.13 / 2.16 | 0.17 / 0.23 | 7.78 / 9.42 | 9.04 |

XRGB8888 + zlib projects to 8.85 MB light-on and 8.11 MB light-off. RGB565 + zlib projects to 4.69 MB and 4.34 MB, or 22.9% of its uncompressed size. PNG projects to 6.30 MB and 5.85 MB. The uncompressed formats have equal-sized variants.

**XRGB8888 + zlib with compressed greyscale masks expanded to ARGB8888 for drawing** is the selected format. Both light variants project to 16.96 MB at 72 frames each. At the trial's mask sizes, `a8-zlib` projects to another 0.50 MB, or 17.46 MB total before the manifest. The same masks occupy 14.13 MB as raw ARGB8888. The compressed base is 21.5% of raw. Framebuffer readbacks for frames 0 and 17 match the padded source RGB samples exactly. RGB888 matches too, and its two raw variants consume 59.17 MB before masks. Dithered RGB565 changes 61–66% of pixels in the sampled frames and adds visible grain in dark gradients. Its uncompressed 72-frame two-light pack exceeds 40 MB once raw ARGB8888 masks are included.

The binding exports no `COLOR_DEPTH` constant. The installed display and active buffer both report LVGL format 17 (`XRGB8888`), and the 320-pixel damage span uses a 1,280-byte stride. The panel framebuffer is 32 bpp. That runtime result determines color fidelity independently of the reference config's `LV_COLOR_DEPTH` macro.

### Exclusive-panel measurements

Times are median / p90 in milliseconds. The refresh column measures `lv.refr_now`; the PNG rows include any decode in that call. FPS here counts completed framebuffer refresh calls during a four-second stress loop. Scanout and touch-controller timing fall outside this measurement.

| Format | Load and set | Decode | Refresh | FPS | CPU | RSS start / end / peak (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PNG, cache disabled | 0.67 / 1.25 | 29.57 / 175.75* | 32.17 / 47.27 | 24.83 | 68.1% | 19,788 / 19,360 / 20,856 |
| PNG, eight-entry cache, 48-frame sweep | 0.67 / 1.41 | — | 34.45 / 40.22 | 25.46 | 73.6% | 19,756 / 23,132 / 24,204 |
| PNG, hot eight-frame loop | 0.67 / 1.27 | — | 6.54 / 7.90 | 121.14 | 78.3% | 19,724 / 23,620 / 23,620 |
| XRGB8888 | 2.43 / 3.24 | — | 5.67 / 7.01 | 95.75 | 68.4% | 19,804 / 19,956 / 20,876 |
| RGB888 | 2.14 / 2.97 | — | 6.49 / 8.34 | 90.14 | 67.0% | 19,772 / 19,784 / 20,708 |
| RGB565, dithered | 1.86 / 3.11 | — | 7.62 / 9.24 | 89.63 | 73.4% | 19,692 / 19,324 / 20,248 |
| XRGB8888 + zlib | 19.51 / 31.82 | 17.85 / 25.71 | 5.64 / 9.13 | 30.94 | 65.7% | 19,792 / 19,912 / 21,404 |
| RGB565 + zlib | 9.76 / 13.44 | 8.19 / 11.75 | 7.74 / 10.54 | 40.12 | 59.2% | 19,768 / 19,352 / 20,300 |
| XRGB8888 + zlib, four A8 masks | 25.15 / 38.77 | 17.92 / 21.99 | 6.91 / 8.66 | 25.99 | 69.1% | 19,764 / 19,880 / 21,372 |
| XRGB8888 + zlib, four ARGB8888 masks | 25.59 / 31.02 | 17.73 / 20.21 | 11.35 / 14.31 | 23.81 | 71.9% | 19,708 / 19,836 / 21,320 |
| Native XRGB8888 + zlib, four compressed masks drawn in ARGB8888 | 21.53 / 35.03 | 11.52 / 15.35 | 11.44 / 14.27 | 26.51 | 72.3% | 19,792 / 20,620 / 21,516 |

\* PNG decode is an estimate from 20 matched uncached and immediately cached refreshes of the same image. The binding exposes the decoder state as opaque. The decode estimate includes cache insertion, and scheduler stalls inflate its p90. The separate four-second refresh column gives the end-to-end PNG cost with the cache disabled.

The installed decoded image cache starts disabled. The eight-frame PNG trials cap it at roughly 4.39 MB and cause 3.38–3.90 MiB of process RSS growth by the end of the stress loop. Reusing eight cached angles speeds up local scrubbing. A full rotation continues to pay for decode and eviction. The selected raw image descriptor path keeps only two frame banks and checks that reused sources have no stale cache entries. The panel readbacks for frames 0 and 17 agree byte for byte with the padded RGB reference.

A8 adds about 1.28 ms to the median base refresh and its four-mask loop reaches 25.99 FPS. Its pixels follow normal alpha blending despite the `ADDITIVE` setting. The brightest base channels can darken by as much as 143 levels under A8. ARGB8888 follows LVGL's additive blend, which saturates the RGB sum before applying coverage. Out-of-mask pixels exactly match the base for both test frames. ARGB8888 can lose up to three levels near mask edges because of integer blend rounding. It costs about 5.72 ms extra per refresh and projects to 14.13 MB of masks for 72 angles. The first overlay run used LVGL's content-sized image and expanded the image to 436 pixels across. The table uses the corrected explicit 320 × 428 object.

In the native compressed-mask stress run, the four masks took **5.34 / 7.63 ms** per frame for inflate and strided copy, or **7.96 / 10.37 ms** including file reads and descriptor updates. The base inflate alone took **11.52 / 15.35 ms**. On the workstation all 192 compressed trial masks expanded byte for byte to their prior ARGB8888 files, and the loader rejected a wrong decoded length.

The format captures include [exact XRGB frame 0](perf/formats/design3d-xrgb8888-zlib-f000.png), [exact XRGB frame 17](perf/formats/design3d-xrgb8888-zlib-f017.png), [dithered RGB565](perf/formats/design3d-rgb565-f000.png), [A8 mask output](perf/formats/design3d-a8-f000.png) and [ARGB8888 additive output](perf/formats/design3d-argb8888-f000.png). [Pixel comparisons](perf/formats/pixel-comparison.json) and the [bench session log](perf/formats/session.log) provide raw evidence. The corrected PNG and mask logs are `perf/formats/fixed-*.log`.

## 2. Widget runtime

`hero3d.py` validates the manifest and both rest frames before Home attaches. Two banks keep the CFFI descriptors and their buffers alive across refreshes and screen rebuilds. The current bank stays displayed while the next bank loads. The on/off variant is resolved at the current frame, with no crossfade. A single base draw already takes roughly 5.6 ms on this panel. The installed `libz` can inflate directly into the inactive buffer through `ctypes`; the module also has a bounded standard-library fallback.

The printer-side asset smoke check loaded both variants for all 48 trial angles, compared the native output against Python zlib, and verified missing-pack fallback. The native loader took 14.05 ms median for open, `readinto`, inflate and descriptor update on the selected pack. This check did not open the framebuffer or the input device.

The hero uses an 8 px horizontal drag threshold, anchors at the crossing, and moves one frame per 7 px thereafter. It holds the contact under LVGL's press lock. The boot intro takes 4.2 s for a full cubic ease-in-out turn. Wake advances nine frames to rest over 1.1 s with cubic ease-out. Both stop on touch. Flick and settle use the motion track's 80 ms velocity window, 280 ms cubic-out flick and 220 ms spring settle. After six seconds of inactivity, the existing 400 ms app update starts a shortest-path return targeting 16 frames/s with a duration clamped to 0.45–2.4 seconds and cubic easing.

Only changed frames are presented. Animation and scrub request an immediate refresh. Gate colors update the four recolor styles and the slot grid in place. The 320 × 428 hero sits at (104, 52) behind the other Home controls in LVGL's z-order. The right column starts at x 424 with a 360 × 160 print card at y 72, a 72-pixel primary action at y 240 and 176 × 68 slot chips at y 320 and y 396. The original Home branch remains available for missing or corrupt assets.

Pack the final renderer output on the workstation with this command.

```sh
python3 tools/pack_frames.py /path/to/rendered/kobra_combo /path/to/app/hero/kobra_combo
```

The converter defaults to `xrgb8888-zlib` and `a8-zlib`. It preserves the v2 manifest geometry and RGB8 values. The base files are `B,G,R,0xFF` encoded at zlib level 6. Each `spool/sS_fNNN.a8.z` contains its row-major greyscale crop encoded at level 9. The runtime pre-fills each ARGB8888 mask bank with `0xFF`, verifies the inflated alpha length, then copies alpha into every fourth byte using a strided slice. It also accepts older raw `argb8888` masks. The right column accommodates a manifest width up to 336 pixels. The current measurements use the 48-frame trial and estimated mask offsets.

### First widget pass

The earlier A8 prototype displayed the first rest frame, turned during the intro, captured a drag crossing into the right column without activating it, showed flick and settling frames, returned to rest, and navigated to Filament with slot 2 selected on a tap during motion. A later 135 ms synthetic tap missed and ended the first test sequence. No app traceback appears in its stdout. The follow-up harness records missed taps and continues the remaining checks. Its fake proxy and operational logs stay in the design3d test directory.

- [Rest](perf/widget/design3d-widget-rest.png), [intro](perf/widget/design3d-widget-intro-turn.png) and [drag into right column](perf/widget/design3d-widget-drag-crosses-right-column.png).
- [Flick](perf/widget/design3d-widget-flick.png), [settled](perf/widget/design3d-widget-flick-settled.png) and [returned to rest](perf/widget/design3d-widget-return-home.png).
- [Slot 2 selected](perf/widget/design3d-widget-slot-2-selected.png) and [first widget session](perf/widget/session.log).

Before the format session a read-only process check observed PID 3311 as a second `python main.py` under the deployed app directory, reparented to PID 1. The operator authorized SIGTERM under the design3d lock after reverification. The process disappeared before design3d acquired the lock, so design3d sent no signal. The format and first widget sessions each restored the normal supervisor, verified one deployed process and released their lock. The first widget pass restored PID 914 at the end of its 232-second hold. The subsequent run entered the lead's FIFO queue.

### Memory and reboot

The lead reported that the OOM killer terminated K3SysUi and rebooted the printer. The earlier design3d runs could have contributed to RAM pressure. The eight-frame PNG cache was capped at 4.39 MB and peaked at 24,204 KiB RSS, 4,448 KiB above its start. The compressed screenshot dumps retained in `/tmp/design3d` totaled 4,043,774 bytes across the format and first widget sessions. The staging compressor also ran briefly alongside another track while building flash assets. The frame sets themselves were on flash. The earlier runs captured process RSS without a continuous `MemAvailable` trace, so the evidence cannot isolate the cause of the OOM.

The final runner stores captures, measurement logs and cached thumbnails on flash, runs the test controller and fake proxy as threads alongside the panel app, and checks `/proc/meminfo` before stopping the app and once per second during each test. It aborts at or below 61,440 KiB available. The first post-reboot attempt stopped at 61,056 KiB before stopping the deployed UI. With caching enabled, the selected trial pack's reusable allocation is 2,500,906 bytes including both base buffers, both mask banks, a 27,202-byte alpha scratch buffer and the shared compressed input buffer sized for cached streams. Of that, 1,948,970 bytes can hold decoded pixels. The final pass skips the PNG cache trials.

The staged app uses `/tmp/design3d/app.pid` and `/tmp/design3d/app.log`. The runner checks the staged Python and shell scripts for deployed PID and log paths before acquiring the lock. After normal supervisor restoration it counts `python main.py` processes with the deployed working directory directly from `/proc`.

The post-reboot compressed-mask benchmark finished and restored one deployed UI process, PID 2761. The subsequent app scenarios in that hold stopped before launch because the shared input helper had gained an import of `panel_state`. The final harness pins the framebuffer and input helpers within this track and checks the import and sampling loop on the workstation before staging. Its `kdev.sh shot` command converts the corresponding full-screen framebuffer capture on the host. The raw captures are streamed to flash, which avoids the shared `/tmp/shot.bmp` used by the original tool.

The owner evidence uses the design lead's `proto` copy of the new Home with the current `hero3d.py`. Its missing-turntable fallback uses the prototype's static hero frame in the new Home layout. The separate `PATCH.diff` implementation returns to the old Home layout. The staged baseline for the RSS comparison is the UI prototype before the turntable patch, with the same fake proxy and capture instrumentation.

### Baked tint cache

`hero_tint.py` builds opaque XRGB8888 frames at zlib level 3. It visits rest, then alternating neighbors, and writes both light variants at each angle. Files and markers publish via `os.replace`. A source fingerprint covers the asset manifest, file sizes and modification times. The worker skips valid published files after interruption, marks completion, then removes older generated signatures. It runs at nice 19, one worker at a time. The app stops it when printing starts and resumes afterwards. With all slots empty it draws the original frame. It also draws the original frame and live overlays for any cache miss or unreadable derived frame.

The lookup tables reproduce the LVGL source path for ARGB8888 images recolored at opacity 255. For each channel, effective coverage is `(alpha * 255) >> 8`. ADDITIVE saturates `dst + color` before applying coverage. The LVGL mix keeps `dst` at zero coverage, uses the saturated sum at coverage 253 and above, and otherwise shifts the weighted sum right by eight bits. The worker applies masks in slot order, matching the LVGL object stack.

The prototype rendered all 96 trial angle/light pairs through both paths on the host LVGL build. The maximum RGB difference over the full screenshots was **0**. The baked color output also matched the two previously captured ARM framebuffer hero regions exactly. Offline checks exercised rest-first ordering, resume, stale signature cleanup, the 40 MiB threshold and stopping the worker while printing.

On the printer, nice 19 generation of all 96 trial angle/light files took **34.635 s wall**, **17.837 s CPU**, or **0.3608 s/output**. Worker peak RSS was **11,248 KiB** and its lowest sampled `MemAvailable` was **90,700 KiB**. The full 144-output master was still rendering. The combined hold's lowest sampled `MemAvailable` was 69,252 KiB. The prototype fallback used 30,692 KiB RSS and the unpatched prototype used 30,204 KiB RSS. The paired gesture measurements in that hold stopped before injection because the local `Touch` wrapper did not supply the helper's verifier callback. The worker cache completed and the runner restored one deployed instance, PID 793. The next staged runner exercises verifier, packet down/up and sampling before taking the lock.

- [Live overlay at rest](perf/host-tint/live-on-f000.png), [baked at rest](perf/host-tint/cached-on-f000.png), [live light-off frame 17](perf/host-tint/live-off-f017.png), and [baked light-off frame 17](perf/host-tint/cached-off-f017.png).

### Prototype panel follow-up

On the 48-frame trial pack, the same hold's native four-mask stress run reached 22.44 FPS at 61.4% CPU and 23,980 KiB peak RSS. Base inflate was 11.28 / 17.16 ms, four-mask inflate and copy was 5.43 / 8.27 ms, and synchronous draw was 11.68 / 28.73 ms, all median / p90. The panel reached rest frame 0 after the boot spin. A slot-chip tap during a separate boot intro opened Filament with slot 2 selected and stopped the hero timer. Press to screen change was 421.3 ms including the 220 ms injected hold. Fallback Home used 30,760 KiB RSS and the unpatched prototype used 30,372 KiB RSS. The lowest sampled `MemAvailable` was 72,364 KiB. The supervisor restored one deployed instance, PID 1726, before the lock was released.

The live test thread observed the end of the animation before the framebuffer received the final rest frame. The cached run's simultaneous framebuffer sampler fell behind the touch schedule. These harness failures stopped the original gesture sequence. The runner now waits for the rest frame, skips stale synthetic move events while keeping the timed release, and records presented frames from LVGL's refresh callback. Screenshots lock the refresh loop during the framebuffer read to avoid mixed angles. The timed intro comparison runs without a screenshot capture.

- [Slot 2 after a tap during the boot intro](perf/final/design3d-home-tap-during-intro.png), [missing hero fallback](perf/final/design3d-home-hero-missing.png), and [panel session log](perf/widget-evidence/session.log).

### Prototype live-path retest

The real prototype presented the 48-frame trial pack on the physical panel. The timer log counts changes reported by LVGL's refresh-ready callback. The timed four-second drag delivered 108 position updates and displayed 58 frame transitions. The test captured the cross-column drag, release at the same angle, return to rest, light change, empty-slot chip and wake. Framebuffer comparisons found identical hero pixels for the initial rest and the idle return. The wake trace started at frame 39 (48 − 9), advanced in one direction and ended at 0. A press at (160, 58) reached the hero in the unoccupied strip. The prototype places its tappable top-bar Light pill outside the hero's horizontal bounds. During simulated printing, the test drag left the hero pixels unchanged.

| Metric | Measured value |
| --- | ---: |
| Cold asset initialization after dropping page cache | 1,740.12 ms |
| First-frame attach | 47.20 ms |
| Cold initialization plus first-frame attach | 1,787.32 ms |
| Frame load, median / p90 | 26.44 / 77.68 ms |
| Base inflate, median / p90 | 11.95 / 23.56 ms |
| Four masks, inflate and alpha copy, median / p90 | 6.32 / 24.00 ms |
| Four masks including reads, median / p90 | 9.86 / 39.67 ms |
| Boot intro presentation rate and process CPU | 6.13 FPS, 29.0% |
| Timed drag presentation rate and process CPU | 14.13 FPS, 52.9% |
| Idle Home RSS | 31,216 KiB |
| Peak sampled intro RSS | 32,180 KiB |
| Full test process high-water RSS | 32,184 KiB |
| Lowest sampled MemAvailable | 69,764 KiB |

In this same hold, the standalone native loader and four-overlay draw stress reached 20.80 FPS at 57.3% CPU and 24,056 KiB peak RSS. Its median / p90 draw was 11.78 / 46.75 ms, base inflate was 11.38 / 16.95 ms, and four-mask inflate and copy was 5.40 / 7.96 ms. The trial app load and gesture timings include app updates and scheduling.

The follow-up tap process exceeded its 16-second guard, which ended that hold before the baseline and cache reruns. The runner restored a single deployed UI, PID 2368. The previous hold's 30,372 KiB unpatched idle RSS is recorded above. A paired RSS delta still needs a same-hold baseline. For the earlier hold, counting angle changes between the first and last logged intro refresh yielded 4.93 FPS with live overlays and 9.49 FPS with the completed cache configured. The cached trace had 55 logged angle changes over 4.13 seconds of drag. The old input sampler timed out, so that trace lacks a paired live drag and a verified per-frame cache hit count. The updated runner gives each phase its own timeout and continues independent phases after a phase timeout. The session still stops immediately on low memory.

- [Rest with light on](perf/final/design3d-home-rest-on.png), [rest with light off](perf/final/design3d-home-rest-off.png), and [the trial empty-slot state](perf/final/design3d-home-empty4.png).
- [Held drag](perf/final/design3d-home-drag.png), [after release](perf/final/design3d-home-settled.png), [idle return](perf/final/design3d-home-return.png), [wake](perf/final/design3d-home-wake-rotatein.png), and [Home with mock printing active](perf/final/design3d-home-print-active.png).
- [Boot intro from the earlier unlocked framebuffer read](perf/final/design3d-home-intro-mid.png) spans multiple refreshes. The held drag and wake use the synchronized capture.
- [In-app metrics](perf/widget-evidence-retest/widget-metrics.log), [frame trace](perf/widget-evidence-retest/widget-frames.log), [native stress](perf/widget-evidence-retest/widget-native-stress.log), and [restoration log](perf/widget-evidence-retest/session.log).

### Empty bays

The renderer supplies optional `empty_patches` on each frame. Empty slots are grouped into contiguous runs in slot order. Each matching patch contains straight-alpha ARGB8888 pixels, encoded at zlib level 9. The live path decodes at most two patches into the inactive buffer bank and draws them in normal blend mode before the loaded-slot tint masks. The worker uses the same order and LVGL integer rounding. A dash in the cache signature records the empty position. If every slot is empty, the live path uses the `1234` patch.

Repacking the lead's frame-0 sample produced byte-identical files for all ten patches. For all 15 empty-slot combinations with at least one loaded spool, the worker matched `heroimg.expected()` exactly in both light states. Full-screen LVGL comparisons for one run (`{4}`) and two runs (`{1,3}`) also had a maximum RGB difference of **0** between the live and cached paths. These checks use the supplied frame-0 patch sample. The full 72-angle pack is still required for sustained panel intro and drag rates and 144-output worker timing.

The empty-bay panel runner verifies all manifest-referenced files before queueing. It measures both signatures, checks whether each presented sample used the expected path, and records worker wall time, CPU, peak RSS and minimum available memory. Temporary printer files from the completed trial sessions were removed after supervisor restoration. The host retains the screenshots and logs.

- [Slot 4 empty, light on at rest](perf/final/design3d-home-empty4-host.png), [same state from cache](perf/empty-next/host-one/cached-on-f000.png), and [slots 1 and 3 empty, light on](perf/empty-next/host-two/live-on-f000.png).

## 3. Manifest loading and intro comparison

The current pack records the encoded size of every asset and a `pack_id` over the ordered packed file names and contents. The app uses those sizes directly and the tint worker uses the same ID for cache validation. A host check rejects any per-asset stat during manifest loading and passes with the 48-frame sized pack. The legacy stat path still loads the earlier ARGB8888 pack. The two validated rest buffers are reused on the first live attach. Other base files, masks and patches are checked for exact size and decoded length when read.

The Pillow packer now writes the same byte counts, digest, metadata strings and JSON layout as the Blender packer. The original OpenImageIO read premultiplied the RGB channels of partially transparent PNGs. For example, a frame-0 patch pixel with BGRA (49, 37, 29, 128) was read as (25, 19, 15, 128). With `oiio:UnassociatedAlpha=1` and LF manifest output in a scratch run of the Blender packer, all 16 packed assets and the manifest matched byte for byte. The project packer correction was sent to the design lead. [Frame-0 comparison fixture](perf/empty-next/blender-straight-fixture/manifest.json)

Home first displays rest. The intro hook waits until the online status is applied and two 33 ms quiet intervals have passed, with a 1.5 s cap. A slow timer-handler pass resets the quiet counter. A one-shot helper issues `POSIX_FADV_WILLNEED` for the intro path in the light variant chosen at attach. It advises the completed cache when present and otherwise advises the base files. The helper does not decode or retain frame bytes.

The A/B harness records changed angles at LVGL refresh completion and measures process CPU from motion start to motion completion. It counts unique displayed angles against 72 positions for the full spin and 25 for the reveal, including rest. Largest jump is measured within the path. The initial move from rest to the first reveal angle is outside the reveal's path. Production application instrumentation is limited to the hero hooks. The test copy times the 400 ms update callback, Home rebuilds and the enclosing LVGL timer-handler passes.

## 4. Printer-only Home

The combo test was cancelled before staging. The replacement uses the manifest dimensions to place the right column after the printer image. At 336 × 428, the image starts at (104, 52) and the right column is 344 pixels wide. With missing or corrupt assets, the prototype displays its Home controls without an image.

The app reads `mmu.filament` on the existing read-only printer status query. A strand needs a loaded state, a valid current gate, a spool in that gate, and a published RGB colour. Unknown and unloaded states leave the bare tube. The read-only status check showed `filament: Unknown` and gate `-1`. No printer operations were sent.

The per-frame `filament` entries are separate for light on and off. The live path draws the base, then the normal-blended black strand patch, then the additive colour mask. Either layer can be absent at an angle. It decodes at most one patch and one mask per frame. The tint worker uses a single RGB signature and keeps the exact LVGL normal and additive arithmetic. All colour variants use the same two base banks and two layer banks. The cache path presents only the baked base. Unloaded state uses the original frames directly.

The host verified a synthetic 336 × 428 fixture with combined, patch-only, mask-only and absent layers. All four loaded frame/light comparisons had zero RGB difference between live and cached. The unloaded hero region matched the base bytes exactly, even with a gate selected. The packed and legacy manifests, exact file-length checks, worker resume, and both intro paths passed offline. The host prototype also exercised the real app loop from the first rest paint through the deferred intro start. [Fixture check](perf/check-printer-pack.py) · [Host comparison](perf/check-tint-host.py)

The renderer's draft frame 0 was also packed and checked on the actual Home prototype. Live and baked pixels matched exactly for both light states with the draft white and grey colours. With the light on, that white changes 643 hero pixels relative to the bare tube and 223 relative to grey. [Draft white](perf/printer-draft/white/live-on-f000.png) · [Draft grey](perf/printer-draft/grey/live-on-f000.png) · [Draft bare tube](perf/printer-draft/white/none-on-f000.png)

### Three-angle sample

The first sample contained frames 0, 4 and 8 and six bare plus 24 loaded reference images. Its compressed base frames and A8 masks matched the reference inputs. OpenImageIO premultiplied that sample's strand patches. At frame 0 that caused maximum composite differences of 63 levels with the light on and 62 with it off. A raw BGRA pixel (255, 161, 54, 19) became (19, 12, 4, 19).

The design lead replaced the masters, packed assets and references with straight-alpha versions under pack ID `43ba582f…`. The runtime reads the patch RGB and alpha as supplied. This ID invalidated the prior tint cache, and the queued archive was rebuilt before staging. With the corrected supplied sample, host live, cached and expected pixels matched for all 30 images. Both light states matched at all three angles for FFFFFF, 9EA6B4, 212721, E53935 and the bare tube. The Pillow packer reproduced all supplied asset bytes and the manifest, preserving the source manifest's line endings. [Host verification log](perf/printer-sample/verification.log) · [White, frame 0](perf/printer-sample/FFFFFF/live-on-f000.png) · [Grey, frame 4](perf/printer-sample/9EA6B4/live-on-f004.png) · [Red, frame 8](perf/printer-sample/E53935/live-on-f008.png)

The lead moved the sample verification to the host before it was staged. Design3d rejoined the FIFO for the final run after the lead restored K3SysUi by reboot. The launcher checks for K3SysUi before staging and throughout the hold.

On the host, a preflight pack from two v2 render angles matched the renderer's RGB reference for the bare tube and for FFFFFF and E53935, with the light on and off. That gives eight loaded and four bare comparisons, each at maximum RGB difference **0**. The live and baked paths also matched each other at every tested angle and light state. [Host white](perf/v2-preflight/FFFFFF/live-on-f000.png) · [Host red](perf/v2-preflight/E53935/live-on-f000.png)

### Home chip label fit

LVGL measures “In toolhead” at **97 px** in Inter SemiBold 18 px with zero tracking. The 168 px chip starts its label at x 64 and reserves 12 px on the right, leaving **92 px**. The text overflows by **5 px**, and the live label reads “In toolh...”. At the earlier 176 px size the same insets leave 100 px. The measurement was sent to the design lead for the UI review. [Host measurement](perf/printer-sample/chip-fit.json)

The 400 ms application callback can rebuild Home on the LVGL thread when the file list or metadata revision changes. That rebuild looks up the thumbnail with a synchronous source stat and can read a baked thumbnail from flash. The Moonraker poll and thumbnail converter run separately. The panel harness records rebuild and callback durations alongside timer-handler stalls.

Codex C's `ace_widget.py` draws the separate ACE Pro asset on the Filament screen with per-slot spools, empty bays and the active indication. Home uses the loaded filament colour for its strand. The Home patch was rebased on the UI source with `main.py` mtime **2026-12-02 19:03:32 EST**. The rebase preserves the current Home chip, which marks the active slot with a dot alongside the colour name. Home then Filament apply with zero fuzz, and `INTEGRATE.diff` reproduces both changes against the same `main.py` and `moon.py`. The integration copy pins the ACE module that matches Codex C's patch. The combined app compiled and rendered Home, Filament with the ACE visible, and Home again on the host. The earlier `PATCH-proto.diff` is superseded. [Base revision](rebase-base/revision.json) · [Matching ACE module](integrated/ace_widget.py) · [Combined Home](perf/v2-integrated/FFFFFF/home.png) · [Combined Filament](perf/v2-integrated/FFFFFF/filament.png)

The tint worker now uses a 60 MiB availability threshold in both copies. The offline check exercises worker and controller rejection one KiB below that threshold, controller startup at the threshold, partial-cache resume, and printing cancellation. The panel runner checks for K3SysUi and requires more than 60 MiB available throughout the hold.

The launcher polls the FIFO with the lead's shell probe at 45-second intervals. A single SSH session verifies the head, acquires the lock, checks K3SysUi and memory, and unpacks the prepared archive on flash. The cold measurement advises eviction of the manifest and both frame-zero variants and layers using `POSIX_FADV_DONTNEED`. That targets file data pages while keeping filesystem metadata caches in place.

### Full printer v2 pack

Pack `c52b0a1be8980afd…` supplies 72 angles at 336 × 428, each with two light states. It stores the base as XRGB8888 zlib level 6, the normal-blended patch as straight ARGB8888 zlib level 9, and the additive mask as A8 zlib level 9. The masters use frame-anchored 4 × 4 Bayer dithering to encode the base and patch RGB at exact 6-bit levels for the panel. Alpha and the mask are linear. The full pack takes 9.90 MB on flash. Repacking the same masters with `tools/pack_frames.py` reproduced all 432 assets and `manifest.json` byte for byte.

The host LVGL renderer compared live and baked compositing across all 72 angles and both light states for FFFFFF and E53935. All 288 loaded comparisons had maximum RGB difference **0**, and the bare tube matched the packed base at every angle and light state. [Host white](perf/v2-release-host/FFFFFF/home.png) · [Host red](perf/v2-release-host/E53935/home.png)

### Full-pack panel measurements

Cold init was **243.79 ms** and the first Home attachment took **49.51 ms**, for **293.30 ms** total against the **150 ms** target. The harness evicted the manifest and rest-frame file data before launch. Home first painted at frame 0 in all four A/B cases, and the pressed top strip at y=58 reached the hero where there was no top-bar button. [Cold log](perf/widget-printer-v2/widget-cold-metrics.log)

| Intro path | Intro FPS | Angles shown | Largest jump | Intro CPU | Scrub FPS | Scrub CPU |
|---|---:|---:|---:|---:|---:|---:|
| Spin, live | 13.29 | 56 / 72 | 7 | 40.49% | 12.45 | 33.89% |
| Spin, cached | 7.59 | 32 / 72 | 15 | 26.25% | 23.49 | 50.51% |
| Reveal, live | 8.49 | 17 / 25 | 5 | 36.83% | 14.99 | 39.70% |
| Reveal, cached | 8.44 | 17 / 25 | 5 | 35.88% | 12.24 | 30.31% |

**Reveal won the Design-base A/B.** Cached spin presented 7.59 FPS against the 15 FPS criterion. The reveal presented 17 of its 25 angles on both paths with a five-frame largest jump. In the four passes, the synchronous Home rebuild inside the periodic app update took 247–559 ms. The longest LVGL handler pass in each intro ranged from 356 to 738 ms. Each row is one pass. [Spin live](perf/widget-printer-v2/printer-spin-live-metrics.log) · [Spin cached](perf/widget-printer-v2/printer-spin-cached-metrics.log) · [Reveal live](perf/widget-printer-v2/printer-reveal-live-metrics.log) · [Reveal cached](perf/widget-printer-v2/printer-reveal-cached-metrics.log)

| Intro path | Base inflate, median / p90 ms | Mask inflate + strided copy | Patch load | Full frame load | LVGL draw + flush |
|---|---:|---:|---:|---:|---:|
| Spin, live | 10.92 / 42.56 | 1.11 / 2.44 | 1.33 / 3.91 | 16.45 / 61.63 | 8.47 / 21.97 |
| Spin, cached | 10.73 / 32.88 | — | — | 13.09 / 41.71 | 6.54 / 23.52 |
| Reveal, live | 10.10 / 61.41 | 1.06 / 3.89 | 1.31 / 3.23 | 16.01 / 83.70 | 8.22 / 30.09 |
| Reveal, cached | 11.76 / 66.31 | — | — | 14.23 / 71.01 | 6.52 / 52.15 |

The unpatched UI used **30,656 KiB** at idle in the same hold. Patched idle Home used **30,240–31,088 KiB**, a delta of **−416 to +432 KiB** across the four cases. The largest sampled intro RSS was **32,028 KiB**. The lowest session `MemAvailable` was **76,420 KiB**. The 197-second hold restored one deployed UI, PID 3267, after checking its command and deployed working directory. K3SysUi remained present. The collected test files were removed from the printer. [Baseline RSS](perf/widget-printer-v2/widget-baseline-metrics.log) · [Memory trace](perf/widget-printer-v2/memory.log) · [Session log](perf/widget-printer-v2/hold.log)

| Tint job | Outputs | Wall | Per output | CPU time / usage | Peak RSS | Min. MemAvailable |
|---|---:|---:|---:|---:|---:|---:|
| FFFFFF | 144 | 28.22 s | 196 ms | 18.78 s / 66.5% | 11,200 KiB | 97,492 KiB |
| E53935 | 144 | 27.65 s | 192 ms | 18.85 s / 68.2% | 11,220 KiB | 97,248 KiB |

[White worker](perf/widget-printer-v2/printer-worker-white.log) · [Red worker](perf/widget-printer-v2/printer-worker-red.log)

The real read-only MMU status was `Unknown` with gate −1. The fake endpoint supplied the light states and the two injected colours to the test app. The 336 × 428 frame-zero hero crop matched `heroimg.expected()` in all four captures, with **zero changed RGB pixels**. The bare tube used the base, white used live overlays, and red used the baked cache. [Bare, light on](perf/final/design3d-home-printer-rest-on.png) · [Bare, light off](perf/final/design3d-home-printer-rest-off.png) · [White](perf/final/design3d-home-printer-white.png) · [Red](perf/final/design3d-home-printer-red.png) · [Drag](perf/final/design3d-home-printer-drag.png) · [Pixel comparison](perf/widget-printer-v2/pixel-comparison.json)

The first tap attempt finished waiting on a framebuffer capture after an intro refresh stalled. It produced no tap measurement. The replacement runner paired input with an already presented intro frame and wrote the capture after the input timing. In the host dry run, a slot-2 tap opened Filament and stopped the intro. The separate 20-second proxy timeout restored the fake supervisor and released the test lock. The lead withdrew the physical follow-up when integ moved to a Home without an entrance animation. [Host replay](perf/dry-panel-tap/widget-tap-metrics.log) · [Timeout evidence](perf/dry-panel-timeout/widget-cold-stdout.log)

### Retained Home adapter

The integration copy uses the stack's widget lifecycle helpers and motion tokens. It displays the first frame immediately on attach and leaves the boot and wake animations behind the diagnostic `KOBRA_HERO_INTRO` flag. Construction reads the manifest and defers frame I/O to attach. First bare attachment reads just the selected lamp's base. For example, a light-on launch defers 69,421 bytes and one base inflate. In 12 interleaved warm host pairs, median init and attach took 14.30 ms on the Design base and 16.46 ms on the adapter. The 293.30 ms cold panel result above measures the prior two-rest-frame loader. The final Home placement, status subscription and snapshot wiring are listed in the handoff. [Runtime](integ3d/home/hero3d.py) · [Retained Home hooks](integ3d/home/HOOKS.md)

#### Cold host profile

Ten alternating pairs per lamp measured the bare tube from the same v2 pack. `POSIX_FADV_DONTNEED` evicted the manifest and frame-zero data before each sample. `mincore()` confirmed zero Linux resident pages across those files. Constructor and attach timings include validation. The table uses the median of each measurement, so column medians can round differently from the median of the total.

| Lamp and runtime | Init | Attach | Total median | Total range |
|---|---:|---:|---:|---:|
| Off, Design | 9.58 ms | 0.10 ms | 9.70 ms | 9.34–23.47 ms |
| Off, integ adapter | 4.04 ms | 3.83 ms | 8.07 ms | 6.42–19.37 ms |
| On, Design | 9.78 ms | 0.10 ms | 9.87 ms | 9.54–22.09 ms |
| On, integ adapter | 3.76 ms | 3.22 ms | 7.11 ms | 6.55–9.06 ms |

In the light-on pairs, the Design constructor spent median **1.91 ms** reading the manifest, **0.33 ms** parsing JSON, **0.75 ms** validating and indexing the metadata, and **0.84 ms** on other initialization. Light-off frame zero took **2.13 ms** for read and length check and **0.81 ms** for inflate and validation. Light-on frame zero took **2.12 ms** and **0.91 ms**. The adapter's first attach only loaded that light-on frame, at **2.10 ms** and **0.92 ms** for the same stages. Manifest indexing stayed eager to keep it out of scrub. [Host profiler](integ3d/home/check-cold.py) · [Full cold profile](integ3d/home/checks/cold-profile.json)

Ten fresh host Python processes per version preloaded LVGL and the shared motion module, as L8 does before constructing Home. Deferring the tint worker's command-line and worker-only imports reduced the median adapter import from **33.90 ms** to **18.84 ms**. The final median constructor time was **7.72 ms** with **2.20 ms** manifest read, **0.29 ms** JSON parse and **0.72 ms** asset indexing. The **4.26 ms** outside asset work includes **3.83 ms** inflater setup and **0.31 ms** buffer setup. First light-on attachment took **3.62 ms**. The data-evicted file scope was the manifest and frame-zero assets. [Fresh-process profiler](integ3d/home/check-import.py) · [Samples and stage medians](integ3d/home/checks/cold-import.json)

#### Short panel follow-up

The exact flash archive passed host rehearsal under isolated Python before the hold. A single cold light-on sample per loader used the same Design test shell and bare frame. Init plus attach was **269.89 ms** for the Design loader and **497.48 ms** for the adapter, **n=1 per arm, inconclusive**. Manifest read and parse were 7.65 and 14.25 ms for Design and 7.28 and 12.87 ms for the adapter. Asset indexing took 102.63 and 320.77 ms, and other init took 51.27 and 120.06 ms. The Design constructor read and inflated both rest frames. The adapter's only base load was the light-on frame at attach, with 6.11 ms read and length check and 17.96 ms inflate and validation. The paired cold host medians above are the result for this cut. [Design panel profile](perf/widget-printer-v2-cold-tap/widget-cold-design-metrics.log) · [Adapter panel profile](perf/widget-printer-v2-cold-tap/widget-cold-integ-metrics.log)

The tap interrupted reveal at frame **48**, opened Filament on slot **2**, and stopped the hero. Press-to-screen was **278.29 ms** and release-to-screen was **240.30 ms**. Minimum test-period `MemAvailable` was **81,736 KiB**. The runner started the deployed supervisor but did not confirm release. A separate ownership check verified exactly one deployed `python main.py`, PID **3392**, with the deployed cwd and K3SysUi present. The collected staging was cleared and the owned lock was released. The shared `design3d` queue name caused this reservation to consume Codex B's entry. The lead assigned subsequent printer access to Codex B, and the local process check found no Codex A waiter. [Tap log](perf/widget-printer-v2-cold-tap/widget-tap-metrics.log) · [Intro frame](perf/final/design3d-home-printer-intro.png) · [Resulting Filament screen](perf/final/design3d-home-printer-intro-tap.png)
