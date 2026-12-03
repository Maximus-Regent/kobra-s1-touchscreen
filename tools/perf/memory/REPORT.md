# Memory track

| Metric | Before | After | How measured |
| --- | ---: | ---: | --- |
| Integrated Home RSS after two screen circuits | 45.70 MiB | 35.60 MiB | Host, 18:23 ordered-evdev READY. Both arms used real ordered evdev reports with 32 taps and 39–41 s elapsed. The candidate used one glibc arena and idle trimming. |
| Integrated Home RSS after two KMS-base screen circuits | 43.68 MiB | 36.70 MiB | Host, 18:47 KMS READY. Both arms used 32 taps, LVGL and the Pipeline thumbnail cache. Headless display supplied the scanout. The candidate configured glibc in the app. |
| Integrated Home RSS after two L4b screen circuits | 49.96 MiB | 40.37 MiB | Host, frozen L4b with both thumbnail consumers on the shared executor. Both arms ran the same screen route with the corrected Idle fixture. |
| Host RSS using allocator variants | 45.28–45.51 MiB | 41.57 MiB with one arena, 45.17 MiB with two, 37.13 MiB with trimming | Same earlier app prototype in short paired host replays. Each arm changed one allocator setting. |
| Retained LVGL roots including the top layer | 11 | 8 | Host, sampled on Home after visiting every main screen. Done, Error and Offline roots are released when exited. |
| Successful and failed metadata cache entries | 1,200 each | 128 each | Two L4 host A/B passes through the worker with 2,400 distinct paths. |
| Traced Python heap after metadata churn | 991.91–992.42 KiB | 180.47–182.53 KiB | Same L4 A/B. Includes the worker and Python test fixture. |
| Turntable pack resident pixels | 22.50 MiB anonymous | 2.34 MiB file-backed | Two host A/B passes touching all pages of the same 48-frame ARGB8888 pack. Candidate kept a five-frame window. |
| Files thumbnail anonymous RSS, 18 touched outputs | 9,944 KiB | 7,536–7,540 KiB | Two host A/B passes in the cache harness. Candidate also had 1,440 KiB in clean thumbnail mappings. |
| Files thumbnail RSS after discarding 12 mapped outputs | 20,708–20,724 KiB | 18,732–18,892 KiB | Same paired harness. All descriptors could still read the original pixels. |
| Pipeline thumbnail output residency | 1,407.7 KiB of anonymous pixel buffers | 1,444 KiB of reclaimable mappings | Host, 18:47 Pipeline cache, 18 identical outputs and matching hashes in A/B/B/A. The mappings accounted 0 KiB RSS after writeback and discard. |
| Oversize PNG usable opens and RSS growth | 0/32, +33,964 KiB | 32/32, +2,276 KiB | Native host LVGL decoder, A/B/B/A, 512 KiB cache and 1 MiB decoded PNG. |
| Printer median RSS by arm | 27,352–27,366 KiB | 27,164–27,172 KiB | Paired A/B/B/A in one successful 18:23 panel hold, 30–33 samples per arm after the first five seconds. |
| Printer peak RSS | 27,388–27,396 KiB | 27,200–27,212 KiB | Same 18:23 panel hold. Camera process present and K3SysUi paused. |
| Lowest system MemAvailable by printer arm | 70,832–71,420 KiB | 71,164–71,592 KiB | Same panel hold. The 70,832 KiB session minimum cleared the 60 MiB floor. |
| Printer OOM score | 750, adjustment 0 | 914, adjustment +250 | Same hold. K3SysUi scored 773, Moonraker 760 and gklib 703. |
| KMS base physical reference | — | 31,544 KiB peak app RSS, 70,768 KiB minimum MemAvailable | Integration's 65 passed panel assertions on 18:47 READY. Reference only, separate from the Memory A/B. |
| One-hour touchscreen soak, staged 18:23 candidate | — | 3,344 taps, 34.0–36.31 MiB RSS | Host, 60 samples at one-minute intervals. Complete run lasted 3,632.76 s. |
| One-hour touchscreen soak, 18:47 KMS-base candidate | — | 3,328 taps, 36.23–36.43 MiB RSS | Host, 60 samples at one-minute intervals. Complete run lasted 3,641.88 s. |
| One-hour touchscreen soak, final L4b candidate | — | 3,616 taps, 39.37–40.43 MiB minute-sampled RSS | Host ordered evdev, LVGL, shared thumbnail worker and synthetic Moonraker. 60 samples over 3,627.765 s, exit 0. |

## Integration

[PATCH-INTEG.diff](PATCH-INTEG.diff) is based on the frozen L4 Files stack and applies to L4b at zero fuzz. L4b's `main.py` SHA-256 starts with `9e9ba945`. The patch keeps the rail, Start and Print views retained. Cold printer states Done, Error and Offline release their LVGL objects and CFFI callbacks after leaving them. The metadata worker retains its last 128 successful lookups and last 128 failed lookups. Files size-aware revisions and the catalog wake notifications use the L4b logic.

The 18:47 supervisor uses `UI_NICE` and handles KMS recovery. The application entry point writes `250` to `/proc/self/oom_score_adj` before constructing the UI. That is the single OOM priority path in the final app. The staged 18:23 candidate applies the same value to only its own Python child for comparison.

The Pipeline cache now reserves file space and opens a temporary mapping in the shared nice-19 executor. LVGL renders into the mapping and its descriptor holds the backing for the normal cache lifetime. Files uses the same executor and maps immutable, size-validated cache files. The Files worker waits when a completed Pipeline future still owns its raw scratch, and the trim timer waits for the decoder. The 2 MiB Pipeline output cap and 4 MiB maximum decode scratch guard remain in force. The bounded anonymous path handles a missing allocation API or a backing error. In the isolated 18:47 host test, mapped buffers raised warm RSS by roughly 1.5 MiB while resident and added 0.09–0.17 ms to median native rendering. A writeback and discard test reclaimed the mapped residency and kept the exact pixels. Printer costs for these file mappings remain unmeasured.

[PATCH-FILES-FAST.diff](PATCH-FILES-FAST.diff) captures the earlier Files-fast prototype. Its storage changes are included in the L4-based patch. The patched L4b host check held the Files tree at 101 widgets through 50 page flips, invalidated a thumbnail after a size-only revision change, and processed file catalog events without a list request. Pipeline supplies file-backed turntable frames and instant-nav allocates snapshots in CMA. [BUDGET.md](BUDGET.md) records the caps and owners.

Cross-track hunks touch view lifetime and post-present scheduling in `main.py` (render and integration), metadata retention in `moon.py` (moonclient), and Pipeline and Files pixel storage and worker admission in `thumb_cache.py`. The app uses the existing supervisor and OOM entry point.

[PATCH-LVGL-PNG.diff](PATCH-LVGL-PNG.diff) fixes the lodepng open/close ownership path in the Rinkhals LVGL fork. A decoded PNG that exceeds the cache, or whose cache admission fails, becomes an uncached image. Closing the decoder releases its pixels. The patched native host library retained normal behavior with a 2 MiB cache. The separate hard-float ARM build linked with all 2,032 tuned exports unchanged. [Host decoder A/B](results/png-cache.log) · [ARM link check](results/png-arm.log)

## Applies on printer

Widget lifetime, metadata caps and the OOM adjustment are independent of libc. The temporary-file backing can reclaim resident thumbnail pages where the platform supports `posix_fallocate`. The printer's copied uClibc exports that symbol. L4b preserved the 72 MiB decoder admission gate and the bounded fallback. Integ later approved the 40 MiB shared prewarm gate in SCALER2. [Final-stack budget](BUDGET.md)

The trim manager resolves `malloc_trim` at runtime before arming a timer. An unavailable symbol leaves the timer disabled. On supported libc builds, the timer starts after Pipeline's initial present. It waits for at least two seconds without touch input or a modal, runs on starts and departures from Files or Start, and permits a trim at most once every 30 seconds. The Python callback test verifies that a libc with the symbol and without the glibc version skips arena tuning and still calls `malloc_trim(0)` when idle.

The printer's copied ARM `libc.so.0` and loader ran the native test under QEMU. Dynamic lookup found `malloc_trim` and calling it after freeing the synthetic heap returned 1, reducing the reported arena from 2,101,248 to 4,096 bytes. That establishes ABI support and allocator behavior on a releasable heap. The printer test processes identified uClibc 1.0.44 and found the symbol, with zero recorded trim calls in the scripted A/B. The paired device RSS delta therefore cannot isolate the effect of a trim. [uClibc probe](results/uclibc-trim.log)

## Printer breakdown

The 18:23 A/B/B/A ran in one hold with K3SysUi paused and the camera process present. Each arm produced 35–39 RSS samples, including launch. The candidate's peak was 27,212 KiB. The lowest system MemAvailable was 70,832 KiB. The test restored exactly one deployed app as PID 453 and released its lock. The four runner error logs were empty, and the app log had no Python tracebacks. [Session](results/panel/session.log) · [App log](results/panel/app.log)

Late detailed samples reported 22,241–22,276 KiB PSS and 18,524 KiB anonymous RSS for the baselines. The candidate reported 22,015–22,044 KiB PSS and 18,284–18,292 KiB anonymous RSS. The base's main brk heap used 5,412 KiB of RSS. The remaining anonymous mappings contributed about 11,772 KiB, executable and file mappings used 8,640–8,652 KiB of RSS, and mapped fbdev contributed 1,500 KiB. Some executable and file mappings include anonymous private data. `CmaReleased` stayed at 32,564 KiB in all four arms. [Baseline sample 1](results/panel/baseline-1.jsonl) · [Baseline sample 2](results/panel/baseline-2.jsonl) · [Candidate sample 1](results/panel/candidate-1.jsonl) · [Candidate sample 2](results/panel/candidate-2.jsonl)

The installed LVGL active draw buffer reported 3,456,000 bytes. Allocator diagnostics reported 8,454,144 bytes in direct mappings and about 2.4 MiB of live arena allocations. These overlap the RSS categories. Native CFFI/LVGL objects and font allocations share those arenas. The samples loaded 29 font instances. Late candidate retained-root counts were nine versus 11 for the controls, with the active Error view still retained. This 18:23 pair predates the KMS shadow, Pipeline thumbnail output cache, turntable and snapshot integration.

## Host/glibc only

The one-arena experiment and its paired RSS savings apply to glibc. The final app uses glibc-only `mallopt(M_ARENA_MAX, 1)` before Moonraker starts its workers and honors an existing `MALLOC_ARENA_MAX` environment value. uClibc skips this branch. Host screen-circuit RSS reductions include the glibc arena setting and host allocator's trim response. The printer A/B measures the target effect separately.

The full 18:23 soak exercised Home, Files and pagination, Start and its slot picker, Filament, Controls, Settings, Print and Tune, Paused, Done, Error, and Offline. It injected and recovered from one failed Offline render. Across the hour, the first and last ten sample medians were 36,994 and 37,168 KiB RSS, 534 and 537 native LVGL widgets, and eight retained roots in both windows. Sample gaps stayed within 59.99–60.01 s. The Python workload reached its final record and checksum. The shell launcher then exited 127 after its script was edited during the run. The log retains the complete samples and final process record. [Soak samples](results/ordered-durable.jsonl) · [Launcher output](results/ordered-durable.stderr)

The 18:47 KMS-base host soak finished the same route with the Pipeline thumbnail cache. The first and last ten RSS medians were 37,226 and 37,270 KiB. Native LVGL widget medians were 540 and 539, and the retained-root median stayed at eight. Its Python workload also reached the final record and checksum before the same shell read-offset problem. [KMS-base soak samples](results/kms-durable.jsonl) · [Launcher output](results/kms-durable.stderr)

The first L4b replay used a Design fixture that dropped the deadline returned by `App.tick()`. This caused repeated Idle scheduler callback errors, so its RSS trajectory was excluded. The corrected fixture preserved the deadline and the full replay exited 0 after 3,616 taps over 3,627.765 s. The only traceback was the deliberate Offline failure, which the route recovered from. First and last ten sample median RSS were 40,872 and 41,358 KiB. Median Python GC object count moved from 32,745.5 to 32,747.5. CFFI objects, native LVGL widgets and retained roots held medians of 556, 555 and eight. Detailed Home RSS ended at 41,148 KiB, 356 KiB below its warmed reading. The minute windows show 486 KiB of RSS drift and stable retained-object counts. [Corrected full soak](results/l4b-clean-durable.jsonl) · [App log](results/l4b-clean-durable.app.log) · [Short control](results/l4b-clean-control.jsonl) · [Short candidate](results/l4b-clean-candidate.jsonl)

## Host breakdown

The ordered-evdev control had 45.70 MiB RSS, 32.33 MiB anonymous RSS, 33.24 MiB PSS and 13.37 MiB shared clean. `smaps` attributed 12.56 MiB to the brk heap, 17.81 MiB to anonymous mappings, 15.25 MiB to executable and file mappings, and 80 KiB to the main stack. Executable and file mappings include 1.88 MiB anonymous private data. These categories sum RSS. They do not identify individual CFFI, toolkit or Python allocations.

Glibc reported 18.16 MiB arena capacity with 6.52 MiB live native arena bytes plus 2.25 MiB in direct allocator mappings. The host draw buffer is exactly 1,536,000 bytes. Pipeline's full draw working set and CPU shadow account for 2.93 MiB by geometry. The warmed control had 553 LVGL widget wrappers and 29 loaded font instances. TinyTTF uses streamed font files, so its glyph rasterization lives within anonymous allocator measurements. Turntable, snapshot and display-size thumbnail allocations are tracked separately by the owning features.

A dedicated tracemalloc replay counted 4.09 MiB of live Python allocations after importing the binding and fixture, 6.94 MiB after importing the app modules, and 7.67 MiB after the screen circuit. The ordered-evdev attribution replay traced 268 KiB to app source, 1.26 MiB to binding source and 80 KiB to CFFI Python source. The remaining 6.05 MiB includes imported libraries, the fixture and dynamically compiled binding code. These allocation counts overlap RSS and glibc categories. Tracing increased process RSS and ran only in its own arm. [Allocation attribution](results/attribution.jsonl)

## Rejected candidates

- A 512 KiB LVGL decoded cache caused the unpatched host fork to reject a 1 MiB decoded PNG. The image disappeared and RSS reached 230.82 MiB during the short replay. The app patch preserves the current cache settings. An explicit 2 MiB cache raised host RSS 1.04 MiB relative to stock.
- Capping TinyTTF at 128 or 512 glyphs per face produced no repeatable host RSS improvement. Mapping all faces increased total RSS. Inter and the CJK fallback retain their coverage for user filenames and messages.
- Material Icons subsetting reduced the file from 356,840 to 3,364 bytes while retaining the 28 declared glyphs. The first paired host replay ended at 44.79 MiB vs 45.44 MiB RSS. The patch uses the existing streamed stock font.
- Explicit frozen modules changed end-of-route RSS by less than 0.10 MiB around the 45.44 MiB default. `PYTHONOPTIMIZE=1` ended at 56.41 MiB with the optimized bytecode cache cold. The launch keeps stock Python flags.

## L16 adaptive release

The [adaptive budget](BUDGET.md#adaptive-integration-and-host-proof) includes the patch, ARM tint worker and checksum manifest. The exact L16 host test exercises a grown-state fake print, file-list changes, Klipper and Moonraker reconnects, idle regrowth, extra headroom and both pressure tiers. Runtime unmapping reached the print RSS target before idle allocator trim. The supervisor replay sent SIGKILL to an isolated test child and observed the replacement's initial Home frame through the normal two-second restart loop. This phase used no panel hold.

## Reproduction

Run [verify.sh](verify.sh) from WSL for patch application, syntax, metadata churn and backing comparisons. [run-host.sh](run-host.sh) uses a dedicated loopback fixture, the host LVGL renderer and the app's normal input dispatch. Numerical evidence is written to `results/*.jsonl`. Keep the launcher files immutable until their jobs exit. The printer run and its one-at-a-time waiter are [run-panel.sh](run-panel.sh) and [await-panel.sh](await-panel.sh). The waiter uses the lead's shell-only 45-second polling budget and the run transfers staged content after acquiring the FIFO lock. The runner polls for HTTP 200 and the application's PID and first painted Home frame every 200 ms, with a 20-second deadline. The slow-proxy dry run restored one fake deployed app and preserved the next queue entry. [Runner dry run](results/panel-dry.log)

The first physical dispatch acquired its lock and reached a BusyBox 1.27.2 command-line mismatch. Its unsupported `timeout 40` form failed before staging, and a missing `rmdir` left an empty lock directory. Recovery verified its timestamp, removed that directory and confirmed the deployed UI was running. The retry uses the printer's `busybox timeout -t` form and removes the complete owned lock in one command. The full dispatcher and four arms passed under the printer's exact BusyBox and stock loader in ARM QEMU, including the slow HTTP fixture, delayed first-frame markers and restoration. [First dispatch log](results/panel-attempt1.log) · [BusyBox dry run](results/panel-busybox-dry.log)
