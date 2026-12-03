# Files performance

| Metric | Before | After | How measured |
| --- | ---: | ---: | --- |
| Files tree across 50 flips, L3 candidate | — | 101 at every checkpoint | Native LVGL object tree |
| Prebuilt Files visit, cards, L3 candidate | — | 53.61 ms | Headless LVGL, one forced-cold visit |
| Forced cold thumbnail load, first six in the view, L3 candidate | — | ≤202.36 ms after worker admission | Headless LVGL with cards and wells already visible |
| Warm page change, median / p95, L3 candidate | — | 3.68 / 4.48 ms | Headless LVGL, direct page commit and synchronous render, 50 flips |
| Next page instructions, PARTIAL, L3 | 13,417,566 | 7,923,113 | Perf-lab, three warm runs, 40.95% reduction |
| Previous page instructions, PARTIAL, L3 | 12,595,014 | 6,966,370 | Perf-lab, three warm runs, 44.69% reduction |
| Flushed pixels, PARTIAL, L3 | 201,600 | 196,521 | Perf-lab, each direction |
| LVGL lifecycle calls, PARTIAL, L3 | 25 creates / 25 destructor calls | 0 / 0 | Perf-lab, each direction |
| Next page instructions, PARTIAL, 18:47 KMS | 16,996,282 | 12,598,158 | Perf-lab, three warm runs, 25.88% reduction |
| Previous page instructions, PARTIAL, 18:47 KMS | 12,379,465 | 7,302,827 | Perf-lab, three warm runs, 41.01% reduction |
| Next page instructions, PARTIAL, 18:23 | 31,063,133 | 8,583,819 | Perf-lab, three warm runs, 72.37% reduction |
| Previous page instructions, PARTIAL, 18:23 | 30,405,466 | 7,370,696 | Perf-lab, three warm runs, 75.76% reduction |
| Next page instructions, FULL, 18:10 | 55,962,389 | 13,849,764 | Earlier full-screen perf-lab, 75.25% reduction |
| Previous page instructions, FULL, 18:10 | 55,325,768 | 12,611,647 | Earlier full-screen perf-lab, 77.20% reduction |
| Physical panel page p95 and cold arrival | Baseline A1 only | Unmeasured | The 18:23 hold stopped after a probe miss before B1 |

The final patch applies to frozen L3-idle. The page view keeps six cards, six image objects, title labels, metadata chips, color dots, the empty state, and controls mounted. A page change updates these widgets directly and shows a plain 200 × 100 well until an image is available. Each visible image can notify Idle's wake pipe as soon as it is ready. Idle's update deadline also drives thumbnail retries. Files' first idle prebuild can run as soon as Browse is ready. Other views keep the two-second startup grace period.

Pipeline's shared thumbnail executor and native libpng decoder serve both the existing preview slots and Files. The Files variant takes the largest available embedded image, uses the design converter's crop and padding, and scales with Lanczos from the printer's libswscale. The host uses Pillow Lanczos. The lossless 200 × 100 XRGB8888 result includes the 32 px chip band and baked corners. The LVGL descriptor views the same bytes the worker read or produced in logical orientation. The display path applies the 180° rotation at presentation.

Flash entries are keyed by path, mtime and size. Atomic writes prune older entries within a 16 MiB budget. Revision changes invalidate raw keys and extracted .3mf PNG tags. The shared executor runs at nice 19 and checks for 72 MiB MemAvailable before reads and conversion. The Files window retains 18 images at most, or 1,440,000 bytes of decoded payload plus one working image and references to the active frame. Low memory and sources beyond the 1 MP decode limit can leave the well visible. Read-ahead waits for idle touch and stops during a print.

Workers handle thumbnail file checks, extraction, loading and metadata parsing. Files reads the existing catalog and metadata snapshots on entry. A new page window replaces obsolete metadata work. Disk-only Anycubic jobs use nanosecond mtime and size. L3 retains periodic polling and publishes catalog and metadata changes through Idle's notifier. The Moonclient bridge applies individual file events on the catalog worker and reconciles unsupported or missed events.

## Cross-track hunks

- **Touch-feel.** Files owns the clipped 664 × 336 viewport at (120, 128) and exposes its retained, clickable grid through current.files_drag_surface. The L1 contact classifier, edge resistance, snap and flick behavior stay connected to files_turn(delta, swipe=True) and the enabled-edge map. The page commit uses the shared motion refresh instead of a separate synchronous arrow paint.
- **Pipeline and Idle.** The Files window extends the existing ThumbnailCache, single-worker executor, decoder, descriptor factory, completion notifications and touch/modal/dim policy. It uses Idle's one-second low-memory backoff, adds no periodic Files timer, and keeps existing thumb_box callers on Pipeline's size cache. The view notices prepared pixels through Idle's normal update tick.
- **Moonclient.** Its current candidate incorporates the subscription-worker bridge recorded in MOONCLIENT.diff. It uses Files' catalog and revision methods with Idle's wake notifier. The bridge queues up to 128 file notices, falls back to catalog reconciliation on overflow, reconnect or an unsupported event, and keeps history and periodic local .3mf scans independent.

## Verification

- PATCH-INTEG.diff replayed at zero fuzz against L3-idle. The four replayed source files matched the candidate byte for byte.
- The L3 host replay exercised real worker and wake pipe activity. The forced-cold captures in results/host-l3-final-cold show all six wells and then the images at the same coordinates. The 18:23 host replay measured 433.25 → 122.01 ms for prebuilt cards and 625.42 → 5.22 ms warm page p95. Host wall times varied across launches and exclude panel scanout.
- The cache check covered the 72 MiB guard, nice-19 priority, idle read-ahead, 18-image window, flash eviction, a raw cache hit after deleting the PNG, and 3MF full-image selection with size-only invalidation.
- The L3 Files and Touch-feel replay matched all 55 expected page and click outcomes. The Moonclient bridge applied a change without relisting, handled history separately and reconciled an unsupported notification.
- Perf-lab uses a private warm-fixture adapter that prepares images outside the timed interaction. PARTIAL matches the printer's rendering mode, while the earlier FULL rows cover full-screen repaint. Instruction counts exclude physical scanout.
- The physical hold used the 18:23 ordered-evdev base with fake Moonraker, rp.py scanout and touch helpers, and isolated flash staging. It recorded a partial baseline trace only. K3SysUi remained paused and the lowest sampled MemAvailable was 77,632 KiB. The deployed app returned as PID 1148 with an exclusive touch grab and active framebuffer 73. The first restore check timed out. A subsequent full verification passed before the Files lock was released.

## Panel probe diagnosis

The baseline's warm return sequence reached page 10 on repeat 2. On repeat 3, the probe treated the transition from page 10 to 9 as a miss because it sampled only the first line of file names. The retry observed the next transition, so the final scripted Previous tap had already reached page 1 and hit its disabled arrow. The candidate arms never started, so this hold cannot establish the paired latency or cold-thumbnail targets.

The native host replay reproduced an identical title signature for pages 9 and 10 with the same 78-file fixture. The expanded title region and the pager counter each distinguished all 12 transitions. The corrected harness uses the pager counter to detect a transition before deciding whether to retry. Card and thumbnail pixels still determine completion. The slow-proxy dry run also verified that the fixture binds before the runner stops the normal app, and an injected bind failure leaves the normal app running.

## L8+KMS memory gate delta

PATCH-MEMGATE-DELTA.diff targets the L8-kms-idle snapshot. At 40 MiB or above, Files can warm adjacent pages and write raw flash entries. Between 32 and 40 MiB, it keeps existing adjacent mappings and serves new work for the visible page. Below 32 MiB, it drops adjacent mappings. Below 24 MiB, it also prunes off-page Files raw flash entries. Visible thumbnails still decode at every level on the shared nice-19 worker. Low-memory misses skip flash writes. The worker waits for the UI to release any completed Pipeline decode buffer before allocating another PNG scratch buffer. Each gate transition is logged once.

The host test used native libpng at 80, 45, 35 and 20 MiB, checked the RAM-only trim at 31 MiB, and confirmed that read-ahead resumes at 45 MiB. The system-level 60 MiB panel-test floor remains separate. The original 72 MiB admission behavior is historical for Files and still applies to legacy preview slots.

## L8+KMS scaler delta

The C1 and C2 panel logs show the Files memory gate admitting work and then a worker exception with the text “Unable to resolve symbol.” The old log omitted the exception type, lookup name and traceback. The panel failure's exact symbol remains unidentified. The read-only copies of the printer libraries export av_get_pix_fmt with the default LIBAVUTIL_57 version and all three sws functions with the default LIBSWSCALE_6 version. They resolve in both a C probe and the deployed CPython 3.11 executable under ARM QEMU with the copied uClibc runtime.

The host reproduced the worker abort with a deliberately incomplete libavutil export. This established that a native resolver AttributeError escapes the old per-tile handler. The old 64×64 memory fixture skipped scaling altogether. The revised test uses 256×256 and 512×512 images.

PATCH-SCALER-DELTA.diff applies after MEMGATE on L8-kms-idle-noflash-memgate. Native scaling stays Lanczos, with sws_getCachedContext available if sws_getContext is missing. Loader or scaler failure falls back to exact-coverage area filtering in the shared worker. The fallback keeps the dimensions and antialiasing and has no Pillow dependency or extra process. The exact copied ARM Python and vendor libraries ran the patched sws_scale in QEMU, and the cached-context alternate produced identical pixels.

Libpng and FFmpeg lookups name the export on failure. Failure logs include the exception type, repr and traceback. Per-tile failures back off individually and the worker continues through the page. A batch-level exception leaves a one-second retry. The diagnostic is deduplicated for each failure stage, type and lookup. LVGL publishes descriptors on the UI thread, and the existing heap-trim lookup is fail-soft there. Legacy thumbnail prewarm now admits at 40 MiB. The shared worker still waits for outstanding Pipeline scratch to be released.

`results/scaler-exact-panel-archive.txt` records verification after a fresh extraction of integration’s sealed `panel-l8-scaler-ready/payload.tar` (`b77a2d66e3535df43fcfdd18d3301814eb49d3d3b8c0032fbf1b8f4608972040`). The isolated host and ARM Python runs passed native scaling, fallback, worker isolation, prewarm and all memory gate cases. Integration owns the physical panel measurements.

## Loader and hidden Files follow-up

The scaler hold’s Python probes and C1 app traceback identified the unresolved lookup as `CDLL('/ac_lib/lib/third_lib/libswscale.so.6')`. `readelf -d` shows that libswscale directly needs libavutil.so.57 and libc.so.0. The vendor libavutil needs only libc.so.0. Neither library declares a runtime search path. An isolated ARM QEMU run with the copied vendor DSOs and deployed CPython and uClibc reproduces the panel’s OSError after libavutil is preloaded by full path.

`PATCH-SCALER2-DELTA.diff` appends the vendor directory for the supervisor’s Python launch. The exact ARM binaries scale with Lanczos when launched with the added search path. The QEMU maps for libpng, libdrm and libc matched in both runs. The printer’s vendor directory listing includes none of those libraries. The direct-launch panel harness mirrors the launcher environment. See `results/scaler2-qemu-maps.txt`.

Home and the retained hidden Files screen both request zero visible tiles. Hidden Files uses resident thumbnails and does no thumbnail decode, conversion or read-ahead. With Files active, adjacent pages get native scaling only. A former speculative miss can be retried immediately when its tile becomes visible. If the native scaler is unavailable, visible tiles use the exact-coverage area filter with a 2.5-second worker CPU budget and a yield and cancellation check every 16 output rows. Under ARM QEMU, the filter finished 256×256, 512×512 and 1024×1024 sources in roughly 0.5, 0.9 and 1.9 seconds of worker CPU. This budget governs the exceptional path and does not apply to Lanczos.

The sealed `panel-l8-scaler2-final/payload.tar` archive (SHA-256 `1ab25a867917dbbd1db03763530e849ce011cc9c4407064de4a7c42c13fc9c07`) passed the Files policy test and a separate isolated host entry and exit smoke test from a fresh extraction. Six cold thumbnails appeared in 172 ms. Both Home intervals performed zero Files decodes and conversions. See `results/scaler2-exact-panel-archive.txt`.

The paired host test used headless LVGL in PARTIAL mode, the offline Moonraker fixture and 72,000 KiB simulated MemAvailable. The Files window started with a cold cache. The test counted Files PNG decodes and conversions separately from Home’s own recent-file thumbnails. Scaler2 did zero Files decodes and conversions during the 60-second cold Home interval and drew all six previews on the Files visit in 156 ms. On returning to Home, another 60 seconds did zero Files work. Idle process CPU after visiting Files was 0.024% for Scaler2 and 0.062% for the pre-MEMGATE baseline. See `results/scaler2-idle-candidate.jsonl` and `results/scaler2-idle-baseline.jsonl`.

### Physical panel result

The C1 app loaded vendor libavutil and libswscale. The mapped uClibc, libpng and libdrm paths matched the baseline. Home idle CPU over 60 seconds was 0.63% with a cold cache and 0.62% with a warm cache. The B baseline used 1.38%, and the prior scaler candidate used 4.70%. Across C1 and C2, all 24 page turns showed all six thumbnails. Tap to all six on screen took a median of 144.1 ms and a nearest-rank p95 of 470.8 ms, above the 80 ms target. The run passed 65/65 correctness assertions, logged zero app tracebacks and restored the deployed app. See `scratch/integ/evidence/panel-l8-scaler2-final/metrics.jsonl` and `runner.log`.

### Files page latency attribution

The panel harness opens both pages and waits for all six thumbnails during calibration, visits Home for the idle window, then reopens Files and alternates pages 1 and 2 for 12 timed turns per block. C1 starts with cold process/cache state, converts the fixture’s 256×256 PNGs during calibration and already has both pages converted before the timing loop. C2 starts a fresh process with the flash cache from C1. It completes both calibrations and all timed turns without mapping either FFmpeg DSO, so its timed tiles are resident XRGB or flash-map hits. The archive does not trace which of those two served any one physical tile.

| Panel block | Target page | Turns | Median release to all six | Worst |
| --- | --- | ---: | ---: | ---: |
| C1, converted during calibration | 1 | 6 | 157.9 ms | 205.4 ms |
| C1, converted during calibration | 2 | 6 | 122.6 ms | 298.2 ms |
| C2, warm flash | 1 | 6 | 145.5 ms | 470.8 ms |
| C2, warm flash | 2 | 6 | 162.5 ms | 1,407.9 ms |

C2’s first forward turn showed the new cards after 161.1 ms and all six thumbnails after 1,407.9 ms, a 1,246.8 ms gap. C1’s first forward turn had a 124.9 ms gap. The pooled p95 was C2’s final return to page 1, where the cards and thumbnails were first detected together at 470.8 ms. Maximum sample gaps were 34.8 ms on the 1,407.9 ms turn and 27.5 ms on the 470.8 ms turn. The panel run samples TIDs only during Home idle, so it cannot quantify worker preemption, display starvation, or the time from a completed flash load to a published tile on those page turns.

The headless PARTIAL host used real libpng, x86 FFmpeg swscale, production LVGL widgets and worker threads. The tap cohort sends press and release through the app’s evdev parser. Timing starts at release and ends at the final LVGL flush. It includes 24 distinct 256×256 thumbnails over four pages, phases with a cold preview cache and with flash entries and cleared residency, and a 300 ms or 1 s viewing interval. It does not emulate the printer’s flash, single-core scheduler, RGA or KMS vblank.

| Current integrated host stack | Dwell | Turns | Median | p95 |
| --- | ---: | ---: | ---: | ---: |
| Cold visit, then three forward turns | 300 ms | 48 | 4.0 ms | 7.3 ms |
| Warm visit, then three forward turns | 300 ms | 48 | 4.0 ms | 6.6 ms |
| Cold visit, then three forward turns | 1 s | 30 | 4.2 ms | 15.2 ms |
| Warm visit, then three forward turns | 1 s | 30 | 4.1 ms | 7.0 ms |

Every forward turn in these cohorts already had its six converted tiles resident by release. Including the approximately 55 ms press, p95 was about 62–71 ms on the host. First-visit completion was a separate measurement. The most recent cold-entry median was 28 ms and the first app entry reached 757 ms, so the host p95 for cold entry missed the 300 ms target in these cohorts. These estimates cover app submission to LVGL and need physical scanout timings for a printer p95. The existing flash cache stores 16 MiB of XRGB data across app starts and already reads ahead when the active Files screen is idle. Additional cold conversion cannot improve the two warm physical outliers.

With the old SCALER2 UI in a separate host probe, one warm open enqueued work at 1.4 ms, notified for all six flash hits at 2.2 ms, read the wake pipe at 472.0 ms, published at 472.1 ms and flushed at 644.7 ms. The pipe was immediately readable when the UI returned to select. Another resident warm turn spent 202.4 ms inside a hidden view refresh before flushing at 205.6 ms, while the thumbnail worker was already done at 0.6 ms. In current VIEWDEADLINE/Instant, hidden refresh and capture defer until two seconds after touch and 600 ms after the latest frame, and check for pending input. The host tap traces for this stack show readable pipe to timer-ready at ≤0.12 ms p95. Files still defers while input is down, and the release handler requests an update. These traces established a UI-work delay on the earlier host stack and found no lost wake. They cannot resolve which stage blocked the physical C2 outliers.

`panel_tail_stages.py` is an optional benchmark-only probe. Install it after constructing the app and dump the returned timeline after the measurement window. It records enqueue, worker start/end, route and wall/CPU time per tile, ready wake, pipe readability, publication, flush and KMS flip events. It buffers timing records in memory and performs file I/O only at dump. The probe passed a headless smoke test. The KMS event hook requires a physical run.

`PATCH-FLASHGATE-DELTA.diff` moves the existing completed Pipeline result guard to the point where Files is about to start a PNG decode. Previously a completed Future holding PNG scratch blocked flash maps for the entire page before the cache was checked. A deterministic mixed-page regression fixture holds a completed 4 MiB scratch buffer. The old worker publishes none of the five flash hits, while the delta publishes all five and keeps the sixth tile’s PNG decode deferred. With the scratch released, only the actual miss decodes. The hidden window and shared-worker protections remain effective. The physical archive does not establish whether this guard contributed to either panel outlier.

The extracted FLASHGATE candidate had zero Files decodes and conversions in each 60-second Home window, before and after visiting Files. It measured 0.022% and 0.036% idle process CPU respectively. In a matched 300 ms dwell comparison with 48 forward turns per condition and arm, cold-visit release-to-flush median moved from 4.06 to 3.90 ms and p95 moved from 7.25 to 9.06 ms. Warm-visit p95 moved from 7.29 to 6.32 ms. The cold maximum fell from 129.30 to 59.29 ms, with both arms showing their slowest cold turns on the initial visit. Median wall time for flash-map hits was 0.01 ms in both arms. The controlled scratch fixture proves the targeted win, and the tap cohort shows no sustained change in ordinary turn latency. See `results/files-flashgate-policy.txt`, `results/files-flashgate-idle.jsonl` and `results/files-flashgate-pair-{before,after}.json`.

For the integration hold, import `install` from `panel_tail_stages` after constructing the test app and before signalling readiness. Call the returned function with the per-arm `files-stages.jsonl` destination after the timing window. The host smoke recorded all non-KMS stages in `results/scaler2-panel-probe-host.jsonl`. Physical KMS instrumentation and the measured source of the 1,246.8 ms gap are pending the integration hold.
