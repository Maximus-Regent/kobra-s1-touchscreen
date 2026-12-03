# Render track

This patch retains LVGL roots and replaces signature-driven screen deletion with updates to small regions. The five rail tabs warm up in idle ticks. Start, Print, Done, Error and Offline reuse their own roots on reentry.

## Review fix round 1

| Finding | Change |
|---|---|
| 1 | The first touch wakes the backlight on down and is swallowed through release. Attention changes also call `wake()` directly. Pipeline owns presentation before brightness in the integrated run loop. |
| 2 | A failed live callback logs at most once per 30 s per callback, and the remaining callbacks still run. Structural failures use the fallback. |
| 3 | The open slot picker replans the current file and follows the current tool's title and slot outline. It closes on file change or removal, missing metadata, or tool removal. |
| 4 | `activate_view()` is called by `show_view()` on root changes. `set_fill(o, color, opacity)` stores the motion-compatible resting fill. Widget deletion and event registration use `delete_widgets()` and `widget_event()`. |
| 5 | Idle ticks build one rail tab at a time after two seconds without touch. They check and refresh at most one stale hidden root per tick, rotating through cached roots. A failed hidden root is evicted and retried on activation. |
| 6 | The Files page keeps six cards in one grid. It changes each card's thumbnail contents, name, footer, visibility and tap path in place. |
| 7 | The fallback stops automatic retries after three consecutive failures of the same view. The fallback root stays mounted through retries and the Restart screen button stays available. Navigation can retry. |
| 8 | The Start hint remains in the scope of the design track. |
| 9 | `Moon.meta()` treats missing thumbnail files as stale, returns the existing plan without the missing paths, and queues extraction. The changed thumbnail source invalidates the retained image region. |

Files navigation uses a 10-second refresh window that accounts for both recent refreshes and queued requests. The metadata worker waits for touch release between extraction stages. A ZIP read or HTTP request already in progress completes before the next checkpoint. All five Moonraker worker threads set their own nice value to 19.

### Verification

The exact-LVGL host replay and the paired physical-panel benchmark have separate result directories. The host replay keeps the reviewer's eight-file fixture, picks a second filename that fits the retained title, and publishes the second print's 30% progress before the cancellation poll. It uses a replay-only fake Moonraker on a per-run loopback address at port 7199.

- `results/fix-round-1-host/s1/` passed all 34 staleness assertions with 24 captures. They include a gate changing under the picker, the Start file disappearing and returning, Tune staying open across speed updates, and the retained print and Done screens switching files.
- `results/fix-round-1-host/s2/` showed brightness 255 during the 0.5 s wake press. With an injected tick-tail failure, the first touch woke Home and the second opened Files. Injecting `time_left()` failures left Pause and Stop on screen. The faulty callback logged once during the two-second probe.
- `results/fix-round-1-host/s3/` completed all 24 circuits and 264 taps. Every checkpoint from circuit 4 through circuit 24 had 458 LVGL wrappers, two class-wide callback entries and zero retired wrappers. Host RSS was 47,616 KiB at circuit 4 and 47,620 KiB at circuits 8 through 24.
- `results/fix-round-1-host/s4/` showed identical content pixels while holding the disabled Files back button and disabled jog control.
- `results/fix-round-1-host/fix-checks/` passed all 22 focused assertions. These checked one hidden refresh per tick, idle prebuild, tile and label identity after paging, opening the correct file, thumbnail regeneration after touch release, the Files refresh window, picker outlines, and exactly three structural failures before retries stopped. All five worker threads reported nice 19. Host RSS was 47,232 KiB on first Home and 47,240 KiB after the five browse roots were ready, with six roots including Offline and 383 registered LVGL wrappers.
- The two-file patch replayed byte-for-byte on the baseline and both files compiled. The retained-view smoke test passed.

### Physical panel attempt

`results/render-fix-r1/` contains the recovered bench logs and partial baseline capture. The shared runner was invoked as `run-track.sh render render-fix-r1 --ab --wait --warm-cache --only tabs files --hz 60 --rounds 5 --navigation-seconds 2`. It reached 12 cached thumbnails after warm-up and aborted during arm A at **60,976 KiB MemAvailable**, below the 60 MiB floor. The baseline process peaked at **26,676 KiB RSS** in the health samples. Arm A recorded one tab phase without a matched presentation. Arm B never started, so this slot provides no paired latency or candidate panel RSS number.

The runner verified exactly one deployed app as PID 3886 before releasing Render's lock. SSH then disconnected. Uptime on reconnection showed a subsequent reboot, and another track acquired the panel lock. Render's staging directories were cleared after results recovery. The 67-case panel functional suite was skipped in this round. Its 67 passing assertions below are from the original candidate.

## Original round evidence

The previous run’s `baseline.jsonl` and `baseline-input.jsonl` cover navigation and synthetic printer state. In matched captures, median `App.render()` CPU time was 57–81 ms per rail destination and flushes covered 384,000 px. Median release-to-flush time was 139–589 ms. Changes to a slot, dryer, and pause reason also redrew all 384,000 px.

The earlier WSL baseline used the shared runner, six rounds, 60 Hz framebuffer sampling, and the stock framebuffer driver. Several transitions exceeded its 1.02 s sampling window or had no matching render. Raw records and the sampler statistics are in `results/baseline-wsl/`. These earlier probes guided the implementation. The final comparison uses a separate paired run under one panel lock.

## Implementation

- The app snapshots printer status while processing a tick, resolves the desired view and pending action once, and refreshes the visible view from that snapshot. Each view owns its label cache and structural update callbacks.
- A gate or mapping update changes a card’s plan footer when its displayed result changes. Start reserves the preview and slot-row geometry while metadata is pending. Filament selection changes the old and new outlines and affected controls. Dryer and pending print actions update their own regions.
- Clock, light, temperatures, progress, print speed, and other live labels write only when their displayed values change. Progress retains the fill and marker. The fill still invalidates its LVGL bounds when its width changes.
- A same-view update keeps Tune open and refreshes affected choices. The slot picker follows the current plan. Structural refresh and toast replacement wait for touch release.
- The generated Rinkhals binding keeps Python references to deleted objects. The app releases references after LVGL has handled deletion and bounds hold callbacks to the lifetime of their widgets.

## Tools

- `build-patch.sh` exports the `main.py` and `moon.py` hunks and verifies that they replay byte-for-byte on the baseline.
- `run-bench.sh` takes a local snapshot of the shared A/B runner at invocation. `compare.py` reports per-tab monotonic framebuffer timings and spread. The shared guard requires 70 MiB available at preflight and aborts at the 60 MiB floor. `capture-rss.sh` was used for the earlier baseline trace.
- Staging rewrites the PID and log file literals to `/tmp/render/app.pid` and `/tmp/render/app.log`. The normal app must be the only deployed `python main.py` before the test and after restoration. The imported probe routes actual session logs to disk.
- `run-verify.sh`, `fixture-harness/`, `verify-moon.py`, `exercise.py`, `probe.py`, and `summarize.py` exercise synthetic printer state and real panel input under the shared lock. The compatible fixture tools are pinned in this track because the shared runner evolved during the test work. The app, session logs, captures, and thumbnail cache for fixtures live on disk under `/useremain/tmp/render`. `clean-panel.sh` removes these staged files after collection and preserves the cooldown timestamp.
- `unpack-shots.py` decodes those framebuffer images on WSL. `panel-status.sh` reads the lock owner and available memory.
- `local-smoke.py` checks root reuse, quiet label updates, metadata arrival, Tune persistence, pause, and deferred completion with a local LVGL stub. `panel-progress.sh` tails an owned session. `join-queue.sh` appends only Render’s line to the FIFO.
- `run-review-host.sh` replays `s1` through `s4` from the independent review. `review-fix-checks.txt` adds assertions specific to this round.
- `recover-bench-results.sh` retrieves completed or guarded-abort evidence after a local SSH disconnect.

## Merge notes

Apply `PATCH.diff` with `patch -p1` from a copy of the baseline app directory. The main integration points with the motion track are `tap()`, `hold()`, `button()` and the screen builders. Keep per-widget callback ownership when adding motion events. Keep the render track’s per-view caches and off-screen setup when applying chrome changes. If an animation loads the root, set LVGL’s auto-delete flag to false so the previous root remains cached. The result still relies on the pipeline track for the cost of presenting a full-screen tab switch.

## Original round verification

The patch replayed byte-for-byte and compiled. The local state smoke test passed for root reuse, unchanged label writes, deferred navigation, wake swallow, dryer busy controls, metadata, Tune persistence, pause and completion, error and offline state, and fallback recovery. This uses an LVGL stub and provides state-machine evidence.

The first candidate panel session reached the launcher, but the probe did not write its PID within the harness’s seven-second startup wait. The normal app was restored and confirmed as PID 647. The functional runner now waits up to 35 seconds for the probe’s ready marker. Two SSH setup failures delayed the retry. Once SSH recovered, the new preflight failed because the normal app had no PID file before our session could start. The runner released its lock without touching the deployed app or injecting input. A later read verified the normal app at PID 1193 in its deployed directory, and the next attempt is queued under the same lock protocol.

After the maintenance reboot, `candidate-functional3` ran the patched app on the real panel and restored the normal app as PID 3864. All five rail destinations passed three visits. Files paging, sorting, Start loading and metadata arrival, the slot picker, filament selection, a live gate change, dryer on/off, Controls and homing, temperature, and an error notice passed. The Start captures show the preview, title and action areas at the same coordinates before and after metadata. The suite attempted Home immediately after dismissing the toast, before checking that the next frame was ready. That tap did not navigate, and the run ended there. The follow-up includes an explicit dismissal check.

That run captured 25,980 KiB peak app RSS and at least 68,708 KiB MemAvailable. Across three complete rail circuits, cached roots remained at six and the binding registry remained at 389 objects. Home RSS after each circuit was 25,904, 25,928, and 25,932 KiB. The warmed Home delta from the first ready Home snapshot was about 1.5 MiB. The earlier WSL baseline ended at 24,552 KiB. These memory observations use different fixture sequences.

`candidate-functional4` then passed all 67 panel assertions. It covered all tabs, both Controls subtabs, file paging and sorting, Start placeholders and arriving metadata, slot remapping, gate and dryer changes, command error dismissal, dimming and the swallowed wake tap, Tune persistence, live print data, pause and resume pending states, completion during a held touch, print and firmware errors, startup and connection loss, recovery and injected fallback. The fake proxy received one light request, one pause, and one resume. The harness restored exactly one deployed app process as PID 2953.

The full run peaked at 26,300 KiB app RSS and stayed at or above 65,112 KiB MemAvailable. Home RSS was 25,864 KiB after each of three rail circuits, with six roots and 389 objects on every circuit. The first ready Home was 24,364 KiB. This fixture run provides the all-views peak and evidence of stability across repeated rail visits.

Two initial screenshots were taken after checking the LVGL object tree and before the framebuffer had presented the new view. They are labeled `before-printing` and `before-done` in the capture folder. The monotonic traces record actual full-frame flushes for both transitions. The capture helper now waits for a framebuffer refresh before sampling.

## Original round targeted panel updates

These candidate-only observations use main-thread CPU time and the sum of LVGL flush rectangles. Wall times varied with process scheduling and polling.

| Change | App CPU | Flushed pixels |
|---|---:|---:|
| Gate color and active slot | 30.1 ms | 105,168 |
| Dryer on | 6.3 ms | 26,298 |
| Pause pending | 4.4 ms | 14,904 |
| Pause reason text | 3.1 ms | 32,768 |
| Print progress and layer | 3.8 ms | 83,710 |

The candidate applied Start metadata in 27.4 ms CPU and updated Tune speed under the dialog in 8.6 ms CPU. The optimistic light icon update took 0.7 ms CPU and flushed 5,664 px. Regions still rebuilding visibly include six Files cards when the page changes and the Move controls when homed axes change. Changing the rail destination still presents a full frame through the stock driver.

The first shared A/B attempt, `paired-native`, completed its baseline workload but its audit rejected a write to `/dev/null` before the candidate could start. Restoration verified deployed PID 2991. The printer lacked the shell `rmdir` command, so `release-empty-lock.sh` verified the restored app and empty render lock and removed that directory with Python. The lead and Bench fixed both harness issues. This attempt supplies no before-and-after numbers.

`paired-final` still had a staged guard from before Bench allowed the LVGL binding to run `file -b` on its Python executable. The active baseline arm logged that audit rejection. `stop-native-run.sh` identified the owned runner and requested its restoration early. `mark-cooldown.sh` recorded the cooldown after release. The lead reserved the next eligible Render slot for a fresh stage.

## Original round back-to-back panel A/B

`results/render-ab/` contains the completed baseline and candidate arms from one lock hold on the physical panel. Both used the stock framebuffer driver, explicit thumbnail warm-up, five rail circuits, 1.5 s navigation windows, 60 Hz sampling for tabs, Files and print updates, and 240 Hz for the small Stop ROI. Both had 12 cached thumbnails after warm-up. The benchmark exercised short holds and slide-offs with zero command requests and restored exactly one deployed app as PID 438.

The table excludes the first measured rail circuit and uses the 16 of 20 remaining tap positions matched in both arms. Matching requires the expected destination render, a full 800 × 480 flush, and a sampled framebuffer change in the corresponding window. Values are medians with observed minimum–maximum ranges in brackets.

| Destination | Pairs | Baseline `App.render()` ms | Candidate `App.render()` ms | Baseline release → FB ms | Candidate release → FB ms |
|---|---:|---:|---:|---:|---:|
| Controls | 3 | 126.1 [77.4–194.8] | 0.8 [0.7–43.2] | 179.4 [132.8–218.3] | 81.5 [47.8–486.7] |
| Filament | 4 | 158.3 [75.4–505.9] | 16.6 [0.9–34.8] | 374.2 [145.4–557.0] | 138.6 [100.9–727.0] |
| Files | 2 | 787.6 [718.3–856.8] | 1.0 [1.0–1.1] | 979.0 [959.4–998.6] | 491.1 [457.2–525.1] |
| Home | 4 | 100.9 [78.4–132.7] | 1.3 [1.0–13.6] | 304.2 [241.7–319.0] | 782.3 [242.9–984.7] |
| Settings | 3 | 72.2 [67.9–76.4] | 1.1 [0.9–1.8] | 136.7 [134.1–138.5] | 84.9 [51.0–103.4] |
| All | 16 | **100.9 [67.9–856.8]** | **1.0 [0.7–43.2]** | **270.8 [132.8–998.6]** | **203.2 [47.8–984.7]** |

Rail median render thread CPU across the shared summary was 62.4 → 1.1 ms. The median full-refresh thread CPU was 9.6 → 10.0 ms, while its wall time was 76.1 → 202.9 ms. Rail latency varied substantially even within the pair, and the Home median increased. The framebuffer measurement covers presentation in memory with a nominal 16.7 ms sample period. LCD scanout and pixel response remain unmeasured.

The five matched live updates used a median of 134,018 px [132,282–159,542] before and 121,028 px [118,456–145,298] after. Files paging used less render thread CPU at 73.0 → 53.7 ms in the shared summary. Its median release-to-first-framebuffer change increased from 274.4 to 467.3 ms in this slot. File pages still reconstruct the visible cards, and the paired result leaves paging latency unresolved.

Rail median app RSS was 25,846 → 25,812 KiB. The ranges were 24,344–26,004 and 24,328–25,816 KiB respectively. Sampled peaks were 26,160 and 25,840 KiB. The slot's lowest sampled MemAvailable was 68,268 KiB. These figures apply to the paired workload. The separate fixture peak of 26,300 KiB includes visiting Start and the extra system screens.

The per-arm summaries flag 12 baseline and 10 candidate phases across the entire workload, including missing samples and censored settle times. The matched rail table excludes missed and unmatched transitions. Reproduce it with `python3 compare.py --skip-rounds 1 results/render-ab/A results/render-ab/B`.

## Handoff

The production diff applies byte-for-byte to the supplied baseline with `patch -p1`. For integration, attach the rail cue at `activate_view()`, move the Files `grid` during a swipe, and retain the object-based overlay and shared deletion and event paths. Start spacing belongs to the design patch. Pipeline can replace the body of `wake()` to present before raising brightness. Its thumbnail hunk needs a hand-port into `draw_thumbnail()`, where the shared renderer and the Files tiles now build their image contents.
