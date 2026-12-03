# Filament performance handoff

`FILAMENT.diff` applies to L8-pre-kms `main.py` at `46b682ec…`. The candidate ships `ace_widget.py` and the v4 pack in `assets/ace/`. The old compositor is saved as `scratch/design3d/ace_widget.v1.py` for comparison. The patch uses L8’s retained view and hidden refresh. The Filament view owns one ACE widget, four slot row regions, and separate detail, dryer and action regions. Bay and row taps use the same guarded selection handler.

The widget caches the base and eight A8 masks, inflates intersecting empty patches as needed, and blends the dirty rectangle into a temporary buffer. Active updates coalesce on a one-shot timer and flush the UI changes before compositing. Hidden updates complete during `refresh_parts()` so instant-nav can invalidate its saved page. Retirement cancels any queued timer through the stack’s widget lifecycle. The retained pixel data is **897,196 bytes** (412,160 base, 72,876 masks, 412,160 visible XRGB). Staging and empty patches are transient.

## Host results

Native WSL with the matching headless LVGL library. Both arms include `PATCH-FRESH-DELTA.diff` and use the same synthetic state and input. Attach timings include a headless redraw with snapshots disabled. Snapshot timings end at the host’s simulated submit. Samples are median / p95 in ms unless noted. [Base samples](evidence/fresh/base.json) · [Candidate samples](evidence/fresh/candidate.json)

| Measure | L8 + freshness delta | L8 + freshness delta + Filament |
|---|---:|---:|
| First Filament prebuild inside `refresh_hidden()` | 2.67 | 5.47 |
| Warm hidden gate-colour refresh, 24 | 0.22 / 0.39 | 1.03 / 1.36 |
| Home → Filament attach, snapshots off, 24 | 2.85 / 3.96 | 2.62 / 4.68 |
| Files → Filament attach, snapshots off, 24 | 2.92 / 3.57 | 2.69 / 2.91 |
| Home → Filament cached page submit, 24 | 0.21 / 0.84 | 0.14 / 0.21 |
| Files → Filament cached page submit, 24 | 0.18 / 0.33 | 0.13 / 0.19 |
| Slot tap’s `refresh_parts()`, 24 | 0.132 / 0.295 | 0.052 / 0.179 |
| Process RSS before → after prebuild, KiB | 53,268 → 53,276 | 53,396 → 53,412 |

The candidate’s selection ring appeared in a host flush before the LED on all 24 taps. Both nav origins attached the same retained Filament root. The host cold prebuild stayed below 150 ms, so it still runs in one L8 idle pass. The host process RSS samples include allocator reuse and are independent of the retained pixel count.

| ACE update, paired by transition | v1 full median / p95 | Incremental median / p95 |
|---|---:|---:|
| LED, 60 | 1.80 / 2.71 ms | 0.67 / 1.17 ms |
| Colour, 60 | 1.76 / 2.65 ms | 0.72 / 1.14 ms |
| Occupancy, 60 | 1.67 / 2.13 ms | 0.84 / 1.22 ms |

The visible XRGB buffer matched v1 after each of **600 random transitions**. All **16 occupancy combinations** and **four reference states** also matched the PNG-master compositor. The checks exercised deferred coalescing, cancellation on widget deletion, and corruption fallback with one logged warning. [Compositor samples](evidence/fresh/ace.json) · [Host screen](evidence/fresh/filament.png)

## Snapshot proof

With the freshness delta, a hidden slot colour change advances the Filament view revision. After idle recapture, the ACE crop on the first submitted snapshot matches the updated live root pixel-for-pixel. A tap before `refresh_hidden()` also passes. The freshness check rejects the old cached page, and the first retained-root repaint has the updated ACE crop. [First refreshed snapshot](evidence/fresh/hidden-colour-first-snapshot.png) · [First immediate-tap repaint](evidence/fresh/immediate-tap-first-repaint.png)

Plain L8 still reproduces the immediate-tap race with `verify-host.sh`. Use `KOBRA_FRESH_STACK=1 KOBRA_PANEL_REFERENCES=1` to verify the fixed stack and regenerate the scanned-page reference probes. `FILAMENT.diff` applies directly to plain L8 and stacks on the freshness delta.

## Panel phase

The host dry run exercised the same static dispatch and runner with a fake FIFO and lock, a slow-starting local HTTP fixture, substitute app processes, and simulated scanned pages. Eight interleaved blocks recorded 24 samples per navigation route and 48 per slot metric in each applicable arm/mode. The dry run also exercised the first-frame colour check and verified that cleanup restored exactly one fake deployed process before releasing its lock. Separate tests forced timeouts at HTTP readiness, PID publication, and the first framebuffer change. Each restored and released. [Dispatch log](evidence/dry-run/final/dispatch.log) · [Sample counts](evidence/dry-run/final/summary.json)

An ownerless panel lock directory blocked the first queue entry. The lead cleared it. The waiter now logs each raw FIFO response, reports each reservation refusal, and removes its own ticket after three consecutive refusals at the head. Host reservation tests confirmed that a future release timestamp allows a hold and that an ownerless lock, low memory, and an active cooldown each produce distinct messages and stop after three attempts. [Future timestamp](evidence/dry-run/reserve-future/dispatch.log) · [Ownerless lock](evidence/dry-run/reserve-ownerless/dispatch.log) · [Low memory](evidence/dry-run/reserve-low-memory/dispatch.log) · [Cooldown](evidence/dry-run/reserve-cooldown/dispatch.log)

The first hardware hold captured the baseline’s Home scanout, then stopped after the retained-root readiness timeout. L8’s Moonraker client lost its initial online state when the fixture returned 404 on WebSocket upgrade. The deployed app was verified at PID 2201 with its deployed working directory and 94,476 KiB MemAvailable after restoration. The hold ended after 46 seconds. The fixture now uses the isolated WebSocket shim, and the host dry run exercised white → blue → white through L8’s real client. [First hold](evidence/panel/dispatch.log) · [WebSocket dry run](evidence/dry-run/websocket/dispatch.log)

The scanout reader now uses the instant-nav probe’s PRIME export path for imported CMA pages when dumb-buffer mapping is unavailable. A host mapping test forced that fallback. The complete host dispatch passed with this reader staged. [Final host dispatch](evidence/dry-run/scanned-pages/dispatch.log)

A separate Home hold consumed the original Filament ticket because both used `design3d`. The waiter now passes the full ticket into the reservation and compares it before and after creating the directory. A fake-FIFO test rejected a different `design3d` timestamp with status 75 at both checkpoints. A second fake-FIFO run removed the waiter’s ticket, verified a single replacement, and completed the full dispatch. [Foreign ticket test](evidence/dry-run/foreign-ticket.log) · [Recovered ticket test](evidence/dry-run/ticket-lost/dispatch.log)

## Panel results

The completed hold took **6 min 24 s** including restoration. Both arms used L8 + FRESH-DELTA and the same isolated idle fixture with an empty Files list. The candidate added `FILAMENT.diff` and the v4 ACE pack. Eight interleaved blocks produced 24 measured entries per route and 48 selections per slot metric in each applicable arm and mode. The runner waited for a fresh destination snapshot outside each timed interval. Navigation ends at the last matching probe on the scanned-out page, covering the body and action row. Values are release-to-pixel median / p95 in milliseconds. [Raw samples](evidence/panel-final/samples.jsonl) · [Summary](evidence/panel-final/summary.json)

| Mode | Measurement | Base | Candidate |
|---|---|---:|---:|
| Snapshots on | Home → Filament | 9.5 / 100.5 | 10.2 / 19.7 |
| Snapshots on | Files → Filament | 9.8 / 30.3 | 8.3 / 18.8 |
| Snapshots on | Slot tap → ring | 44.3 / 352.4 | 21.4 / 54.3 |
| Snapshots on | Slot tap → ACE LED (pre-fix) | — | 48.9 / 289.6 |
| Snapshots off | Home → Filament | 56.9 / 298.8 | 54.6 / 150.7 |
| Snapshots off | Files → Filament | 53.5 / 119.1 | 55.9 / 98.9 |
| Snapshots off | Slot tap → ring | 45.2 / 274.2 | 21.4 / 140.3 |
| Snapshots off | Slot tap → ACE LED (pre-fix) | — | 47.0 / 163.9 |

The candidate met the **60 ms p95** tab-entry target on both routes with snapshots enabled. Both retained-root routes exceeded the target with snapshots disabled. With snapshots enabled, the selection ring reached 54.3 ms p95 and the deferred LED reached 289.6 ms p95.

After a hidden fixture colour change from `F2F2EE` to `0086D6` and recapture, the ACE crop on the first Filament page scanned out from framebuffer 76 matched the host reference byte-for-byte. [Hardware proof log](evidence/panel-final/dispatch.log#L143) · [Host reference probes and full-crop hash](evidence/fresh/candidate-probes.json)

| Mode | Base RSS, KiB | Candidate RSS, KiB | Delta, KiB |
|---|---:|---:|---:|
| Snapshots on | 33,028 | 33,222 | +194 |
| Snapshots off | 32,856 | 33,066 | +210 |

RSS is the mean of the two warmed blocks per arm and mode. MemAvailable was **75,824 KiB** before the hold, **66,848 KiB** at its lowest sampled point, and **94,176 KiB** in the final summary. The runner verified exactly one deployed `python main.py`, PID 2867, in `/useremain/home/rinkhals/apps/90-kobra-ui` before releasing the lock. [Restore log](evidence/panel-final/dispatch.log#L178)

## LED delta

Apply `FILAMENT-LED-DELTA.diff` on top of `FILAMENT.diff` and `ace_widget.LED-DELTA.diff` to the measured widget. `FILAMENT.diff` retains SHA-256 `e572b89fd6cee8c49b8bb6280a1ec9ede4923c8026193e365395eb227b8096c3`. The measured widget is saved as `ace_widget.panel-final.py` and the panel replay stages that copy. [View delta](FILAMENT-LED-DELTA.diff) · [Widget delta](ace_widget.LED-DELTA.diff) · [Measured widget](ace_widget.panel-final.py)

The host replay used `rp.touch()` bytes and L8’s `QueuedPointer`. Both edges updated `last_touch`. Pre-fix, the timer forced a ring-only refresh, composited the LED and invalidated it for the next refresh. The trace also shows `refresh_hidden()` and snapshot advance after release. Capture started at 2,004 ms idle, after both cues had flushed. Feeding the observed flush sequence through `Scanout.write()` with simulated flip completion queued a ring-only page and then a correction page after an instant-nav snapshot. That replay made two full repair copies. With the delta it queued one page containing both cues and made one full repair copy. These results establish the two-frame path. The panel logs contain no stage timestamps for the longest LED outliers, so their full delay cannot be attributed from the host replay. [Pre-fix event trace](evidence/slot-pre-fix/slot-trace.json) · [Delta event trace](evidence/slot-led-delta/slot-trace.json) · [Host KMS queue replay](evidence/slot-led-delta/host-kms-page-order.json)

Selection-only updates now composite synchronously against the presented ACE state. Active colour and occupancy updates keep their deferred timer, and the instant-nav hook rejects capture while it is pending. With FRESH-DELTA and HERO-HOOK applied, the host demonstrated **24/24** retained-view taps with both cues in the same completed LVGL frame before installing the snapshot backend. The separate snapshot-enabled trace confirmed the paired frame. There were **zero** captures while either kind of data update was pending and one capture after presentation in each case. The hidden-colour crop still matched after recapture, and the immediate-tap freshness proof still passed. Plain L8 also passed the 24 selection taps and retains its documented snapshot freshness limitation. [Hook and selection checks](evidence/slot-led-delta/candidate.json) · [Hidden-colour frame](evidence/slot-led-delta/hidden-colour-first-snapshot.png) · [Plain L8 check](evidence/slot-plain-l8/candidate.json)

ACE pixel exactness passed **600 random transitions, 16 occupancy combinations and four reference states** with zero mismatches. A loaded bay 1 ↔ bay 2 selection composite costs **0.38 / 0.48 ms median / p95** on the host. The full selection refresh costs **0.56 / 0.73 ms**. The A7 composite estimate is **about 7–10 ms**, using the roughly 19× host-to-panel median ratio from the earlier full compositor. That ratio is approximate because the earlier benchmark used different packs on host and panel and tested whole-frame updates. No post-fix panel measurement was taken. [Host compositor timings](evidence/slot-led-delta/ace.json) · [Earlier full compositor benchmark](../../filament_mock/REPORT.md)

| Host attach path | Pre-fix median / p95, ms | LED delta median / p95, ms |
|---|---:|---:|
| Home → Filament retained attach | 2.90 / 5.36 | 2.24 / 2.97 |
| Files → Filament retained attach | 2.57 / 6.48 | 2.26 / 3.43 |
| Home → Filament cached submit | 0.12 / 0.55 | 0.18 / 0.35 |
| Files → Filament cached submit | 0.10 / 0.17 | 0.19 / 0.30 |

In these 24-sample host runs, retained attach stayed under 3 ms median and cached submit stayed under 0.2 ms median. [Pre-fix timings](evidence/slot-pre-fix/candidate.json) · [Delta timings](evidence/slot-led-delta/candidate.json)

## FRESH API fold (design lead, after the LED delta)

`FILAMENT-LED-DELTA.diff` now also targets FRESH only. It replaces `presented()`'s `hasattr` branch, whose L8 fallback called the removed `RailSnapshots.hidden_changed()`, with an unconditional `view.snapshot_revision += 1`. The callback runs only when a deferred composite lands after the user has left Filament. That composite draws on a hidden root, which raises no `INVALIDATE_AREA`. The same delta also folds in two nits from the independent stack review (`scratch/review/opus-stack/REPORT.md` #14, #15):

- **#15:** `live()` skips the dryer-status `Region` rebuild while `touching()` is true, like the other live updates.
- **#14:** `filament_message()` drops its read of `mmu.gate_temperature`. No view subscribes to that field, so the read always fell through to the 170° threshold. The message now uses 170° directly.

`FILAMENT.diff` is unchanged (`e572b89f…`). The Sol-approved delta is kept as `evidence/slot-led-delta/FILAMENT-LED-DELTA.sol-approved.diff`. Plain L8 without FRESH is no longer a target for this delta.

**Re-verified on the host** (L8 + FRESH + HERO-HOOK + `FILAMENT.diff` + both LED deltas, `KOBRA_SLOT_TRACE=1`):

- 24/24 paired ring and LED flushes;
- zero captures while a colour or occupancy composite was pending, and one capture after presentation;
- no stale snapshot before the hidden refresh;
- ACE exactness on 600 random transitions, 16 occupancy states and 4 references, with zero mismatches.

Timings, median / p95: selection refresh 0.65 / 0.99 ms, retained attach 2.10 / 3.25 ms from Home and 2.26 / 3.38 ms from Files. [Re-verification](evidence/slot-led-fresh/candidate.json) · [ACE exactness](evidence/slot-led-fresh/ace.json)

Both `FILAMENT.diff` and this delta apply to instant-nav's rebased NOFLASH trees (`perf/instant-nav/rebased/hero` and `rebased/gate`), with line offsets only. The host harness itself still runs on L8 + FRESH.
