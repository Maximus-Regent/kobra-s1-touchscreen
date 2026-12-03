# Review: `render` track (retained screens)

Reviewer: independent Opus review, report-only. Inputs: `perf/render/PATCH.diff`, `main.py`, `REPORT.md`, tools and results, `perf/baseline/main.py`, `moon.py`, the bench runner, and the motion and pipeline patches.

## Verdict: merge after fixes

The retained-screen design is sound. I found **no stale data** in 30 scripted state transitions on the headless host renderer (exact panel LVGL build). Every scenario that changes data while a root is hidden or a dialog is open updated correctly, including:

- gate colour, material and status
- slot picker and Tune open during data changes
- metadata arriving, and a file vanishing on Start
- print, pause, resume, complete and cancel, then a second print reusing the print root
- error, firmware startup and connection loss

Screens are **pixel-identical to baseline** in 18 of 24 compared states. The differences are intended or come from timing, with one exception: the Start hint gap (finding 8).

The patch also **fixes a real baseline leak**: about 122 LVGL callback wrappers per rail circuit.

Fix three regressions before merging. None is a staleness bug.

1. Waking from dim is slower. In one failure mode the screen can stay dim forever with all touches swallowed.
2. One failing live label replaces the whole print screen, Pause and Stop included, with the fallback page.
3. The slot picker keeps a stale selection outline.

Merging with motion is the hard part. On top of render, 19 of 28 motion hunks reject, and several assumptions conflict. A plan is in the merge-readiness section.

---

## Findings (ranked)

### 1. HIGH: wake regression. The backlight waits for finger-up, and a tick exception can lock the panel dim and deaf

**Where:** `_down`, `_up`, `guard`, `after_touch` and the end of `update_screen` (`main.py` ~674–725, ~987–992).

The baseline called `self.wake()` on touch-down. Render now only sets `wake_pending`. The backlight comes up only after three things happen:

1. the finger lifts,
2. `async_call(after_touch)` runs the whole `tick()`,
3. `lv.refr_now()` finishes.

While `wake_pending` is set, `guard()` returns `True`.

**Evidence (host, `host/s2.txt`):**
- With render, the backlight log during a 0.5 s wake press is `[]` and the screen is still dimmed. After release it is `[255]`. With baseline it is `[255]` during the press.
- **Failure scenario:** any exception raised in `update_screen` before its last block skips `self.wake()`. Possible sources are `toast_tick`, `keep_stock_paused`, `render(want)` → `view_failed` → `scr_fallback`, and `desired_view()`/`mode()`. `wake_pending` then stays `True` forever.
  - I reproduced this by making `toast_tick` raise. The result was `dimmed=True` and `guard()=True` after the wake tap and after a second tap, with no navigation.
  - The panel stays at backlight 70 and ignores every touch until the process restarts.
  - The baseline in the same scenario woke on the first tap, and the second tap navigated.

The stated reason was to flush the latest complete frame before brightening. That reason does not hold: ticks keep running while the screen is dimmed, so the dim screen already shows current content.

**Fix (Codex):**
- In `_down`: `if self.dimmed: self.swallow = True; self.wake()`, as in the baseline. Delete `wake_pending` from `__init__`, `_down`, `_up`, `guard`, `after_touch` and `update_screen`.
- For the attention wake in `update_screen`, call `self.wake()` directly.
- If the lead wants present-before-brightening, pipeline already has it: its `wake()` sets `_wake_pending` and its run loop does `refr_now` + `backlight(255)`. That runs about 1 ms after the down event, not after release. Let pipeline own it.
- If any deferred wake survives the merge, wrap it as `try: self.tick() finally: if self.dimmed: self.wake()`, and time-bound the guard: `self.wake_pending and now - self.wake_t < 1.0`.

### 2. HIGH: one bad live label replaces the whole screen with the fallback, Pause and Stop included

**Where:** `refresh_labels()` (no per-callback protection) is called inside the `try` in `update_screen`. On an exception it calls `view_failed(...)`. In the baseline, each upd callback ran as `safe(f)()`, so a failure was only logged.

**Evidence (host, `s2.txt` part c):**
- While printing, I made `app.time_left` raise, which the print `live()` callback uses.
- Render switched to "This screen hit a problem" with Home and Restart only (`evidence-label-error-fallback.png`). It rebuilt the print root every 3 s while the fault persisted. Pause and Stop were unreachable for the whole fault.
- The baseline kept the print screen and only logged the error.

**Fix:**
- Make `refresh_labels` loop `for f in self.upd: try: f() except Exception: log.exception(...)`. Rate-limit the log per callback.
- Leave `view_failed` only on the structural path (`refresh_parts` / `scr_*` build).
- Remove the `if finger` special case in `update_screen`'s `except`, because labels can no longer raise there.

### 3. MEDIUM: the slot picker's selection outline goes stale when gates change while it is open

**Where:** `pick_slot.draw_choices` outlines `i == row['g']`. That `row` was captured when the dialog opened. `refresh()` redraws the choices for new gates but keeps the old `row['g']`.

**Evidence:** `evidence-picker-stale.png`.
- With the picker open for "White PLA" on slot 2, slot 2 becomes empty. The dialog then outlines the empty slot 2 as the current choice.
- Behind the dialog, the Start screen has already re-planned White PLA to slot 4.
- The dialog and the screen disagree. The baseline did not update the dialog at all; render half-updates it.

**Fix:**
- In `refresh()`, recompute the current row:
  - `m = self.meta(path)`
  - `rows = self.plan(path, m) if m is not None else []`
  - `cur = next((r for r in rows if r['t'] == row['t']), None)`
- If `path != self.start_file`, `m is None`, or `cur is None`, call `self.close_overlay()` and return `True`.
- Otherwise key the region on `(gates, cur['g'])` and pass `cur['g']` to `draw_choices` for the outline.
- Also update the title (`color_name(row['color'])`) from `cur`.

### 4. MEDIUM: merging with motion needs a hand merge and conflicts in six places

`patch -p1` on a copy of the baseline gave these results:

| Order | Render | Pipeline | Motion |
|---|---|---|---|
| render → motion → pipeline | 0 rejects | 3 of 8 hunks rejected (first two import/constant hunks, plus `__init__`) | 16 of 28 hunks rejected |
| render → pipeline → motion | 0 rejects | 0 rejects | 19 of 28 hunks rejected |

**Recommended order: render → pipeline → motion**, with motion ported by hand onto the retained structure. The semantic conflicts are below.

1. **`open_overlay`**
   - Motion changes the signature to `open_overlay(x, y, w, h)` and returns `(pnl, close)`. It sets `self.overlay = time.monotonic()`, a float, and closes with `ov.delete_async()`.
   - Render uses `self.overlay` as the **widget**, together with `close_overlay()`, `delete_widgets()` and `overlay_update`.
   - A naive merge will call `delete_widgets(<float>)` and crash.
   - Keep render's object semantics and motion's panel/scrim visuals. Close with `close_overlay()`, which may add `HIDDEN` first.
2. **Deletion paths.** Motion's `hide_toast()` and overlay close use `delete_async()`. That bypasses `delete_widgets()`, so `lv._objects` entries and per-widget `_callbacks` leak again. That is exactly the leak render fixed. Every delete or clean must go through `delete_widgets` (hide first if a frame must not show it).
3. **Event registration.**
   - Motion's `hold()` registers per-widget closures with `o.add_event_cb(...)`: `down`, `up` and `complete`. These land in the class-wide `lv.obj._callbacks` registry and are never freed, which is the leak again.
   - Register closures through render's `widget_event()`. Module-level functions (`_tap_down`, `_tap_up`, `_tap_click`, `_tap_delete`) are safe.
   - Take motion's `hold()` body, which uses Motion tracks instead of a per-widget LVGL timer, and keep render's guard-on-down (`if GUARD[0](): return`).
4. **Progress bar.** Motion's `bar()` returns an animated setter `move_bar(pct)`. Render's `bar()` returns `(fill, marker)` and updates them in `live()`. Port motion's animation onto render's retained `fill`/`marker`. Do not rebuild the bar.
5. **Deferral under a finger.** There are now two mechanisms: motion's `contact_active()` with `render_queued`, and render's `touching()` with `render_pending` and `async_call(after_touch)`. Keep one. Motion's `contact_active()` is the better contact model because it handles swipe slop. Fold it into render's `touching()`, and keep render's async retry so a deferred `render()` runs right after release, not on the next 400 ms tick.
6. **Motion cues assume a rebuild per navigation.**
   - `rail()` starts `MOTION.enter_cue(glyph, TAB_IN)` at build time. With retained roots it plays only on the first visit to each tab. Move the cue to `show_view()` at activation, when `screen is not previous`. The motion REPORT anticipates this ("cached screens can attach the same cue at activation").
   - Motion's Files swipe wraps tiles in a clickable `grid` container. Render's tiles are separate `Region`s on the root. Build render's six tile regions inside one `grid` box so motion can translate it.
   - Render changes resting fills in place: Controls subtab `bg` S/S3 and the Filament tile outline. Do this through motion's `set_fill()`, otherwise press-out animations fade toward a stale `_base_fill`.

**Pipeline:** its hunks apply cleanly after render, but there is one semantic overlap: **two wake mechanisms**. Render has `wake_pending` → `refr_now` → `wake()`. Pipeline has `wake()` → `_wake_pending` → run loop → `refr_now` + `backlight`. Merged as-is, a wake does two `refr_now` passes and the backlight still waits for release. Resolve with finding 1: render calls `wake()` on touch-down and pipeline owns present-then-brighten. Pipeline's thumbnail cache counts users per image and releases them on `DELETE`. It works with retained roots because render deletes through LVGL, so `DELETE` fires. With up to six cached roots, the pinned thumbnail set stays well under its 2 MiB budget (Home ≈ 0.4 MB, one Files page ≈ 0.33 MB).

### 5. MEDIUM (perf): hidden roots update only when shown, and first visits pay the full build, both on the tap critical path

`show_view()` runs `refresh_parts()` on the incoming root before `screen_load`. Any structural change that happened while the tab was hidden is rebuilt during the tab switch. For example, metadata may finish for six Files tiles after warm-up, or a gate may change for the Filament strip. Roots are also built lazily. In my slot the cold first visit costs 177 ms median [1.3–405] release → framebuffer, against about 140 ms warm. Render's own REPORT shows the same pattern.

**Fix:**
- Add `refresh_hidden()`, called from `update_screen` when `not finger` and nothing is pending. For at most one cached non-current root per tick whose `last_parts` inputs changed: `use_view(screen); self._state = …; refresh_parts(); use_view(current)`. On exception, `self.screens.pop(key)` so it is rebuilt on show.
- Prebuild the five browse roots in idle ticks after startup, one per tick, only when no touch happened in the last 2 s. Peak RSS with all roots built was 26.3 MB on the panel in render's fixture run, against 25.8 MB in the rail workload.

### 6. LOW–MEDIUM (perf): Files paging still deletes and recreates six whole cards

Each page turn rebuilds all six `Region`s, each with a thumbnail, labels and footer, about 54 ms render CPU per page in render's paired run. The tile structure is identical on every page.

**Fix:** keep six persistent tiles. On a page change, update only:
- a thumbnail sub-region keyed by `(path, m.get('thumb_small'))`
- the name label via `setx`
- the footer region (already keyed)
- the tap target path, stored on the tile

This also gives motion's swipe a stable `grid` to animate.

### 7. LOW: the 3-second fallback retry disables the supervisor-restart escape hatch and redraws every 3 s

`view_failed` sets `retry_at = now + 3`, and `update_screen` keeps retrying. At that cadence there can be at most 20 failures in a 60 s window, so `len(self.fails) > 20` never trips. A permanently broken view never gets the supervisor restart that the baseline would give. Each retry also builds and deletes a root, causing a full-screen redraw every 3 s.

**Fix:**
- Track consecutive failures per view.
- After three in a row, stop auto-retrying that view. Leave the fallback, and retry only on explicit navigation or when `desired_view()` changes.
- Or call `os._exit(1)` after N consecutive failures so `kobra-ui.sh` restarts the app.

### 8. LOW (design deviation): the Start hint is pinned at the four-row position

`start_hint` uses `yy = 134` (absolute y ≈ 324) to reserve four slot rows. For the common one- or two-row file this leaves an empty band of about 90 px between the rows and "Tap a row to use a different slot." Compare render (top) with baseline (bottom) in `evidence-start-hint-gap.png`.

The hint only appears once rows exist, so placing it under the actual rows does not cause a layout jump. Restore `yy = ((min(len(rows), 4) + 1) // 2) * 66 + 2` (relative to the hint region) or get design sign-off. The visual-system owner is the design lead.

### 9. INFO (pre-existing, `moon.py`, not render): a thumbnail stays broken after a file disappears and returns

`refresh_files` calls `_prune_cache` and deletes the cached thumbnail PNGs of a file that is temporarily missing. When the file returns, `meta()` still sees fresh cached metadata (`_mod` unchanged), so it never re-extracts. LVGL then logs `image_decoder_get_info: File open failed` forever, and the tile shows an empty frame. I reproduced this on the host while testing "Start file disappears".

**Fix:** in `meta()`, treat metadata as stale when `m.get('thumb')` no longer exists on disk.

### Checked and OK (no action)

- **Never rebuild under a finger.** Structural refresh, overlay refresh, toast replacement, view changes and explicit `render()` all defer while `touching()`. A deferred render runs right after release (`async_call`), with a median 22 ms release → expected render in my slot (21 ms in render's own run).
- **Hold actions while the finger is down.** Stop, Delete and Start-anyway set state and defer the rebuild until lift. The per-hold timer is deleted on `DELETE`, and its trampoline outlives deletion via `_retired_widgets`.
- **Overlays persist across in-place refreshes.** All structural changes happen inside `Region`s created before the overlay, so the overlay stays on top. Tune follows a speed change underneath, where the baseline stayed stale (host L104).
- **Data sources in the `refresh_if_changed` skip check.** The check covers status-object identity, `frame_pending`, `files_ver`, `meta_ver`, `net`, and the three `busy` tags. Everything else the parts read is either handled by an explicit `render()` or is a live label:
  - explicit `render()`: `sort`, `files_page`, `sel_slot`, `ctl_tab`, `overrides`, `dry_started`, light
  - live labels: temperatures, clock, dryer text
- **Pending expiry and failure.** These change `frame_pending`. Offline is exempt because of its timeout.
- **Disabled buttons.** `kind='dim'` returns before `tap()`, so a `cb` passed to a dim button is inert.
- **Retained-widget lifetime.** `widget_event()`, `delete_widgets()` and `_retired_widgets` are correct for this binding. `get_child()` returns the registered wrapper, `async_call` on a bound method reuses one registry entry, and the one shared `lv.async_call(release_widget_refs)` is deduplicated.

---

## Performance: back-to-back re-measurement

All runs used the shared bench runner under my own track name (`review-render`; candidate = byte-identical copy of `perf/render/main.py` in `perf/review-render/`). Settings were stock fbdev driver, `--warm-cache` and 60 Hz sampling, with arms A (baseline) and B (render) in one lock hold.

**Both of my slots were cut short by the shared 60 MiB `MemAvailable` floor:**
- `ab1`: during arm A
- `ab2`: during arm B, after two of three rounds

The guard stopped the run both times and restored exactly one deployed app (PIDs 1498 and 4005). The printer idled at about 68–72 MB available with the deployed app running, so the two arms plus the sampler sat at the floor. The numbers below are therefore thin. Treat them as corroboration of render's own `results/render-ab`, not as a replacement.

**Tab switch (`ab2`, tabs, warm rail taps, release → first framebuffer change):**

| Arm | Matched taps | `App.render()` ms, median [range] | Release → FB ms, median [range] |
|---|---:|---:|---:|
| A baseline | 6 | 116.9 [68.7–498.2] | 184.5 [100.6–743.5] |
| B render | 4 | 2.1 [1.2–15.8] | 140.3 [37.4–519.3] |
| Home, paired | 1 | 498.2 → 1.2 | 743.5 → 175.7 |

Cold first visits in B: 177 ms render-path median, 476 ms to framebuffer.

App RSS on the rail was 25,762 KiB (A) and 25,800 KiB (B), with peaks of 26,000 and 25,876 KiB.

**Files paging:** I could not measure it again. My third slot, `ab3` with `--only files`, was refused at the runner's 70 MiB preflight (65,900 KiB available). The runner did not stop the deployed app (PID 352) or take the panel.

The only paired Files numbers are therefore render's `results/render-ab`:
- **Page-turn render CPU:** 73.0 → 53.7 ms.
- **Release → first framebuffer change:** 274 → 467 ms, from too few samples to conclude anything.

The structural reason paging is not faster is finding 6: all six cards are still rebuilt on every page turn. The wall-time variance follows the stall pattern described below.

### Why Home/Files looked slower in render's run, and where the remaining ~150–200 ms goes

Render's paired table showed Home at 304 → 782 ms. The cause is **not more work**. Per-frame records from `perf.csv` for full 800×480 frames (`render-ab` and my `ab2`):

| | Main-thread CPU per full frame | Wall time of the same frame |
|---|---:|---:|
| Home, baseline | 11.1–13.2 ms | 73–2603 ms |
| Home, render | 11.0–12.8 ms | 119–980 ms |
| Files, both | 13–17 ms | 72–2188 ms |

The flush is a fixed C rotate-plus-copy of 1.5 MB. It normally takes 6–9 ms, yet individual flushes took 93–455 ms.

So the frame does about 12–15 ms of work and **sits descheduled for the rest**. Render's B arm happened to hit more stalls on Home: three of eight frames were over 700 ms, against one of nine in A. The likely culprits, in order:

1. **The app's own Python background threads.**
   - `nav('files')` always sends `refresh`, which runs `refresh_files` (HTTP, `os.walk` and `os.stat`) and the history fetch.
   - `meta()` queues 3MF/thumbnail extraction. The runner's cache count grew 24 → 36 during arm A's measured phases, so extraction overlapped the measurements.
   - All of this competes for the one core and the GIL. Every Python callback in the frame path needs the GIL back: the bench hooks, motion's tracks, and pipeline's Python flush.
2. **The UI at nice +10** (from `kobra-ui.sh`) against Moonraker, `gklib` (nice −5) and the sampler.
3. **Memory pressure at the 60–70 MB floor** may cause reclaim or major-fault stalls. I could not measure `majflt` in these slots.

**Where the median ~140–200 ms goes:**
- **0–33 ms:** waiting for the next LVGL refresh period (33 ms default), plus the run loop's 10–50 ms sleep.
- **~22 ms:** the deferred `render()` after release (async retry). The view swap itself takes about 1–2 ms.
- **12–17 ms:** main-thread CPU to draw the full frame.
- **6–9 ms:** the full-frame rotated flush.
- **Everything else:** scheduling and GIL waits caused by the items above. This is the variable bulk.

There is no image-decode term in the CPU numbers, and no lazy build on warm taps.

**What removes it:**
- **Pipeline's 16/8 ms timers and handler-deadline loop** remove most of the idle wait. Its fused rotate-copy flush and display-size thumbnail cache matter too: pipeline measured full-frame refresh at 157–325 ms → 27–36 ms in its paired run.
- **Keep background work off the interaction path.** Skip `refresh` on `nav('files')` if the last one was under about 10 s ago, or defer it until after the next `REFR_READY`. Pause the metadata queue while `touching()` or within 300 ms of a navigation. Lower background thread priority with `os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)` at the top of each `moon` worker thread.
- **Prebuild and idle-refresh** hidden roots (finding 5).
- **Optional, smaller gain:** one shared browse chrome (rail and top bar built once) with per-tab content containers toggled `HIDDEN`. A tab switch then invalidates about 70 % of the screen instead of a full `screen_load`, and you keep one clock and temperature label set instead of six.

## Memory (long session)

**Host, exact LVGL build** (`host/s3.txt`): 24 circuits. Each circuit visited Filament, Files, paged three times, opened Start and opened and closed the slot picker, then visited Controls, Settings and Home. That is 264 taps.

| Circuit | Render: wrappers / class-callback entries / RSS KiB | Baseline: wrappers / callbacks / RSS KiB |
|---:|---|---|
| 4 | 450 / 2 / 39,344 | 1,256 / 551 / 40,652 |
| 8 | 450 / 2 / 40,376 | 1,704 / 1,039 / 41,208 |
| 16 | 450 / 2 / 40,404 | 2,295 / 2,015 / 42,316 |
| 24 | 450 / 2 / 40,412 | 2,673 / 2,991 / 43,380 |

- **Render:** flat after the first visits (+36 KiB over the last 16 circuits).
- **Baseline:** leaks about 122 callback entries and about 136 KiB (x86) per circuit through the class-wide registry. Render fixes this.
- **Render's own panel run:** stable at 6 roots and 389 objects over three circuits, and Home RSS of 25,864 KiB on every circuit.
- **My panel slot:** rail RSS of 25.8 MB in both arms.

I found no timer or `upd` accumulation:
- Each root owns its `upd`/`parts` lists, built once.
- Hold timers are deleted with their widget.
- The only global timer is the tick timer.

**Merge risk:** motion's `delete_async` and per-widget closures in `add_event_cb` would reintroduce the leak (finding 4, items 2 and 3).

## Artifacts (all under `scratch/review/render/`)

- **Host harness:** `host/proxy.py` (port 7299), `host/sim2.py` and `host/run2.sh` are isolated from other host users. Test copies under `host/app-*` log to `/tmp/review-render/`.
- **Scripts:** `s1.txt` (staleness walk), `s2.txt` (wake and failure probes), `s3.txt` (memory circuits) and `s4.txt` (disabled buttons). Outputs are in `host/out-*`, and `cmp2.py` does the pixel comparison.
- **Evidence:** `evidence-*.png`.
- **Panel results:** `scratch/perf/review-render/results/ab{1,2,3}/`, holding a staging copy only. Logs are `ab*.log`.
- **Panel safety:** after `ab3`, I checked exactly one `python main.py` (PID 352, cwd = deployed dir), no `review-render` lock, and no `/tmp` or `/useremain/tmp` leftovers. All panel sessions used the bench runner's guards. Only reads went to :7125. Each slot ended with a verified single deployed app and released the lock.
