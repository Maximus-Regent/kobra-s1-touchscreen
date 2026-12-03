# Kobra S1 final-stack memory budget

Keep panel measurements above **60 MiB `MemAvailable`** with K3SysUi, Moonraker, gklib and the camera resident. The adaptive runtime uses a separate **48 MiB grow floor**, **44 MiB soft shed**, **40 MiB hard shed**, and **90 MiB RICH RSS ceiling**. Aim for **42 MiB steady RSS** in LEAN. MiB in this document uses 1,024 KiB.

The SCALER2 ABBA measured **38,248 KiB UI RSS** on the candidate vs **34,860 KiB** on L8. The candidate-arm availability minimum was **69,952 KiB**. The whole session reached **63,548 KiB**, a margin of **2,108 KiB** over the binary 60 MiB floor. The baseline is the frozen [SCALER2-final-boot prefix](../../integ/sprint-stack/L8-scaler2-final-boot/SHA256SUMS) with manifest `a70f3abaf6634a2221dc5e4e4edf60eb7b66fdc4c8ada88b9982d43ad11cd220`. The current host export uses [L11 r5 waiting](../../integ/stack/L11-r5-waiting/SHA256SUMS), manifest `86a175e08a7589065892b2789ad73151335bbc4bb3a5598f1aae580fa739add5`, then the Files FLASHGATE and three FX60 shipping layers. FX60 uses an in-process NEON compositor with priming and error recovery. [SCALER2 panel results](../../integ/evidence/panel-l8-scaler2-final/SUMMARY.md) · [FX60 integration](../fx60-rga/REPORT.md) · [L11+FX60 export](PATCH-BUDGET-L11-FX.diff)

## Allocation by owner

| Consumer | Steady UI RSS allowance from normal RAM | Cap and accounting | Owner |
| --- | ---: | --- | --- |
| Interpreter, imports, native executable and library mappings | 10.50 MiB | The 18:23 printer breakdown measured 8.44–8.50 MiB in executable and file mappings. This allowance includes mapped code used by KMS, FX60, PNG and zlib. | Memory |
| Python heap, application state, Moonraker metadata and resident thread stacks | 7.00 MiB | 128 successes and 128 failures for metadata. Earlier host tracing measured 7.67 MiB of Python allocations including the binding and test fixture. The 18:23 panel brk RSS was 5,412 KiB and also contained native allocations. Treat measured heap figures as overlapping diagnostics. | Memory, Moonclient |
| LVGL objects, CFFI wrappers and retained views | 6.00 MiB | Five rail views plus Start and Print. Cold Done, Error and Offline roots release on departure. Includes styles, callbacks and retained UI objects. | Render, Memory |
| Fonts and glyphs | 3.00 MiB | Stream TinyTTF faces with bounded glyph caches. Preserve CJK coverage and UI symbols. The 18:23 panel loaded 29 face/size instances. The r5 Lucide subset is 14,292 bytes on flash. | LVGL build, Design |
| LVGL draw buffer and CPU snapshot scratch | 3.30 MiB | One active stock fbdev allocation observed at 3,456,000 bytes. KMS and Instant Nav both reuse the same first 1,536,000 bytes. | Pipeline, Instant Nav |
| CPU KMS shadow and FX60 endpoints | 1.47 MiB | 800 × 480 × 4 = 1,536,000 bytes. FX60 uses this shadow as the outgoing endpoint, the cached destination as the incoming endpoint, and at most 480 bytes for row flags. The in-process engine creates zero full-size endpoint allocations. After the terminal flip, the pager drops the producer and the callback updates the existing shadow. | Pipeline, FX60 |
| Console framebuffer map | 1.47 MiB | One 1,536,000-byte `/dev/fb0` mapping. The 18:23 process reported 1,500 KiB RSS. | Pipeline, Boot |
| KMS dumb scanout pages | See CMA | **Three 800 × 480 XR24 pages, 4,608,000 bytes (4.395 MiB CMA)**. Allocation can fall back to two. Report the actual device-map residency with the RSS sample. | Pipeline |
| Instant Nav snapshots | See CMA | **Up to five XR24 pages, 7,680,000 bytes (7.324 MiB CMA)**, one per retained rail destination. LEAN and hard pressure keep at most one 1,536,000-byte cached page, retaining active scanout until the flip retires it. The allocation guard leaves an 8 MiB CMA reserve. | Instant Nav |
| Thumbnails | 3.65 MiB core allowance | Normal Pipeline output pool 2 MiB plus at most 232 KiB in the last render target. Adaptive RICH may use up to 32 MiB in the Pipeline pool after the first three fill tiers. Files holds up to 30 × 80,000 B (2.289 MiB) in RICH and six (0.458 MiB) on a visible LEAN page. File-backed mappings can be reclaimed. The native LVGL image cache starts disabled. | Pipeline, Files |
| Thumbnail decode working set | Transient | One shared nice-19 executor and ≤4 MiB decoded PNG payload. Also allow the scaled tile, temporary scaling data and LVGL draw layers. A completed Pipeline future holds its scratch until UI publication. FLASHGATE still permits mapped tile hits during that window and defers a fresh decode. | Files, Pipeline |
| Home hero | 2.25 MiB | 72 angles in each of two light states live on flash. Two 336 × 428 XRGB frames plus their cropped patch and expanded mask banks, one A8 mask and one compressed-input buffer total 2,138,220 B (2.039 MiB) for the L9 pack. The Python zlib fallback can briefly add one 575,232-byte decoded frame. | Design 3D |
| Hero tint worker | Separate process | One nice-19 child. The native worker allocates three buffers totaling 1,729,792 B for the current hero size. Both host jobs peaked at 1,916 KiB in `smaps_rollup` and 2,320 KiB or less by `VmHWM`. Each matched the Python output for all 144 frames. Budget **4 MiB** of system headroom for native. The prior Python worker peaked at 11,220 KiB on the printer and requires **12 MiB** there. | Design 3D |
| ACE widget | 0.75 MiB | One 368 × 280 × 4 visible image (412,160 B), pristine overlay area (208,608 B with delta), eight masks (72,876 B). Pixel total with delta is 693,644 B (0.662 MiB). Cold decode and dirty-rectangle compose are transient. | Design 3D, Filament |
| Allocator slack, other mappings and integration reserve | 5.61 MiB | Shared for allocator fragmentation, wrapper overhead and growth beyond older attribution samples. Track `Pss_Anon`, `Pss_File`, `Private_Dirty` and device mapping RSS alongside total RSS. | Memory, Integration |
| **Core allowance** | **45.00 MiB** | This is the pre-adaptive itemized allocation envelope. The RICH 90 MiB ceiling bounds any additional speculation. **11.719 MiB** pixel geometry in CMA at five cached rail snapshots, **5.859 MiB** at one. Transient decode and tint work require separate system headroom. | Integration |

Vendor CMA lives outside the printer's reported `MemTotal`. A release can improve `CmaReleased` without improving `MemAvailable`. DRM and DMA mappings may be accounted differently from ordinary file mappings. Host `memfd` residency measures the pixel geometry and release path in a simulation. Use `CmaReleased`, the separate vendor heap balance, and the app's own `smaps` when evaluating a physical trace. The simultaneous transient envelope matters because the latest panel session had only 2,108 KiB over the floor. [Earlier app-only printer breakdown](REPORT.md#printer-breakdown) · [Native tint replay](../../design3d/integ3d/home/checks/tint-native/tint-native.json) · [Earlier printer Hero and worker measurements](../../design3d/RUNTIME-REPORT.md) · [ACE measurements](../../design3d/integ3d/fil/REPORT.md)

## Memory delta and host measurements

The three changes preserve native XR24 and full-resolution thumbnails, and keep current scanout and current images pinned. At low headroom, uncached rail destinations use the normal LVGL path at a possible cost in tab latency and animation. RGB565 is excluded because equality after the panel's dither has not been established. Freeing integrated FX60 endpoints would save no additional pixel storage because both are borrowed.

| Change | Host baseline RSS | Host candidate RSS | Paired result |
| --- | ---: | ---: | --- |
| Shrink the rail snapshot cache from five to one under pressure. Stop new captures pending recovery. | 38,248–38,392 KiB | 32,456–32,524 KiB | Exactly **6,000 KiB** unmapped per candidate run with host `memfd` backing. Front hash stayed identical, and the test held pending, writable and in-transition references before release. The printer benefit belongs to CMA. |
| Drop unbound preview outputs and neighbor Files tiles under pressure. Keep pinned preview descriptors and the visible six-tile window. | 39,644–39,728 KiB | 37,540 KiB | **2,104–2,188 KiB** lower RSS in the filled-cache host fixture. Visible preview and Files pixels matched. Recovery admitted read-ahead again at 70 MiB. |
| Retain only the immutable ACE pixels inside the overlay union and compose into a single staging buffer. | 39,140–39,144 KiB | 38,940–39,160 KiB | **203,552 B fewer retained pixels**. After an identical glibc trim in each arm, warmed RSS grew **884 KiB** from start in both controls and **680 KiB** in both candidates. Cold traced peak fell by about **238 kB**. The ACE pixels matched across 257 states and after forced layer-decode recovery. |

Each profile is a separate A/B/B/A using the same pinned host sources within the profile. Process RSS differences from the separate fixtures cannot be added or credited against the physical SCALER2 trace. The combined L11+FLASHGATE+FX60 host runs repeated the tile, snapshot, ACE and application scheduler checks. The sealed L11 FX60 rehearsal (`df9702d2…`) also passed 21 KMS pager and shipping FX60 assertions with the delta applied. Integration is still freezing the revised asset suffix. [Pinned L9 host samples](results/budget-l9-abba.jsonl) · [ACE trim and recovery](results/budget-l9-recovery-abba.jsonl) · [L11+FX60 production host samples](results/budget-l11-production-abba.jsonl) · [Replay](verify-budget.sh)

## Runtime pressure and recovery

1. **Below 44 MiB**, shed invisible normal-RAM cache first. Drop unbound Pipeline previews and speculative Files tiles. Stop new rail captures, tint generation and neighbor scaling. Protect the live Pipeline and Files images and serialize visible decode scratch. The SCALER2 40 MiB visible preview admission and Files 32/24 MiB deeper-pressure guards remain active.
2. **Below 40 MiB**, also shed surplus CMA rail pages down to one. Wait for pending flip and transition ownership to clear. Render destinations with no valid cache entry through the live LVGL path. An RSS reading at or above 90 MiB also requests the hard shed. Resume growth at **48 MiB**, with room for each next allocation.
3. Sample every **500 ms**. Where PSI exists, `some avg10 > 5` requests the soft shed. The saved printer kernel inspection reports PSI disabled. The fallback triggers on a loss rate of at least **8 MiB/s** projecting below the 44 MiB soft threshold within two seconds. [Saved kernel feature inspection](../kernel/REPORT.md#12-features-compiled-out--unavailable-in-this-kernel)
4. Keep `oom_score_adj=250`. The earlier panel observed UI score **914**, K3SysUi **773**, Moonraker **760**, and gklib **703** in the same run. Scores depend on current residency and eligibility. The supervisor waits **two seconds** after an unexpected child exit and relaunches immediately after the wait. KMS restore runs before relaunch, and NOFLASH takes a connected warm start straight to Home. The supervisor has a separate stock-screen recovery after three crashes in 60 seconds when it can confirm idle. [Previous score trace](REPORT.md#printer-breakdown) · [Deployed supervisor](../../../project/app/kobra-ui.sh)

## RICH idle and LEAN print

Print Live owns mode selection. A print, pause, pending start, active G-code, heating, homing, MMU/filament operation, or stale telemetry selects LEAN immediately for cache admission. Moonraker file-list changes and Moonraker/Klipper reconnects request the same memory shed. An upload can retain the idle visual mode and nice value. Resume growth after at least **10 seconds** of confirmed idle or the last memory event and recovery to the **48 MiB** grow floor. The **60 MiB** floor still applies to physical sprint measurements.

| Consumer | RICH | LEAN | Owner |
| --- | --- | --- | --- |
| Steady printer UI RSS target | **~90 MiB ceiling**, while reserving at least 48 MiB of system headroom for each new speculative job | **≤42 MiB** after the deferred shed. This target needs combined hardware confirmation. | Memory, Integration |
| Rail snapshots | 5 native XR24 snapshots, **7.324 MiB CMA** | Stop captures. Retire cached pages once their scanout ownership clears. A currently scanned cache page survives until a normal LVGL flip. Hard pressure without a Printmode trigger may keep one page. | Instant Nav, Print Live |
| Files thumbnails | Up to **30 tiles (2.289 MiB)**. Current page plus two pages on either side. Retain the current window under a growth pause. | **Six visible**, 0.458 MiB. The worker drops its RAM window when hidden. A retained LVGL image may still pin up to one page until its source is replaced. Skip neighbor scaling, prefetch and flash writes. | Files, Print Live |
| Preview outputs and decode | Raise the 2 MiB Pipeline pool toward **32 MiB**, after rail, Files and tint. Keep one shared ≤4 MiB PNG payload and ≤232 KiB canvas backing. | Zero unbound outputs. Drop the canvas backing when it refers to no remaining live entry. Keep serialized on-demand decode. | Pipeline, Files |
| Home and tint | Two 336×428 display banks, **2.039 MiB** with the measured pack. Warm all occupied ACE colours on flash with one native worker. Admission at **50 MiB**, parent cancellation below **46 MiB**, and child abort below **44 MiB**. Each completed colour was ~11.6 MB on the measured pack. | Freeze the hero and stop background tint generation. Printmode suppresses hero drag in visual LEAN. Retire inactive views in settled Print, including hidden Home and Filament pixel banks. | Design 3D, Print Live |
| Transition and scanout | Shared shadow and destination. Up to three scanout pages (4.395 MiB CMA). | Same display allocations. Cut navigation after any active transition completes. | FX60, Pipeline |

On LEAN entry, stop speculative admissions and ask the tint child to exit. Let the current touch, flip or exclusive producer finish. Unmap unbound preview outputs and speculative Files tiles, then retire safely unbound snapshots. Aim to finish within **two seconds** once those surfaces are clear. Queue idle allocator trim once after the shed as an extra. After recovery, fill five XR24 rail pages, then the symmetric Files window, then tint packs for all loaded colours, then additional Pipeline previews. Exact limits come from current `MemAvailable` and app RSS, so added headroom from an owner retiring K3SysUi can be used without an adaptive configuration change.

On the host, the L11+FLASHGATE+FX60 replay ran the real LVGL loop over stand-in DRM, evdev and a local printer fixture. At simulated 65 MiB available, the control held **66,000 KiB RSS** with five snapshots. The candidate dropped from **64,572 to 58,572 KiB** in **2.26 s**. A Files tap completed under pressure, and five snapshots recovered at 74 MiB. Host scanout is included in those RSS figures. [Whole UI replay](results/budget-l11-production-pressure.log)

The print shed was also replayed on the host with the printer's **ARM Python 3.11, loader and uClibc** under QEMU. The harness used the actual `HeapTrim` callback and a model of occupied preview and Files banks. It measured cache release first, then a single `malloc_trim(0)` call with the stock allocator settings. [QEMU/uClibc results](results/print-trim-uclibc.tsv) · [Replay](verify-print-trim.sh)

| Cache backing at shed | RSS drop during trim, including QEMU | Guest arena bytes returned by trim | Interpretation |
| --- | ---: | ---: | --- |
| File-backed previews and tiles | **0 KiB** | **0 B** | Dropping the mappings already shed **2,756 KiB** of measured residency. Trim added zero. |
| Anonymous fallback with free tail | **220 KiB** | **221,184 B (216 KiB)** | Allocator auto-trim returned most releasable arena space during frees. The explicit call returned the remaining tail. |
| Anonymous fallback with pinned small blocks | **160 KiB** | **167,936 B (164 KiB)** | Live blocks prevented the rest of the freed arena from returning to the kernel. |

The trim function returned 1 in all six runs, including both zero-reclaim mapped cases. Budget **zero guaranteed reclaim from trim**. Count thumbnail release and worker exit as normal-RAM savings. Count snapshot release as CMA savings. This host model measures the printer's allocator behavior with representative lifetimes. It does not establish an RSS or `MemAvailable` guarantee for the combined printer app.

## Adaptive integration and host proof

Apply [PATCH-ADAPTIVE-RICH.diff](PATCH-ADAPTIVE-RICH.diff) after the immutable [L16 Printmode prefix](../../integ/stack/L16-printmode/SHA256SUMS), manifest `d4b201a67441a8bbca6ffa09b5b1ef3ed6c7239822ffa9d3f5ebd1c939d3ad2f`. L16 already includes the baseline memory delta, the integration team's Files retry-race fix and Printmode. Repackage the [adaptive ARM executable](hero_tint_worker.adaptive-arm) as `app/hero_tint_worker` with mode `0755`. The [native source delta](PATCH-ADAPTIVE-TINT-WORKER.diff) changes only the optional child floor. Verify the [SHA-256 manifest](ADAPTIVE-SHA256SUMS). Adaptive mode defaults on. `KOBRA_ADAPTIVE_RAM=0` preserves the original Budget and Printmode policy with native tint start, stop and abort at 68, 66 and 63 MiB.

| Host replay phase | Observed result |
| --- | --- |
| RICH at the admission boundary | Five snapshots, 30 Files tiles and 4,751,360 B of preview outputs. Growth paused at 53,433 KiB modeled available, reserving room for the next decode. Before the fake print, the model was brought to **49,280 KiB** without dropping any of those allocations. |
| Print from the grown state | **54,040 → 41,912 KiB VmRSS in 1.196 s**, with zero speculative snapshots and thumbnails. Modeled availability rose **49,280 → 56,263 KiB**. Settled VmRSS was **40,452 KiB**. |
| Recovery and more idle headroom | RICH reopened after at least 10 s of confirmed idle. Five snapshots and 30 tiles refilled. Adding 25 MiB to the headroom model allowed another 2,138,112 B of preview output without changing the policy. |
| Upload and reconnect | The file-list event shed in **0.252 s**, Klipper ready in **0.050 s**, and Moonraker reconnect in **0.014 s from its received event** after the connection resumed. All three dropped their speculative mappings, then refilled after the idle delay. Measured raw RSS immediately after those sheds was 44,412–44,800 KiB on the live Home/connection path. |
| Watchdog | Simulated PSI >5 shed normal-RAM caches while preserving five existing CMA pages. Simulated availability below 40 MiB trimmed the rail set to one. Separate threshold tests cover the 500 ms slope and the 90 MiB ceiling. |
| Multiple native tints | Four occupied ACE colours produced **576 frames** and **46,566,475 B** of file-backed tint assets. The worker remained serial and retained all four packs together. |
| Supervisor recovery | SIGKILL exited through the real L16 supervisor loop with status 137. The replacement drew warm Home in **3.567 s** from the kill, including the two-second backoff. The host display and KMS restoration used stand-ins. Both UI children set `oom_score_adj=250`. |

Host RSS includes real process mappings and simulated CMA pages. The available-memory values are a policy fixture model. The physical 60 MiB measurement floor remains in effect. The active-print host test met 42 MiB, and the memory-only events met the cache-shed timing. Their immediate host RSS was above 42 MiB. [Adaptive replay](results/adaptive-l16-release.log) · [Switch-off regression](results/adaptive-l16-off.log) · [Tint replay](results/rich-tints-l16.log) · [Supervisor recovery](results/supervisor-l16-recovery.log)

## Adaptive RICH r2

[PATCH-ADAPTIVE-RICH-r2.diff](PATCH-ADAPTIVE-RICH-r2.diff) applies with zero fuzz to [L17.1-touch-grab](../../integ/stack/L17.1-touch-grab/SHA256SUMS) and [L17.1-UX1](../../integ/stack/L17.1-UX1/SHA256SUMS). Patch SHA-256 is `3cf17ab89d194478e190ca595f91879db7e9199d8d7943b45c816c76d728cb42`.

The nice-19 watchdog samples every 500 ms and signals the UI on pressure transitions, the tint cancellation threshold, or recovery above a blocked growth watermark by more than 4 MiB. The growth timer parks at the allocation limit or when the fill finishes. Screen and file changes, cache eviction, and LEAN-to-RICH transitions re-arm it. Speculative completions continue the fill without a full screen tick. LVGL snapshots use the UI thread one at a time, after two seconds without touch and with no pending input or flip. Thumbnail and metadata work uses the existing low-priority workers.

| Warm Home, 60 seconds against the plain idle fixture | Main CPU | Process CPU | Full updates/s | Growth checks/s |
| --- | ---: | ---: | ---: | ---: |
| L17.1 adaptive ON | 0.599% | 0.665% | 2.48 | ~23 |
| L17.2 adaptive OFF | 0.089% | 0.122% | 0.483 | 0 |
| L17.2 adaptive ON | 0.035% | 0.130% | 0.233 | 0 |

Both r2 arms held five rail snapshots. The r2 adaptive arm took all 120 watchdog samples on the worker thread. The L17.1 figures come from Integration’s host bisect. The r2 figures use the same fake Moonraker fixture, host LVGL and stand-in KMS. [L17.1 profiles](../../integ/evidence/profile-home-idle-cpu/) · [r2 OFF](results/l172-idle-off-60.log) · [r2 ON](results/l172-idle-on-60.log)

The grown print replay fell from **58,532 to 41,288 KiB VmRSS in 0.687 s**. Modeled availability rose from **49,280 to 61,367 KiB**. File upload, Klipper ready and Moonraker reconnect dropped their speculative mappings in **0.106 s**, **0.075 s** and **0.013 s**, with immediate VmRSS of **43,696**, **44,196** and **43,432 KiB** respectively. The replay exercised PSI and hard shedding, confirmed the ten-second idle recovery, and used 25 MiB of modeled extra headroom. [Pressure replay](results/adaptive-r2-final-pressure.log)

An additional replay kept growth parked with 2 MiB of added headroom. After raising headroom by 5 MiB and injecting a touch, the preview cache held steady across the cooldown and resumed at **2.809 s**. [Touch and headroom replay](results/adaptive-r2-touch-pressure.log)

The kill switch replay retained five RICH snapshots, six visible Files tiles in LEAN and 1.995 Hz print label updates. The native tint replay produced 576 frames across four colours. A host SIGKILL went through the deployed supervisor loop and returned to warm Home in **3.549 s**, with both children setting `oom_score_adj=250`. Integration owns the physical OFF/ON comparison. [Kill switch and PRINTMODE](results/adaptive-r2-off.log) · [Native tint replay](results/adaptive-r2-tints.log) · [Recovery](results/adaptive-r2-recovery.log)

## Adaptive RICH r3

[PATCH-ADAPTIVE-RICH-r3.diff](PATCH-ADAPTIVE-RICH-r3.diff) applies to [L17.2](../../integ/stack/L17.2/SHA256SUMS). Patch SHA-256 is `9736c953d89f379b9d8a502fdebed1bb6d45bd0fa43982d1537fb4cb2663676e`.

The L17.2 panel freed **7,500 KiB CMA** when it dropped all five rail snapshots. The vendor allocator accounts for those separately from normal memory. The first completed LEAN sample still showed **30 Files entries**. It also retained a 294,912 B visible Print preview. The panel had **no per-mapping capture** at that point, so the residual 47,532 KiB VmRSS cannot be attributed entirely to the allocator. [Panel samples](../../integ/evidence/panel-design-adaptive-l172-retry/metrics.jsonl)

r3 drops hidden Files references synchronously and prevents an old worker from restoring them after the shed. Visible Files tiles keep their individual image buffers until LVGL replaces them. PNG scratch, converted preview output, uncached Files pixels, turntable banks and ACE compositing buffers use explicit mappings. Files disk hits keep their read-only mappings. KMS snapshots and scanout stay in CMA and the CPU shadow stays live for scanout. Completed tint packs stay compressed on flash. The native tint child's scratch is reclaimed with its process. The Files admission check reserves the PNG and conversion workspace from the actual source dimensions.

| Replay | Grown RSS | LEAN RSS | Result |
| --- | ---: | ---: | --- |
| Host UI near the 48 MiB availability floor | 57,724 KiB | **38,088 KiB** | Print in **1.219 s**, 30 → 0 Files tiles, 5 → 0 simulated CMA snapshots |
| ARM/uClibc under QEMU, 76 heap pixel allocations | 41,852 KiB | 41,852 KiB | 0 KiB returned with trimming disabled |
| ARM/uClibc under QEMU, 76 explicit pixel mappings | 42,568 KiB | 29,496 KiB | **13,072 KiB** returned when the mappings closed |

The host matched L17.2 Files pixel hashes, four ACE framebuffer captures and 16 ACE occupancy composites. The QEMU comparison uses the printer uClibc allocator and host kernel residency counters for the test process. It isolates the allocation mechanism. The full ARM UI and physical RSS limit still need the panel probe. [Host UI replay](results/adaptive-r3-final-pressure.log) · [Pixel and allocator checks](results/adaptive-r3-mapped-pixels.log)

RICH was **pending in all 26 browsing samples**, with pressure level zero. It reached five snapshots and 30 Files tiles before the print. Converted previews plateaued at **1,900,544 B (1.81 MiB)** of a 32 MiB pool. The tint worker was active in the pre-trigger sample after browsing stopped. This is consistent with repeated touch cooldown and higher-priority Files and tint work delaying preview fills. The recorded overall minimum was **64,828 KiB (63.3 MiB)**. A stationary Home dwell with the same catalog and a logged growth watermark will distinguish eventual completion from delayed work. The existing preview pool has room for the remaining observed headroom. If a filled catalog still leaves room, extend Files from **±2 to ±4 pages** first. That adds at most 24 tiles (**1.83 MiB**) and benefits sequential browsing. Five rail snapshots cover the five destinations.

Run the [read-only probe](panel-smaps-probe.sh) as `sh panel-smaps-probe.sh "$ui_pid" rich` immediately before the fake print and `sh panel-smaps-probe.sh "$ui_pid" lean "$start_ticks"` when the runner sees Print with the shed complete. Use **+0.5 s after that acknowledgement** for the primary RSS sample and log its elapsed time from the trigger separately against the 2 s deadline. The **+3 s** sample shows what remained after deferred callbacks and the 2 s allocator trim timer had a chance to run. The probe reads only the supplied UI PID's stat, smaps_rollup and smaps.

## Adaptive RICH r4

[PATCH-ADAPTIVE-RICH-r4.diff](PATCH-ADAPTIVE-RICH-r4.diff) applies with zero fuzz to [L17.4](../../integ/stack/L17.4/SHA256SUMS), manifest `27f0d5327bd826ebfa25a7b53bb68c7cbe87bab5d5abba6f69fc5ca0402319ff`. Patch SHA-256 is `81bd629b7ccb54c7ed0586cee9868f8314e7e5569fe72a368a4b05ecc0f0fb49`. Package [hero_tint_worker.r4-arm](hero_tint_worker.r4-arm) as `app/hero_tint_worker` with mode `0755`. Its SHA-256 is `d994c27522cd1c02bf3bc28ebf44d5e9e64eee60d65a2fb81803e2a6896a8b2a`.

On the L17.3 panel, LEAN reached **39.6 MiB at +3 s**. The 44,776 KiB minimum followed a Files tap. Just before the tap the app had parked growth at 47,528 KiB with no tint child running. This identifies the timing of the drop. The trace has no allocation breakdown at that instant. [L17.3 panel trace](../../integ/evidence/panel-design-adaptive-l173/metrics.jsonl) · [Pressure samples](../../integ/evidence/panel-design-adaptive-l173/adaptive-pressure.jsonl)

r4 checks fresh availability against the 48 MiB growth floor plus a 1 MiB margin and the next allocation. Preview workers reserve the PNG dimensions read from its header and recheck before output and publication. Files workers recheck the remaining conversion workspace after decoding. The parent starts adaptive tint work at 52 MiB or above, with a 3 MiB reserve. The child checks before each frame-bank allocation and before compression. The speculative planner waits for tint and decode work already in flight. A visible decode can reclaim unbound previews to reach a 55 MiB foreground watermark, or 58 MiB while a tint child exits. The 44/40 MiB watchdog thresholds still govern pressure shedding.

| Host check | Result |
| --- | --- |
| Whole-UI dwell | Parked at **50,665 KiB (49.48 MiB)** with five snapshots, 30 Files tiles and 12,828,672 B of previews |
| 300 s admission model, including repeated worst-case Files workspaces | Dwell ended at **50,664 KiB (49.48 MiB)** and the minimum was **47,152 KiB (46.05 MiB)** |
| Print from the grown state | **60,360 to 37,996 KiB VmRSS in 1.112 s**, with Files and speculative preview mappings released |

The replay uses modeled availability and real host mappings. The panel's five-minute minimum and dwell endpoint require an r4 run. The native worker passed all four tint packs and its mocked-memory start/abort thresholds. [Whole-UI replay](results/adaptive-r4-final-pressure.log) · [Headroom model](results/adaptive-r4-headroom.log) · [Native threshold checks](results/adaptive-r4-tint-gates.log) · [Tint packs](results/adaptive-r4-tints.log)

The [updated probe](panel-smaps-probe.sh) uses `usleep 500000` where available. The existing Python panel runner can instead call `lean-fast` and `lean-settled` at its own +0.5 s and +3 s deadlines to avoid starting another interpreter on the printer. Standalone `lean` falls back to a short Python delay if BusyBox lacks the applet.
