| Metric | Before | After | How measured |
| --- | ---: | ---: | --- |
| Home idle UI process CPU | 2.133% | 1.075% | Physical 18:23 pair, two 60-second windows per arm in ABBA order |
| Home voluntary context switches/s, all UI threads | 25.96 | 2.71 | Same physical pair, summed `/proc` task counters |
| Home voluntary context switches/s, main thread | 22.86 | 0.27 | Same physical pair, main thread only |
| Filament / Files / Controls / Settings idle CPU | 1.880% / 2.217% / 1.996% / 1.885% | 0.997% / 0.998% / 0.884% / 0.887% | Physical 18:23 pair, one nine-second window per tab and arm |
| Touch to first scanout pixel, median / p95 | 7.26 / 116.99 ms | 6.08 / 95.71 ms | Physical 18:23 pair, 24 of 24 observed presses per arm |
| First touch after 60 seconds idle | 8.86 and 7.77 ms | 7.27 and 31.00 ms | First press of each physical Home window |
| Dimmed Home process CPU | Cutoff before sample | 0.873% | Physical 18:23 candidate, eight-second window |
| Dimmed touch to restored brightness | Cutoff before sample | 72.84 ms | Physical 18:23 candidate, one wake press |
| Home simulated wait returns in 10 s, PARTIAL | 124 | 10 | L1 over 18:47 KMS READY, perf-lab startup idle window |
| Home LVGL timer callbacks in 10 s, PARTIAL | 153 | 14 | L1 over 18:47 KMS READY, same perf-lab replay |
| Home native instructions, PARTIAL | 81,274,926 | 82,488,086 | Pinned L1-based export over 18:47 KMS READY, Callgrind median of three |
| Home flushed pixels in 10 s, PARTIAL | 25,608 | 103,928 | L1 over 18:47 KMS READY, two versus three flushes |
| Warmed Home UI process CPU | 0.065% | 0.048% | L1 paired headless FULL, 24 seconds per arm after warm-up |
| Warmed Home LVGL handler calls/s | 2.50 | 0.25 | L1 paired headless FULL, same 24-second windows |
| Other idle tabs UI process CPU | 0.061–0.100% | 0.025–0.083% | L1 paired headless FULL, 12 seconds per tab |
| Dimmed Home UI process CPU | 0.119% | 0.027% | L1 paired headless FULL, 12 seconds per arm |
| Thumbnail timer calls/s below memory reserve | 12.50 | 1.00 | L1 paired headless FULL, simulated 70,000 KiB available, 24 seconds per arm |
| Home CPU below thumbnail memory reserve | 0.180% | 0.030% | Same simulated low-memory pair |
| Home UI process CPU | 0.200% | 0.041% | 18:23 paired headless FULL, fixed idle telemetry |
| Files, Filament, Controls, Settings UI CPU | 0.193–0.286% | 0.027–0.071% | 18:23 paired headless FULL, range across the four tabs |
| Home LVGL handler calls/s | 20.08 | 0.25 | 18:23 paired headless FULL, real monotonic clock |
| Home main-thread voluntary switches/s | 20.17 | 3.25 | 18:23 paired headless FULL, Linux task counters |
| Home LVGL input timer calls/s | 0 | 0 | 18:23 paired headless FULL, native timer callback counters |
| Home simulated wait returns in 10 s, PARTIAL | 200 | 7 | 18:23 perf-lab stock fbdev geometry on WSL, includes deferred view construction |
| Home native instructions, PARTIAL | 61,516,793 | 55,644,146 | 18:23 perf-lab Callgrind, three identical runs per arm |
| Home simulated wait returns in 10 s, FULL | 200 | 7 | 18:23 perf-lab on WSL, includes deferred view construction |
| Home native instructions, FULL | 61.49 million | 55.58 million | 18:23 perf-lab Callgrind, median of three fixed replays |
| Dimmed Home UI process CPU | 0.230% | 0.038% | 18:23 paired headless FULL, includes the app's Moon worker threads |

## Physical panel result

The hold ran the staged 18:23 stock-fbdev ordered-evdev pair while the stock UI process was paused and the camera was running. Home CPU fell 49.6%, with results of 2.133% and 2.133% in the baseline windows and 1.066% and 1.083% in the candidate windows. All-thread voluntary switches fell 89.6%. The Home result remained above the 1% goal. Each other tab's short candidate window was below 1%. These measurements cover the 18:23 pair. The later KMS and WebSocket stack has no paired idle measurement here.

The median and p95 press latency improved, but both arms had long tails. The candidate's first post-idle press took 31.00 ms in one window, versus a median of 5.95 ms across its 22 subsequent presses. The run therefore does not establish that the first press after idle is consistently as fast as later presses. The candidate swallowed its dimmed wake press and reached full brightness in 72.84 ms. The 415-second work cutoff stopped the run during baseline dim startup. Cleanup restored exactly one deployed app, PID 554, and released the lock. [Raw panel samples](results/panel.jsonl)

## Changes

The main loop waits on the ordered input descriptor, the current DRM descriptor, and a nonblocking worker pipe. The timeout is the earlier of the deadline returned by `lv.timer_handler()` and a pending flip's recovery deadline. QueuedPointer keeps its LVGL read timer paused while released and retains its active-contact behavior for gesture and hold processing. The worker pipe coalesces overlapping updates and also wakes the wait on SIGTERM so Pipeline's display and input cleanup can run.

The retained 400 ms UI tick becomes a deadline timer. Moon wakes it after a changed state, light, network, file or history publication, metadata completion, or command result. The UI also schedules its own clock minute, toast expiration, pending action timeout, offline escalation, view retry, brief hidden-view prebuild, and dim transition. Hidden views refresh opportunistically during other work. Cached geometry and displayed-value checks remain in the retained app.

Dimming is one brightness write. Regular label refresh and hidden-view work suspend while dimmed. Pipeline's wake still presents before restoring full brightness and swallows the wake contact. The wake also marks a UI update ready. Printer state changes can still wake the display, and the stock UI watchdog retains its five-second cadence.

## Wakeup inventory

| Source | Before | After | Host CPU and behavior |
| --- | --- | --- | --- |
| Main loop | 18:23 capped select at 50 ms. L1 waits on input, DRM and LVGL, including the 400 ms app timer. | Select on readiness or first actual deadline, plus the worker pipe | On 18:23, Home LVGL handler CPU was 0.70 → 0.19 ms/s, including timer callbacks. See the host JSON for per-thread CPU and switch counts. |
| Input reads | 0 native timer calls/s while idle on ordered evdev | 0 native timer calls/s while idle on ordered evdev | The prior stock driver in the 18:10 READY snapshot ran approximately 30 native reads/s at 1.11 ms of instrumented callback CPU per second. |
| Refresh | Pauses after repaint and resumes on invalidation | Same | About 0.001 ms/s of callback CPU in each warmed Home arm. Four callbacks across each 10-second perf-lab replay, including deferred prebuild. |
| LVGL and Motion animations | 0 idle timer calls/s on the Home fixture | 0 idle timer calls/s | LVGL parks its animation timer with an empty list. Motion parks its timer when its final track ends. Input contact and press feedback have timers only during interaction. |
| UI tick, clock and live labels | 2.50 UI checks/s on Home | 0.25 UI checks/s on Home | Home label callbacks used 0.039 → 0.003 ms CPU/s. The clock and local dryer countdown each schedule their next displayed minute. |
| Moon status, light, network and files | Approximately 1 status worker wake/s, plus lower-frequency work from that worker | Same HTTP worker cadence in this snapshot | Roughly 0.1–0.15 ms CPU/s in the offline fixture. Repeated equivalent state samples preserve freshness checks on the slow watchdog tick and avoid UI notifications. The fixture excludes real network, net commands and the real catalog scan. |
| Moon job and metadata workers | 0 steady idle wakeups/s | 0 steady idle wakeups/s | Park on queues and the touch gate. Completion can wake the UI once. |
| Turntable | No app timer on the published snapshot | No app timer on the published snapshot | The still Home fixture uses the retained Home view. The turntable asset helper itself provides frame selection and has no clock. |
| Backlight and dim | 400 ms UI loop checked inactivity | One deadline per idle period, then one write | The existing low-power path is backlight dimming. The stock UI watchdog and Moon HTTP worker still run. |
| DRM readiness | Stock fbdev in the current integration snapshot | Await actual page flips when Pipeline is installed | Host pipe test covered ready, timeout, and stop sequencing with a simulated backend. |

## Verification and integration

- `PATCH-INTEG.diff` applies at zero fuzz to `scratch/integ/stack/L1-touchfeel/app`, which layers Touch-feel on the 18:47 KMS READY snapshot. Syntax and byte-for-byte patch replay passed. The previously queued physical pair remains on the 18:23 ordered-evdev snapshot as the lead requested.
- The L3 patch is pinned at SHA-256 `41e2378396045f72ef06143fd150244515550ded830f2b63fe88133dc5cb15a2`. A separate compatibility patch applies at zero fuzz after L8-pre-kms and KMS Tune. That delta restores `App.tick()` to a `None` return and keeps the next deadline in `self.update_deadline`. The wrapper test forwards the call while discarding its return and still observes the computed timer period. [Compatibility patch](PATCH-COMPAT-DELTA.diff) · [L8+KMS wrapper check](results/l8-kms-tick-wrapper-check.txt)
- The view-deadline delta applies after compatibility. The active view can register `View.wake_deadline` as a no-argument callback returning the next monotonic time or `None`. Its existing `upd` callback performs the due work. The host test reached the exact six-second deadline and kept hidden, dimmed, modal, touched, wake-pending and expired providers from adding repeated wakes. [View-deadline delta](PATCH-VIEWDEADLINE-DELTA.diff) · [Host test](check-view-deadline.py)
- Instant-nav's stacked host check included the view-deadline delta and the real hero. It verified that a hidden angle or colour change appears in the first Home frame and that the active hero timer and drag keep snapshots from being captured. [Stacked hero test](../instant-nav/evidence/hero-hook-host.log)
- The real-time host probe uses the local x86 build of the same LVGL source in FULL mode, an offline constant-state fixture, and callback counters from the exact timer layout. The per-tab sample windows were 12 seconds, with a separate 24-second warmed Home pair. These tests stub hardware display creation. The host touch probe writes evdev-format records into a pipe and samples the headless framebuffer. The L1 warmed Home sample was 6.06 → 3.61 ms. Short-window latency varied by view. Physical touch latency and the ARM CPU acceptance bar require the paired panel hold.
- On L1, perf-lab's 10-second idle window includes deferred view building and asynchronous thumbnails. The pinned candidate executed 1.49% more instructions, with one additional LVGL object and one additional flush in the window. Wait returns fell 91.9% and timer callbacks fell 90.8%. Runs stayed within 0.04% of their arm's median. [Pinned L1 PARTIAL capture](results/perf-lab-l1-pinned-partial-idle.json)
- The 18:23 comparison builds the same 298 objects in each arm during its 10-second idle window. PARTIAL measured 9.55% fewer instructions, and FULL measured 9.61% fewer. Each arm reproduced its instruction count across three runs. [18:23 PARTIAL capture](results/perf-lab-partial-idle.json) · [18:23 FULL capture](results/perf-lab-ordered-idle.json)
- The 18:23 PARTIAL and FULL interaction replays passed all five tabs, both Files paging directions, press-and-hold confirmation, and print telemetry updates. On L1, the default interactive suite encountered a geometry mismatch between instrumented and counted runs on Controls. A repeat with thumbnail futures completed synchronously in the host fixture passed all nine interactions. The default L1 idle comparison completed without modification. [L1 interaction replay with synchronous decode](results/perf-lab-l1-partial-sync-interactive.json)
- The pipe saturation and readiness tests covered simultaneous input, DRM, and worker readiness, plus a worker waking an indefinite wait. A run-loop test covered DRM timeout and SIGTERM cleanup. A controlled thumbnail-worker test covered completion notification, contact deferral and release, and memory and capacity backoff. [L1 wake checks](results/l1-wake-check.txt)
- The KMS hunk adds the existing retry time to the UI deadline calculation. The worker decode completion hunk parks the thumbnail timer during decode and uses the wake pipe to publish on the UI thread. It defers work during touch, modal display, and dim periods. Low memory or pinned cache entries back off from 80 ms to one second.
- The integration tree ships the turntable loader. The Home screen in the paired snapshots does not instantiate it. The loader has no timer of its own. The motion timer parks when gesture and transition tracks finish.
- Moonclient already exposes `Moon(notify=...)`. When merging it, keep that constructor hook and its publication points. The polling notifications in this patch apply to the current integration tree. Subscription integration needs to preserve retries for visible metadata when telemetry remains unchanged.
- The panel runner stages an archive after acquiring its lock, uses only the fake Moonraker endpoint, and reserves time to restore exactly one deployed app. The plan is two 60-second Home windows per arm in ABBA order, 24 scanned-out press samples per arm, shorter checks for each other rail tab, and a dimmed sample per arm.
- The revised runner polls for HTTP 200 from the fake proxy, the test PID, the first painted Home frame, the probe pixel in scanout, and warm-up or dimming. The dispatch dry-run used a fake lock and a proxy that bound after 2.1 seconds. It reached all six arm starts, preserved the next FIFO row, and restored and released. The dry-run records control flow only. [Readiness dry-run](results/panel-readiness-dry-run.jsonl)
- The exact staged archive initially lacked the fake proxy's `moonwire.py` dependency. After adding it, an isolated host extraction imported all four entry points and the bundled proxy returned HTTP 200. The waiter now skips a lock directory even while its owner file is pending. A shell fixture verified it dispatches once when the lock clears.
