# Printmode

`PATCH-PRINTMODE.diff` applies at zero fuzz to the immutable `L15-budget-review/app` prefix. L15 contains L11, FLASHGATE, r5.1, the official FX60 release, `PATCH-BUDGET-L11-FX.diff` and `PATCH-RETRY-RACE.diff`. The patch is identical to the export on the L13 test prefix, whose only base difference is the ARM transition binary added for L15. The patch SHA-256 is `20fa859b918ddb68030252074bceb76f8dfe3c5b3c1f0e576570563ceeca8dd8`. [Patch](PATCH-PRINTMODE.diff) · [L15 base manifest](evidence/printmode-release-base.sha256)

A single activity policy controls visual work and UI scheduling. Lean starts when Klipper is active or telemetry is stale or incomplete. A new Lean request closes background admission immediately. If a gesture or transition owns the screen, the visible mode and memory release wait for that work to complete. Rich needs ten continuous seconds of confirmed idle.

| Input | Visual mode after any in-flight work | Foreground UI nice | Cache shed requested |
| --- | --- | ---: | --- |
| Standby, complete, cancelled, or error with ready firmware and all required idle signals, including dryer-only use | Rich after 10 s | 0 after 10 s | No |
| Printing or paused | Lean | +10 by default | Yes |
| G-code activity, homing, jog, positive heater target, pending start, MMU or filament activity | Lean | +10 | Yes |
| Offline, stale, or missing required telemetry | Lean | +10 | Yes |
| File upload or file-list notification, Klipper ready, or a successful Moonraker reconnect | Follows telemetry | Follows telemetry | Yes, held for 10 s from observation |

`app.printmode.lean_requested()` is the memory policy hook. Moonraker publishes a monotonic event timestamp and wakes the UI. The UI loop calls `FilesThumbnailWindow.set_lean()`, handles scanout ownership, and queues allocator trimming. The memory-only latch covers any remaining in-flight cache drop. A stale connection can independently make the visual mode Lean while Moonraker reconnects.

Rich selects the existing primed slide or fade and permits the home turntable, tint worker, idle return, rail captures and Files read-ahead. Lean uses a cut, keeps press feedback and limits Print telemetry refreshes to 2 Hz. The Hero stays frozen during touch. Files drags track the finger and commit the page synchronously on release. Lean stops hidden view refreshes and speculative Files jobs, keeping the visible Files page and at most one safe rail snapshot. The memory layer defines the headroom thresholds.

`KOBRA_PRINTMODE=0` keeps the visual mode Rich and bypasses the Printmode cache latch. NICE-REBASE still applies its activity policy. `KOBRA_DYNAMIC_NICE=1` remains the separate opt-in for the print interaction boost. Moonraker workers stay at +19.

## Host verification

The test uses an extracted archive under isolated Python. The app consumes the fake proxy at `127.0.0.23:7199` over its normal WebSocket path. It uses native host LVGL and models DRM ownership with memory-backed pages. The baseline uses the same app with Printmode disabled. The CPU window uses 24 one-second samples per arm at nice +10 and matched fake telemetry clocks.

To reproduce on the host, run `bash stage_printmode.sh ../../integ/stack/L15-budget-review/app` from the track directory, then pass its staging path to `bash run_printmode_host.sh`. [Isolated replay](check_printmode.py)

| L15 host measurement | Printmode disabled | Lean |
| --- | ---: | ---: |
| UI process CPU p95 | 0.84% | 0.47% |
| Print telemetry passes per second | 6.39 | 1.98 |
| Pixels flushed per second | 3,476 | 5,112 |
| Shortest interval between Lean passes | — | 500.1 ms |

The Lean replay recorded zero background captures and zero neighbor Files requests, exercised a cached cut, and held the Hero frame. A Hero drag caused zero frame changes or draws. A Files drag moved the rendered surface 71 pixels and advanced one page when released, leaving zero offset and no animation. The initial Lean Files view retains the row data needed to build the page while its hidden thumbnail job window stays empty. Rich exercised the primed entry paths for slide and fade and admitted five snapshots. Rich resumed 10.002 s after idle telemetry returned. The raw host flush totals were higher in this Lean sample. Integration will compare the ARM panel's Lean result with the earlier 2.99% panel CPU p95. [Exact L15 host replay](evidence/printmode-release-host.log) · [Earlier panel CPU evidence](evidence/panel/)

### Memory release in the L15 host replay

Process RSS from `smaps_rollup` fell from 52,896 to 44,156 KiB. Safe cache release completed 46 ms after the simulated gesture and transition cleared, and the trim callback ran after 2.03 s. File-list and Klipper-ready events reached the local shed in 12 and 259 ms while keeping Rich and nice 0. The Moonraker reconnect was observed and shed in 526 ms from enabling reconnect in the fake fixture. The synthetic last rail page accounts for 1,500 KiB of host RSS. The panel acceptance check uses the UI process `VmRSS`.

| Bucket | Observation |
| --- | --- |
| Rail snapshots | Four of five modeled XR24 buffers freed, 6,144,000 B. On the printer this belongs to CMA. |
| Pipeline previews | Eight unbound 256 × 256 outputs evicted, 2,097,152 B of pixel buffers. |
| Files tiles | Eighteen warm off-screen tiles dropped, 1,440,000 B. The visible request held six keys. |
| Hero tint | The host verified termination and reaping with a controlled worker. The native helper runs separately. The native worker's own measured peak is in the design replay. |
| Python and allocator | Python's allocated-block count rose by 536 while Print mounted. Anonymous PSS across Python and native allocations fell from 31,704 to 28,964 KiB. Host RSS moved from 46,916 to 44,156 KiB across the glibc trim call. ARM uClibc trim recovery is measured separately. |

Buffer counts describe logical releases. The process samples include concurrent allocation and allocator reclaim. [Exact L15 host replay](evidence/printmode-release-host.log) · [Memory budget](../memory/BUDGET.md)
