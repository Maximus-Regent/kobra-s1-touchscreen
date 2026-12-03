# RGA slide and fade on the Kobra S1

The integration set uses primed, in-process NEON for slide and fade. KMS owns the three scanout pages and queues flips only after painting the inactive page. The final layer applies in zero-fuzz order to the frozen `L13-review-prefix` and includes the tested ARM library and checksums. [Stack order and build instructions](final-layer/README.md) · [Shipping checksums](final-layer/SHA256SUMS)

| Metric | Before | After | How measured |
| --- | --- | --- | --- |
| L8+KMS slide median FPS | 58.22 serial | 72.75 pipelined NEON | Paired panel, 20 trials per arm, camera on and nice 0 |
| L8+KMS fade median FPS | 45.16 serial | 71.74 pipelined NEON | Same paired panel slot |
| L8+KMS slide release-to-first median | 32.91 ms serial | 57.12 ms pipelined NEON | Same paired panel slot, release to confirmed first flip |
| L8+KMS fade release-to-first median | 34.00 ms serial | 70.76 ms pipelined NEON | Same paired panel slot, release to confirmed first flip |
| L8+KMS endpoint and interruption | Existing serial path | Slide, fade and early finish passed | Host, real kms-tune pager with scripted DRM and QEMU Cortex-A7 pixel checks |
| Previous standalone slide CPU, 800 × 480 | 3.43 ms NEON | 1.93 ms RGA | Paired panel slot, 20 runs per arm, camera on and nice 0 |
| Previous standalone slide missed vblanks, 800 × 480 | 11/440 NEON | 6/440 RGA | Same paired slot and scheduler |

## Camera-on paired panel runs

The panel ran at 76.22 Hz with the camera process resident. RGA and NEON alternated in batches of five for each slide extent, using the same KMS scheduler at nice 0. Each slide targeted 22 vblanks, and each fade targeted 17. FPS and CPU are medians over completed trials. CPU includes the main transition loop and the RGA worker where applicable. The first-flip clock starts after both endpoints are ready and the outgoing page has scanned out. These figures measure a standalone fixture. [Timing table and individual runs](results/latency-profile/timings.md) · [Raw profile](results/latency-profile/printer/session.log)

| Transition | Extent | Engine | Runs | FPS median (range) | CPU ms per presented frame | Missed slots | Endpoint-ready to first flip ms, median / p95 / max |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Slide | 800 × 480 | RGA | 20 | 76.22 (69.29–76.23) | 1.93 | 6/440 | 12.85 / 12.90 / 15.53 |
| Slide | 800 × 480 | NEON | 20 | 76.22 (69.29–76.23) | 3.43 | 11/440 | 12.85 / 25.88 / 39.00 |
| Slide | 696 × 480 | RGA | 20 | 76.22 (69.29–76.23) | 1.95 | 5/440 | 12.83 / 12.89 / 12.90 |
| Slide | 696 × 480 | NEON | 20 | 76.22 (69.29–76.22) | 3.35 | 8/440 | 12.84 / 25.92 / 26.01 |
| Fade | 800 × 480 | NEON | 20 | 67.25 (40.35–76.22) | 5.79 | 56/340 | 12.85 / 38.84 / 39.08 |
| Fade | 696 × 480 | NEON | 5 | 71.74 (62.77–76.22) | 6.07 | 5/85 | 12.85 / 51.86 / 51.86 |

RGA met the 18.12 ms ready-endpoint target on every paired slide. NEON's slide medians met it at both widths and its p95s exceeded it. Each of the 125 completed transition runs ended on the expected framebuffer with all 480 RGB rows matching. KMS flipped at vblank after painting inactive pages. The test verified digital scanout and final pixels. Optical tearing and physical tap-to-photon latency remain unverified. [Scanout trace](results/latency-profile/printer/session.log)

The runner reached its lock-time cutoff after 20 full-width and five content-width NEON fades. The three alternate RGA blend probes and the RGA fade arm were left unrun. The earlier 800-wide BGRX blend failed RGB validation, so this slot yields no measured RGA fade comparison. The resident camera was PID 1526. Minimum sampled test memory was 91,028 KiB, with 84,280 KiB recorded at resident preflight. The resident CMA view showed 34,816 KiB total and 32,564 KiB released. The RGA IRQ counter advanced from 213 to 214 on the seed probe and to 2,874 by cleanup. Kernel logs were byte-identical. The runner restored deployed PID 3596 and released the lock. [Memory samples](results/latency-profile/printer/memory.log) · [Resident CMA](results/latency-profile/printer/cma-resident.log) · [Final interrupts](results/latency-profile/printer/interrupts-after.log) · [Restoration and kernel evidence](results/latency-profile/session.log)

### Missed vblanks

The priority experiment interleaved five runs per nice value at each width. At 800 × 480, nice 0 had zero misses and nice +10 had five. At 696 × 480, nice 0 missed three and +10 missed two. Across both widths, nice 0 missed 3/220 target slots and +10 missed 7/220. The runner selected nice 0 for the paired arms. The comparison covers an idle printer with its camera process resident. [Priority trace](results/latency-profile/printer/priority.log)

**Drop cause — scheduling.** In the 800-wide paired RGA runs, missed-slot request wall time reached 16.28 ms, while submission through worker completion stayed within 2.09 ms and the librga calls stayed within 1.91 ms. The caller also took up to 10.46 ms to wake and up to 10.37 ms to return from a flip ioctl around those misses. A 696-wide priority trial observed 21.81 ms from the previous vblank to the thread waking. There was one 696-wide +10 librga wall-time outlier of 8.40 ms. The timings include kernel and userspace scheduling, so they cannot isolate hardware execution or DDR bandwidth. They support moving composition one frame ahead and eliminating worker round trips. The ledger records one row per missing target slot and leaves stages blank when no related frame or job ran. [Per-miss ledger](results/latency-profile/missed-vblanks.csv) · [Timing distribution by stage](results/latency-profile/drop-timings.md)

**Slide — NEON for integration.** Both engines reached 76.22 FPS median. RGA used 1.93–1.95 ms per frame versus NEON's 3.35–3.43 ms and missed 11 target slots across 40 paired slides. The zero-miss gate keeps RGA experimental.

**Fade — NEON restricted to 696 pixels for rail navigation.** NEON's measured 800-wide fade cost was 5.79 ms CPU per frame at 67.25 FPS. The optimized producer still needs joint panel timing. RGA fade awaits pixel-correct blend verification.

## L8+KMS integration export

Apply kms-tune's final export to the frozen `scratch/integ/stack/L8-pre-kms/app`, then apply `PATCH-INTEG.diff`. The new engine uses NEON in-process for retained browse views reached through the rail while the printer is in standby or complete. Slide is the default when no mode is configured. Set `KOBRA_TRANSITION=fade` to select fade or `KOBRA_TRANSITION=off` for a cached cut. Explicit legacy Instant-nav effect selections can use the scalar compositor if NEON fails to load. The experimental `KOBRA_TRANSITION_ENGINE=rga` selector falls back to NEON in the integration build. The RGA lab path remains available separately. [Rebased export](PATCH-INTEG.diff) · [KMS base patch](../kms-tune/PATCH-INTEG.diff) · [Original RGA prototype patch](PATCH.diff)

Instant-nav pre-renders the destination in an idle snapshot. At navigation, it pauses LVGL and saves the outgoing rotated shadow in the existing full-frame LVGL scratch buffer. The cached destination goes in the rotated KMS shadow. The producer borrows both until the final flip, with zero additional full-frame allocations. It initializes the 104-pixel rail once per page and animates the remaining 696 pixels. Fade also classifies equal rows once and skips them after each page is initialized. In the earlier panel fixtures, 423 of 480 content rows changed, compared with 460 across the full width. The ARM synthetic fixture verified a 160-dirty-row fade on three pages. These are pixel-work counts. [Frame producer](integ/ui_transition.py) · [Native kernels](integ/ui_transition_rows.c)

### Pager and cross-track hunks

- `instant_nav.py` uses `Scanout.start_transition(producer, on_finished)` with `next_frame(t)` at 22 slide or 17 fade slots. The actual kms-tune pager reserves and submits each page, keeps a frame of lookahead when the third page exists, and marks the shadow current only on the endpoint. The app resumes retained LVGL damage after final DRM completion.
- `main.py` protects the borrowed scratch across wake, replacement views and render failures. The existing touch dispatcher calls `Scanout.finish_transition()` through Instant-nav's cancel path, and the pager discards the unqueued frame before preparing the endpoint. DRM and fbdev pipeline files are unchanged.
- Use `bash build-transition.sh` from the patched app to produce `artifacts/ui_transition.so`. The export applies with zero fuzz after kms-tune on a manifest-verified private L8 copy. QEMU Cortex-A7 verified the libc-only library and pixel-exact slide and fade. Host tests exercised the actual rebased pager's lookahead, exclusivity, final scanout pixels and interruption. [Verification runner](verify-integ.sh) · [ARM pixel test](check-integ-transition.c) · [Pager handoff test](check-integ-transition.py)

### Joint panel plan

The A arm is L8+KMS with the existing serial Instant-nav effect enabled. The B arm uses the same KMS layer and NEON's pipelined producer. ABBA for slide and BAAB for fade each give 20 Home↔Files runs per arm at UI nice 0, with the camera process resident. The runner logs actual DRM sequence and time, CPU per displayed frame, release-to-first and ready-endpoint-to-first flip, and the ordered return tap once per block. Each normal trial waits for refreshed idle snapshots before continuing.

HTTP 200, app PID and Home scanout are gated within 20 seconds at ≤250 ms polling. The Home marker is emitted from Home's actual LVGL `REFR_READY` after the pager consumes the completion and the CRTC selects its front page. Snapshot warm-up is a separate pre-touch gate. The test wrapper skips backlight writes. The host rehearsal passed 80 simulated trials and eight ordered return taps using a fake FIFO and delayed HTTP, PID and Home scanout. The exact queued archive also passed isolated Python, actual proxy HTTP and WebSocket, and QEMU ARM verification. With the real archived apps, native host LVGL, and emulated DRM, the baseline and candidate confirmed Home within 74 ms with no boot player configured. [Stage script](stage-joint.sh) · [Panel runner](joint-session.py) · [Host dry run](results/l8-kms-panel/dry-run.log) · [Queued archive check](results/l8-kms-panel/archive-check.log) · [Host Home scanout](results/l8-kms-panel/home-scanout-host.log)

The Files fixture has 12 entries and serves placeholder metadata. PNG data is unavailable, as verified by HTTP 404 in the extracted archive. Warm-up and settle use the retained snapshots and an idle pager. A separate replay used the real archived app and staged touch decoder with host LVGL and emulated DRM. Both slide directions presented all 22 slots, both fade directions presented all 17 slots, and the mid-transition Home tap reached the target in event order in both arms. [Exact fixture check](results/l8-kms-panel/archive-check.log) · [Host gesture replay](results/l8-kms-panel/gesture-host.log)

### Joint panel results

The camera-on slot completed all 80 timed Home↔Files trials and all eight mid-transition return taps in order. MemAvailable stayed at or above 73,500 KiB. The kernel logs were byte-identical. The runner restored deployed PID 3893 and released the lock. Panel logs confirm the Files placeholders. Each trial checked the selected CRTC framebuffer on the endpoint flip. Optical tearing was outside the measurement. [Panel trace](results/l8-kms-panel/printer/session.log) · [Timing distributions](results/l8-kms-panel/timings.md)

| Effect | Engine | Median FPS | Median CPU ms/frame | Missed DRM sequences | Release→first median / p95 ms | Endpoints ready→first median / p95 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Slide | Serial | 58.22 | 5.76 | 236 | 32.91 / 289.11 | 22.04 / 121.15 |
| Slide | Pipelined NEON | 72.75 | 5.41 | 67 | 57.12 / 76.89 | 50.33 / 71.36 |
| Fade | Serial | 45.16 | 8.26 | 309 | 34.00 / 234.56 | 23.53 / 64.33 |
| Fade | Pipelined NEON | 71.74 | 6.90 | 41 | 70.76 / 133.89 | 59.42 / 126.74 |

The pipelined path improved frame cadence and lowered the release-to-first p95 in both effects. Its release-to-first medians rose and cached-endpoint fade p95 rose from 64.33 to 126.74 ms. In the pipelined panel traces, median queue-to-flip was 7.88 ms for slide and 8.28 ms for fade. Median preparation in the navigation call was 20.88 and 27.36 ms, followed by 17.31 and 20.06 ms from preparation end to the first queue. Fade preparation p95 was 99.88 ms. The added delay is visible before the flip ioctl. The trace did not independently time the two copies or fade classification. [Raw phase timestamps](results/l8-kms-panel/printer/session.log)

### First-flip priming delta

`PATCH-INTEG-DELTA.diff` applies after the L8+KMS integration export. It borrows the outgoing KMS shadow and pre-rendered destination directly. A pager hook queues at most one slot before LVGL activates the incoming screen, when the event loop is running and a writable page is available. It defers work for a pending flip or a transient `EBUSY`. A three-vblank deadline cuts the remaining animation to the endpoint without waiting inline for KMS. The usual event loop fills and submits later slots. Fade allocates its mask and binds the CFFI functions during idle setup, then compares rows after slot one is queued. Until endpoint completion the shadow remains the outgoing frame and pages are marked stale for partial LVGL repair. The completion callback copies the destination into the shadow and marks the confirmed front current. [Priming delta](PATCH-INTEG-DELTA.diff)

On the first emulator pass, neither arm entered `start_transition` with a pending or prepared page. The original first producer call followed LVGL activation, with 0.74–1.68 ms from pager acceptance to first paint. The first priming version began the call in 0.003–0.004 ms and queued before activation in all four sampled directions. The review identified a cold CFFI fade initialization cost of about 14.8 ms CPU on the first trial in each old fade block. [First host phase traces](results/l8-kms-prime/gesture-host.log) · [Independent trace review](../../review/neon-firstframe/ADVICE.md)

The first priming panel hold yielded ten control slides. The candidate confirmed an Offline frame and timed out before Home. No candidate animation or fade arm ran, so the partial hold gives no paired timing result. Kernel logs matched, deployed PID 3777 was restored and the lock was released. No WebSocket handshake record was captured for that arm, so the failure remains unresolved. [Partial hold](results/l8-kms-prime/printer/session.log) · [Candidate UI log](results/l8-kms-prime/printer/slide-B2.ui.log)

The final retry archive reproduced actual Offline→Home startup on host LVGL with emulated DRM, both after the Offline flip settled and when the HTTP connection became ready while that flip event was still unread. The pager declined the pending-flip prime probe, then confirmed Home. The real startup path reaches Home through ordinary LVGL load. Only navigation from one cached rail view to another selects the primed producer. The same archive completed the fake-proxy WebSocket upgrade on both startup paths. The host unit tests exercise `EBUSY`, re-entry prevention, the missing-event watchdog, the late-event watchdog, and shadow ownership through endpoint completion. The panel retry records both the server's upgrade status and the app's WebSocket connection outcome per arm. [Startup order replay](results/l8-kms-prime-round2/startup-order.log) · [Pager safety tests](results/l8-kms-prime-round2/verify.log) · [Exact retry archive checks](results/l8-kms-prime-round2/archive-check.log) · [Gesture and timing replay](results/l8-kms-prime-round2/gesture-host.log)

### Paired priming retest

The camera-on retry at nice 0 completed 20 slide trials per arm. All five started arms confirmed the fixture's HTTP 101 upgrade and the app's WebSocket connection. The runner restored deployed PID 657 and released the lock. The before and after kernel logs match. [Panel transcript](results/l8-kms-prime-round2/printer/session.log) · [Timing distributions](results/l8-kms-prime-round2/timings.md) · [Per-vblank ledger](results/l8-kms-prime-round2/missed-vblanks.csv)

| Slide | Median FPS | Median CPU ms/frame | Missed vblanks | Release to first flip, median / p95 | Cached endpoints to first flip, median / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pipelined | 74.48 | 5.50 | 96 | 57.52 / 124.10 ms | 51.87 / 79.14 ms |
| Primed | 71.17 | 5.34 | 74 | 29.44 / 63.71 ms | 23.26 / 33.42 ms |

The fade retry stopped after ten primed trials when the watchdog cut the interruption trial to the endpoint before the injected return. The return reached Home. Median release-to-first was 32.15 ms, cached-endpoint p95 was 200.04 ms and three of ten timed trials hit the watchdog. The slowest first painter took 191.17 ms wall time. Preparation took 3.47 ms and the entire trial used 24.23 ms of UI thread CPU. That puts at least 166.94 ms of the first painter off CPU. The dirty-row scan runs after the first painter, and the trace places the stall before the flip queue. The trace cannot distinguish scheduler delay from a kernel wait while reaching the page. The next runner records first-paint thread CPU directly. [Fade block and phase ledger](results/l8-kms-prime-round2/printer/fade-B1.trace.log)

### Review follow-up

`PATCH-INTEG-FIXES-DELTA.diff` follows the integration and priming patches in the final FX60 layer. A flush discarded while the transition owns scanout sets the repaint flag, so a forced LVGL refresh is replayed after resume. Both the fbdev and KMS dispatch paths use this flush callback. Frame production and endpoint-copy failures now follow a transition-specific error path. An inline failure can display the cached endpoint, and an asynchronous failure resumes LVGL with a redraw while retaining KMS. Actual DRM I/O errors keep the existing display recovery path.

A press that begins during a transition requests the endpoint and is consumed through release in the queued evdev decoder, even if its first report is delivered after the endpoint completion. Host replays at 50, 150 and 280 ms into the Controls slide consumed the press, repaired a deliberately dropped refresh and delivered the next press to the visible fake control. All three patches applied in order with zero fuzz to a private copy of `L8-kms-idle-noflash-memgate-scaler/app`. The follow-up was host tested and kept out of the immutable retry archive. [Review](../../review/opus-stack/REPORT.md) · [Follow-up patch](PATCH-INTEG-FIXES-DELTA.diff) · [Controls replay](results/l8-kms-prime-round2/controls-followup-host.log)

### Paired fade retest

The camera-on, nice 0 session ran 20 Home↔Files fades per arm on the frozen SCALER2 and Bootscreen prefix. All four arms confirmed Home scanout and WebSocket upgrade. The two earlier attempts stopped before touching the deployed app, at a 72 MiB preflight and then at a duplicate deployed-process check. The completed session retained at least 69,640 KiB available, restored deployed PID 2742 and released the lock. The kernel logs match byte for byte. [Archive checks](results/l8-fade-panel/archive-check.log) · [Panel transcript](results/l8-fade-final/printer/session.log) · [Per-vblank ledger](results/l8-fade-final/missed-vblanks.csv)

| Fade | Median FPS | Median CPU ms/frame | Missed vblanks | Release to first flip, median / p95 | Cached endpoints to first flip, median / p95 | Watchdog cuts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pipelined | 76.21 | 6.76 | 41 | 57.31 / 101.40 ms | 52.39 / 88.17 ms | 0/20 |
| Primed with slot skipping | 66.69 | 7.18 | 67 | 30.40 / 57.38 ms | 24.11 / 49.22 ms | 1/20 |

The cut in B4 trial 8 followed confirmed scanout of the first intermediate page. That flip took 91.05 ms from cached endpoints, including 71.00 ms in first paint at 5.34 ms thread CPU. It presented slot 17 another 39.39 ms later. In B1 trial 7, the first event was handled 275.70 ms after physical scanout. The elapsed-time scheduler then skipped expired slots and presented the endpoint without a watchdog cut. The measured fade met both latency targets and failed the no-visible-abort target. [Timing distributions](results/l8-fade-final/timings.md) · [Worst first completion](results/l8-fade-final/printer/fade-B4.trace.log) · [Late event](results/l8-fade-final/printer/fade-B1.trace.log)

The shipping watchdog checks the deadline just before the first submission. A late initial paint is replaced on the private page before it can reach the CRTC. A successful first submission disarms the watchdog. Late completions advance the fade timeline and skip intermediate pages as needed. The configuration `KOBRA_FADE=cut` selects a cached cut for Home, Filament, Files, Controls and Settings rail navigation when fade is selected. Integration will exercise the corrected watchdog in its 20-trial post-r5 panel run.

The extracted `L11-r5-waiting` archive passed 11 transition tests and 10 ownership tests. The replay of B4's 91.05 ms late first completion let the animation continue and present its endpoint. A separate test delayed the first paint past the deadline and observed two paints to the same private page followed by a single endpoint queue. A deadline that expired before the first paint also produced only the endpoint. Actual archived LVGL replays covered both directions of both effects, the cut override, pending and settled startup, and the three Controls tap times. The 40-trial readiness rehearsal used a 4.2 s delayed HTTP proxy. [Exact archive checks](results/l11-shipping-host/archive-check.log) · [Gesture replay](results/l11-shipping-host/gesture-host.log) · [Cut override](results/l11-shipping-host/fallback-host.log) · [Controls replay](results/l11-shipping-host/controls-host.log) · [Readiness rehearsal](results/l11-shipping-host/dry-run.log)

The evdev descriptor requests `CLOCK_MONOTONIC`, matching the pager's cutoff for buffered input. Transition completion clears the active gate. The first accepted fresh press clears the buffered-report cutoff. If the driver declines monotonic timestamps, rail navigation uses cached cuts. In the exact L12 host replay, all three mid-slide presses were swallowed and the first fresh press reached the visible fake heater control after a one-hour wall-clock rollback. Endpoint preparation now runs under the flush-resume guard. An injected shadow setup failure presents the cached destination and keeps KMS. [Round-2 review](../../review/opus-stack-r2/REPORT.md) · [Rollback replay](results/l12-release-clock/controls-host.log) · [Setup failure regression](results/l12-release-clock/archive-check.log)

### L17.1 fade fixture follow-up

The first physical fade completed. The reverse tap reached Home through a cut after `parts_changed` detected a different Moon state object. On the archived fixture, Home and Files subscribe to different projections of static status. Files adds `mmu.ttg_map`, so switching views can change state identity without changing the retained screen's revision or stamp. The trace's `busy` flag reported the KMS pager's state. [Physical trace](../../integ/evidence/panel-design-perf-l171-retry/design-run/fade-trace.jsonl)

The timing wrapper supports `FX60_PIN_RAIL_SUBSCRIPTION=1` to use the same Files status projection in both directions. `sample_fades` waits for a fresh `fade-ready` event for the intended destination. With `allow_cache_miss=True`, a missed keeper is logged separately and the next tap waits for both logical activation and the destination's confirmed CRTC flip. Pre-submission watchdog cuts are also reported separately from executed fades in that mode. Call `sample_fades(..., count=10, allow_cache_miss=True, max_attempts=30, timeout=120)` for each arm while enforcing the outer lease in the integration runner. The host replay used the extracted physical payload, native host LVGL and emulated DRM. The fixed projection completed 20 fades without misses. The injected-miss run logged one confirmed Home cut, reversed from Home and completed 10 fades in 11 attempts. The attempt and deadline tests both stopped incomplete arms. [Host regression](check-l171-fade.sh) · [Bounded retry replay](results/l171-fade-host.log)

### Home and Files cache fix for L17.2

Home, Files and the file Start view now share the existing Files MMU subscription. The only added Home field is `ttg_map`, which Files uses to display mapped slots. Keeping that field current on Home lets both views reuse their snapshots through a rail switch and preserves the existing freshness checks for actual state changes. The patch touches only the subscription table in `moon.py`. It applies with zero fuzz to frozen `L17.1-UX1` (manifest `a330c8f60970dd1b7d24e1f1f5bf3ef91e229edd8dcea5ec765f9db254dfb04f`) and retains UX1’s paused-print and MMU runout fields. [Patch](PATCH-FX-CACHE-KEY.diff) · [SHA-256](PATCH-FX-CACHE-KEY.sha256)

The rebased UX1 host replay completed 20 fades in each direction, with 40 attempts, zero cache misses and zero watchdog cuts. It used the production subscription and an emulated CRTC. Two separate fixture changes while Files was visible invalidated Home’s snapshot. The first confirmed Home flip showed the new nozzle reading of 86° after the temperature update and the new Finished caption after the print-state update. Both checks compared pixels in the affected region. [UX1 navigation replay](results/fx-cache-key-ux1-navigation.log)

The warm-Home CPU comparison used the original L17.1 archive with adaptive memory disabled. Both modes ran in baseline, patched, patched, baseline order, with 25 seconds per sample at nice 0. The LEAN fixture simulated print activity while Home remained visible. Median CPU is expressed as a percentage of one host core.

| Mode | Baseline process | Patched process | Baseline UI thread | Patched UI thread |
| --- | ---: | ---: | ---: | ---: |
| RICH | 0.157% | 0.146% | 0.033% | 0.028% |
| LEAN | 0.480% | 0.441% | 0.210% | 0.208% |

The measured medians showed no increase. The shared subscription added 20 serialized bytes and 88 shallow CPython bytes per fixture Home status in standby and printing. LEAN process PSS ranged from 35.90 to 36.05 MiB on baseline and 35.74 to 37.56 MiB with the patch across the two samples per arm. Process PSS varied between runs and does not isolate the field’s memory cost. [Host CPU and memory samples](results/fx-cache-key-idle.log) · [Replay script](check-fx-cache-key.sh)

### Shared rail slide timing for L17.4

L17.2 already used the same 22-slot schedule for animated rail navigation in both directions. The faster outbound panel samples were cuts. The delta sets a shared eight-vblank slide schedule (104.96 ms at 76.22 Hz), used by both the primed pager and the legacy compositor. Direction still selects which way the content moves. Fade stays at 17 slots. The file detail Back button uses ordinary view loading. [Tab switch measurements](../tabswitch/REPORT.md) · [Patch](PATCH-HOME-SLIDE.diff) · [SHA-256](PATCH-HOME-SLIDE.sha256)

The patch applies with zero fuzz to frozen L17.2 and after `PATCH-TABSWITCH.diff`. The combined copy passed all 12 transition tests and 10 KMS ownership tests. [Test results](results/home-slide-unit.log)

The host replay used real LVGL, the production frame producer and emulated CRTC flips at 76.22 Hz. Each arm ran three slides in each direction. All runs presented every scheduled frame. The patched Home return matched the outbound Files slide at 91.84 ms from the first confirmed flip to the last.

| Destination | First to last, L17.2 → patched | Touch-down to endpoint median, L17.2 → patched |
| --- | ---: | ---: |
| Home | 275.52 → 91.84 ms | 333.77 → 143.26 ms |
| Files | 275.52 → 91.84 ms | 327.14 → 145.58 ms |

[Host slide samples](results/home-slide/slide-spans.json) · [Baseline trace](results/home-slide/slide-base.log) · [Patched trace](results/home-slide/slide-patched.log) · [Replay script](check-home-slide.sh)

The fade regression replay also completed 40 static fades with zero cache misses or watchdog cuts. With one deliberate cache miss, it confirmed the Home cut and completed ten fades in eleven attempts. `KOBRA_FADE=cut` presented the retained Files snapshot as a single flip after waiting for that destination to be ready. [Static fades](results/home-slide/fade-static.log) · [Cache-miss replay](results/home-slide/fade-retry.log) · [Cut override](results/home-slide/fade-cut.log)

### Render then slide on L17.5

The rail tap now projects pending state into the retained destination. If the already rendered pixels still match, it reuses them. Otherwise it redraws the destination into its existing writable snapshot page and offers that page to the primed producer. The foreground path allocates no buffers. It honors print and memory policy and uses a 25 ms preparation budget across deferred attempts. LVGL snapshot drawing is synchronous. If a draw overruns the budget, the navigation uses the ordinary destination refresh after the draw returns. Existing idle scheduling is unchanged. Each committed rail navigation logs the chosen effect, decision reason and synchronous preparation time. [Patch](PATCH-RENDER-THEN-SLIDE.diff) · [SHA-256](PATCH-RENDER-THEN-SLIDE.sha256)

The host pair used frozen L17.5 (manifest `e840fe8995704feab7176b030cdefc427a2e1fd9016679bca2248d232c3a8ba2`), real LVGL, adaptive memory enabled and emulated 76.22 Hz DRM. The local Moonraker fixture changed nozzle and bed readings at 1.5 Hz. Each arm used 40 taps after the five existing snapshot pages were warm. The original build animated 0 of 40 under this fixture. The patched build animated 40 of 40 and presented all seven frames on every run, for 76.22 FPS median. At eight vblanks, the render-first prototype took 152.1 ms median to settle on Files. The final schedule reserves one vblank for preparation across every rail destination.

| Destination | Baseline settled median | Patched settled median | Patched prepare median |
| --- | ---: | ---: | ---: |
| Home | 53.52 ms | 134.21 ms | 3.19 ms |
| Filament | 56.38 ms | 136.02 ms | 3.31 ms |
| Files | 63.88 ms | 138.18 ms | 9.32 ms |
| Controls | 57.24 ms | 136.45 ms | 3.26 ms |
| Settings | 55.65 ms | 137.16 ms | 3.32 ms |

Touch-down to visible press feedback was 12.39 ms p95 with the patch. The slide starts after release. Release to first slide frame was 17.01 ms p95, and the span from first to last was 78.72 ms in all 40 trials. The fixture used 45 ms holds. Eight additional animated endpoint checks covered all five tabs. The first settled scanout matched a fresh full RGB render of the destination, and the nozzle label agreed with the current fixture reading. The 12 transition tests, 10 KMS ownership tests and seven repair tests passed. The repair tests covered writable page ownership, dirty pixels, changed inputs, rendering errors and budget overruns. [Baseline replay](results/render-then-slide/baseline.log) · [Patched replay](results/render-then-slide/patched.log) · [Per-tap decisions](results/render-then-slide/patched-ui.log) · [Tests](results/render-then-slide/unit.log) · [Runner](check-render-then-slide.sh)

The paired warm-Home idle test kept adaptive memory enabled and used the same 1.5 Hz telemetry. In baseline, patched, patched, baseline order, each sample ran for 25 seconds with no taps. Median process CPU was 0.343% before and 0.337% after. Median UI thread CPU was 0.143% before and 0.147% after. The change was smaller than the variation between runs. The host figures are percentages of one core. The physical panel’s 1.5% gate remains unmeasured with this patch. [First baseline](results/render-then-slide/idle-base-1.log) · [First patched](results/render-then-slide/idle-patch-1.log) · [Second patched](results/render-then-slide/idle-patch-2.log) · [Second baseline](results/render-then-slide/idle-base-2.log)

## Clean-boot retest

The clean-boot retest began with zero kernel oopses and zero RGA completions. All 208 RGB pixels in the 16 × 13 offset-copy probe matched, and the RGA interrupt count advanced from 0 to 1. The later copy, rotate and two-rectangle slide jobs completed without a watchdog timeout. The final interrupt count was 10. The before and after kernel logs are byte-identical. The deployed app was restored as PID 1659 and the panel lock was released. Minimum sampled `MemAvailable` during the slot was 88,196 KiB. The earlier hang did not recur after reboot. [Retest transcript](results/clean-boot/printer/session.log) · [Interrupt snapshots](results/clean-boot/printer/interrupts-after.log) · [Kernel log](results/clean-boot/printer/kernel-after.log) · [Memory samples](results/clean-boot/printer/memory.log)

| Operation at 800 × 480 | n | RGA call wall ms | Request wall ms | App and worker CPU ms | Correctness |
| --- | ---: | ---: | ---: | ---: | --- |
| Copy | 3 | 1.29 | 1.79 | 0.66 | All RGB pixels matched |
| Rotate 180° | 3 | 1.16 | 2.09 | 0.84 | All RGB pixels matched |
| Two-rectangle slide | 1 | 1.47 | 2.50 | 0.79 | All 2,684 sampled pixels matched |
| BGRX blend | 1 | 1.79 | 2.31 | 0.69 | Failed RGB validation |

Values are medians. Request wall time includes both ends of the worker IPC. The 16 × 13 copy call took 0.28 ms. At pixel (423, 15), the blend’s two source BGR values were `[31, 27, 25]` and `[0, 0, 0]`. At alpha 128 the reference was `[15, 13, 12]`. The job reported success and returned the incoming value `[0, 0, 0]`. The runner stopped before it could measure the 696 × 480 cases, standalone FPS, dropped vblanks, tearing, or a paired NEON run. [Operation timing distribution](results/clean-boot/timings.md) · [Raw retest trace](results/clean-boot/printer/session.log)

## First native-cadence slide trial

With the camera running and nice +10, five 800 × 480 RGA slides presented 16–21 of 22 scheduled frames. Median FPS was **69.29**, with a range of **50.81–72.76**, and each run missed **1–7** scheduled vblanks. Median CPU was **1.70 ms per displayed frame** including the RGA worker and controller. The median of the five per-run p95 flip intervals was **26.24 ms**, with a worst gap of **65.60 ms**. Median fixture preparation to first flip was **38.71 ms**. The first flip followed the timing anchor by **13.12 ms** in each run. All five final scanout images matched all 480 RGB rows. The kernel logs were byte-identical, and the deployed app was restored as PID 835. [Timing table](results/slide-blend/timings.md) · [Panel trace](results/slide-blend/printer/session.log)

The printer’s loader stopped the first NEON arm before its timings. The wrapper was present and had a `libfx60.so` dependency. I replaced the two-library arrangement with one ARM library that needs only `libc.so.0`. `readelf` and the live rootfs check confirmed the dependencies. Before the follow-up was enqueued, QEMU Cortex-A7 with the cached printer uClibc interpreter loaded the new library and passed 696-wide slide and 800-wide fade pixel checks. The first trial collected no paired NEON result or alternate blend probes. [Rootfs dependency check](results/loader/printer-libraries.log) · [ARM loader proof](results/latency-profile/neon-loader.log)

## Original panel run

The first panel session stopped at the 16 × 13 offset-copy probe. The 12 s process watchdog killed the program with status 137 before a probe result or a transition frame appeared. The RGA completion counter remained at 93, the value recorded at the end of the flush track’s preceding run. The blocked operation is unresolved. The runner restored exactly one deployed `python main.py` as PID 747 with the stock screen process still paused. I cleared the empty lock directory left when the printer’s shell lacked `rmdir`, and corrected the release code. The safety brief stops further RGA testing after a hang. [Panel transcript](results/first/session.log) · [Post-restore kernel log](results/first/kernel-post-restore.log) · [Preceding RGA interrupt count](../rga/results/comparison/irq-after.txt)

| Transition | Measured FPS | CPU per presented frame | Tearing result |
| --- | --- | --- | --- |
| Slide, 800 × 480 or 696 × 480 | Unmeasured | Unmeasured | No transition reached scanout |
| Fade, 800 × 480 or 696 × 480 | Unmeasured | Unmeasured | No transition reached scanout |

The session ended before full-size blit or blend timings, offscreen app preparation, the KMS hard-cut controls, and the fake-Moonraker tap trial. There is no paired RGA-versus-NEON result. The flush track’s 13% CPU reduction and higher wall latency describe its separate rotate-and-flush workload. This run cannot distinguish the cost of DMA cache synchronization on that path from driver and scheduling overhead. The post-restore kernel buffer also contains two earlier Oops entries. Neither establishes the cause of this watchdog stop. [Flush track report](../rga/REPORT.md) · [NEON track report](../fx60-neon/REPORT.md)

## Blend argument check

The cached ARM archive’s `imsetOpacity` stores the opacity byte at offset `0x24`. The ARM build checks that offset against `rga_buffer_t.global_alpha`. The host test covers three requests with distinct foreground, destination and background handles, matching 64 × 64 rectangles, foreground alpha 128 and both remaining opacities 255. The proposed formats are BGRX for all buffers, BGRA for all buffers with opaque source pixels, and the same BGRA inputs with the premultiplied blend flag. Rockchip’s examples use `imsetOpacity` to set global alpha and combine `SRC_OVER` with the premultiplied flag for three-channel composition. [Opacity example](https://github.com/airockchip/librga/blob/2b32edcb97b601b25683e2941d888c8515da6d55/samples/alpha_demo/src/rga_alpha_global_alpha_demo.cpp) · [Three-channel example](https://github.com/airockchip/librga/blob/2b32edcb97b601b25683e2941d888c8515da6d55/samples/alpha_demo/src/rga_alpha_3channel_demo.cpp)

## Implementation

The standalone demo is set up to display screenshots from the app at 800 × 480 and 696 × 480. The app trial targets Home and Filament through a fake Moonraker with allowlisted reads. The app shares the pipeline track’s two XRGB8888 DRM scanout pages and imports their PRIME descriptors once into a separate RGA worker. The worker allocates both snapshots before the first enabled transition and passes their DMA descriptors back through a Unix socket. Setup has a two-second response deadline. Each later request has a 120 ms deadline covering submission and completion. On a failed job, the app kills the worker, retires its DRM pages, restores the original framebuffer and finishes the navigation through the software display path. These paths were built and tested with mocks after the panel run.

The outgoing image is captured from the completed KMS page by one RGA blit. LVGL renders the incoming screen offscreen into XRGB8888 in a contiguous DMA buffer. The ABI-checked snapshot shim comes from the pinned LVGL source. One RGA job rotates the snapshot into the inactive page and a second copies it back. The existing pipeline still needs the final image in its CPU shadow, which costs one readback from the cached CMA snapshot. The display refresh timer pauses during motion and preserves LVGL’s queued damage. The transition adds no explicit whole-screen invalidation. The app waits on the DRM descriptor and LVGL’s existing evdev descriptor instead of polling every millisecond.

The native 76.22 Hz schedule uses 22 vblanks for slide and 17 for fade, about 289 and 223 ms with cubic ease-out. Slide presents two clipped blits using one watchdog request. The cached ARM librga archive lacks `imbeginJob`, `improcessTask`, `imendJob` and `imcancelJob`, so this build submits the rectangles sequentially. Fade uses a global alpha and treats both XRGB sources as opaque. The content-only mode anchors the rail and updates it on the first use of each page. A press requests an early finish outside the LVGL touch callback. A dedicated, unrun RGB probe compares a combined rotation and three-buffer blend against the pre-rotated result. The animation uses the pre-rotated path.

## Memory and measurement

The RGA2e uses contiguous allocations. With deployed UI PID 747, paused K3SysUi PID 923 and `mjpg_streamer` PID 1522 resident, `/proc/meminfo` reported `CmaTotal` 34,816 KiB, `CmaAllocated` 2,252 KiB, `CmaReleased` 32,564 KiB and `CmaFree` 0 KiB. The Rockchip DMA heap bitmap reported 18,432 KiB total and 12 KiB used. These counters describe separate views and do not prove that a fresh allocation will succeed. The two CMA snapshots plus two DRM pages need 5.86 MiB of contiguous pixel storage. The existing 1.46 MiB pipeline shadow makes 7.32 MiB total, apart from the baseline LVGL draw buffer and worker overhead. The CMA cache API works on whole allocations, so the CPU-written incoming frame is flushed once with `END|WRITE`. There are no animation-frame cache ioctls. [Resident CMA and allocation bitmap](results/first/resident-cma.log)

The per-frame trace records RGA job wall time, app and worker CPU, completed DRM vblank sequence, timestamp, and missed slots. The standalone demo verifies the selected CRTC framebuffer and its final 480 RGB rows. Tearing verification depends on completed flips into inactive pages. The local ARM build, patch checks, eight simulated schedules, early finish, multi-event parsing and timeout handling all pass. Optical tearing and physical input are unverified.

## RGA prototype integration

- Keep RGA off by default pending an explanation of the stall and a fresh, authorized panel run. Apply `PIPELINE-ADDON.diff` to the pipeline app, or `PATCH.diff` to the baseline app. Build `fx_rga.so` and `fx_snapshot.so` with `build.sh` using the existing `rga` and `lvglbuild` caches. The benchmark copy uses `KOBRA_TRANSITION=slide` or `fade` and `KOBRA_TRANSITION_TRACE=1`.
- Land the transition hook at the retained app’s rail switch and validate against the tuned LVGL build. The prototype triggers its one-time allocation on the first eligible idle navigation, rebuilds the widget tree and draws a private LVGL snapshot synchronously. A short tap can be delayed during that preparation. Move allocation to idle warm-up and validate direct rendering into one preallocated CMA LVGL buffer. Preserve that buffer across the handoff to remove the remaining rotation/capture staging and the CPU shadow readback.
- Verify both BGRX blend inputs, the combined rotation-and-blend probe, and the actual worker overhead on hardware before considering driver batching or the production fallback. The current fallback is a software hard cut. A NEON animated fallback requires ownership of clean scanout buffers after a timeout. Small ordinary LVGL updates still use the pipeline’s CPU rotation.

## Reproduce

Run scripts with `wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-rga/<script>.sh`. Use `verify-integ.sh /home/z/venv-design/bin/python` for the integration export and `verify.sh` for the original RGA prototype. Rebuild the paired table and ledger with `summarize-retest.sh latency-profile` and `analyze-profile.sh latency-profile`. For a separately authorized hardware session, `retest.sh <new-session> stage profile` prepares the archive locally, reads one queue snapshot every 45 seconds, and transfers the archive after acquiring the panel lease.
