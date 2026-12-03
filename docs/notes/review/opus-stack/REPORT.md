# Kobra S1 UI stack: independent review (Opus, report only)

**Candidate:** `scratch/integ/sprint-stack/L8-kms-idle-noflash-memgate/app/`
**Baseline:** `project/app/`
**Pending deltas reviewed:**
- `perf/print-live/PATCH-NICE.diff`
- `perf/kms-tune/PATCH-INTEG.diff`
- `perf/fx60-rga/PATCH-INTEG(-DELTA).diff`
- `perf/idle/PATCH-VIEWDEADLINE-DELTA.diff`
- `perf/moonclient/PATCH-MMU-DELTA.diff`
- `perf/hotpath/PATCH-FLAG-DELTA.diff`
- `perf/instant-nav/PATCH-FRESH-DELTA.diff`, `PATCH-HERO-HOOK-DELTA.diff`
- `perf/bootscreen/PATCH-INTEG.diff`
- `design3d/integ3d/home/{hero3d.py, hero_tint.py, HOOKS.md}`
- `design3d/integ3d/fil/FILAMENT.diff`

**Method:**
- Static reading only. No ssh, no edits to the trees.
- Patches were dry-run with `git apply --check` on scratch copies of the candidate, both alone and stacked in order.
- Line numbers refer to the candidate tree unless a patch file is named.

**Severity counts:** crash 0 · wrong-behaviour 7 (one is pre-existing) · leak 1 · perf 4 · nit 3 (total 15). Five are marked PLAUSIBLE (#1, #3, #4, #5, #6).

---

## 1. Findings (most severe first)

| # | Severity | file:line | What happens | Trigger scenario | Fix |
|---|---|---|---|---|---|
| 1 | wrong-behaviour (PLAUSIBLE) | `fbdev_180.py:50-53` (flush returns early while `_paused`), together with the `lv.refr_now()` callers in `hero3d.py` (`_step`, `after_refresh`) and the `AceWidget.present_pending(flush_input=True)` added by `FILAMENT.diff` | While fx60 runs a pipelined NEON transition, `pause_flushes()` is active. Any `lv.refr_now()` makes LVGL render and call flush. The flush callback drops the pixels but still calls `flush_ready`, so LVGL treats the area as done and clears the invalidation. `resume_flushes(redraw=False)` at the end of the transition does not repaint it, so those areas show stale pixels until something else invalidates them. fx60 patched only `show_bright_frame` to skip during `pipelined_active`. | Default slide (fx60) into Home while the hero animation ticks, or into Filament while an ACE state update calls `present_pending`. | In `flush`, when `_paused`, set `self._redraw = True`, so that resume always does a full redraw. Or make every `refr_now` caller skip while `pipelined_active`, as `show_bright_frame` does. |
| 2 | wrong-behaviour / perf | `kms_display.py:464-479` (`_fill_transition` wraps any producer error in `RuntimeError`); `fbdev_180.py:153-160,143` (`service` → `_fallback`) | `RuntimeError` is one of the `DRM_ERRORS`. A bug in the NEON/RGA producer (`ValueError`, ctypes error, bad page index) is therefore treated as a DRM failure: `_fallback` closes KMS, rendering drops to fbdev (with tearing and the slow path), and KMS init is retried about 10 s later. The retry needs 67 MB available, so on a tight-memory print it can stay off. The fx60 DELTA's `backend.service()` call inside `start_neon` takes the same path via `display_failed`. | The fx60 transition producer raises once, e.g. the snapshot pixels are freed or resized, or `ui_transition.so` is missing or stale. | Raise a separate `TransitionError` (not in `DRM_ERRORS`). On that error, call `_end_transition()`, present the incoming snapshot or `redraw`, and keep KMS. |
| 3 | wrong-behaviour, safety-adjacent (PLAUSIBLE) | fx60 `PATCH-INTEG.diff` (default `KOBRA_TRANSITION` changed from cut to `slide`); `main.py:1051` `guard()` | The LVGL screen and its hit tree switch to the destination view immediately, but for about 290 ms the panel still shows the outgoing content sliding out. A tap during the slide lands on whatever destination widget is under the finger, and that widget is not visible yet. On Controls, the single-tap commands include temperature presets and bumps (heat), Home-all (G28), jog, and Motors-off. `guard()` does not consider `pipelined_active`. | Double-tap rail navigation: tap Controls, then quickly tap where a Home or Files card was. The second tap hits a heat preset or a G28 button. | Drop presses that begin while `pipelined_active`, e.g. in `guard(for_press=True)` or in the queued pointer. Or keep `cut` as the default until that is done. |
| 4 | wrong-behaviour, policy (PLAUSIBLE) | `PATCH-NICE.diff` → `ui_priority.py` mode selection ('idle' = standby/complete/cancelled/error → nice 0) | In 'idle', the UI main thread and the LVGL TIDs run at nice 0, the same as gklib/klippy. `print_stats.state` stays `standby` during preheat, G28, jog, `MMU_LOAD`/unload, bed-mesh, and the window between `act('start')` and the state change. During those, Klipper does real-time work while the UI competes at equal priority. This does not lower gklib, but it removes the margin that UI_NICE=10 gave. | User taps Home-all or Preheat from Controls, then scrolls Files with thumbnails decoding, while Klipper is homing in standby. | Use 'active' (base 10) whenever `moon.busy`, a start is pending, any heater target is > 0, toolhead `homed_axes` is changing, or an MMU or filament action is in flight. Keep nice 0 only for a truly quiescent printer. |
| 5 | wrong-behaviour (PLAUSIBLE) | `main.py:921-940` (`startup_frame`; `os.setpriority(PRIO_PROCESS, 0, …)` at `:935`); `kobra-ui.sh` (`KOBRA_RESTORE_NICE` set only when `UI_NICE_START < UI_NICE`) | On Linux, `setpriority(PRIO_PROCESS, 0)` changes only the calling thread. Native LVGL draw threads (and any thread created before `startup_frame`) keep the boost value `UI_NICE_START` for the life of the process, including during prints. This applies whenever the boosted start is used without NICE. NICE would repair it, but its hunks do not apply (see hazards). | Boot with `UI_NICE_START=0`, then start a print. LVGL worker TIDs still run at nice 0. | Confirm: `ls /proc/$(pidof python3)/task` and `cat …/task/*/stat` field 19 while printing. Fix: iterate `/proc/self/task` and renice every TID except the self-lowered Moon/thumb workers, or create native threads only after the restore. |
| 6 | wrong-behaviour (PLAUSIBLE) | `perf/bootscreen/PATCH-INTEG.diff` → `boot_handoff.py` `BootReveal.reveal()` | `reveal()` returns `False` without calling `cancel()` on its early exits (`hero.image is None`, or the hero parent is not the root). `boot_reveal.desc` stays set. `capture_idle_snapshot` (`main.py:1547`) gates on it, so instant-nav never captures again (every rail change becomes a cold build), and `hero.boot_frozen` stays True, so the hero is frozen until restart. | Home builds without a hero image (missing asset, low memory, or hero3d failing to load), or the layout reparents the hero. | Call `self.cancel()`, which clears `desc` and unfreezes the hero, on every `False` path. Alternatively, wrap the reveal in `try/finally`. |
| 7 | wrong-behaviour, pre-existing (low probability) | `main.py:1796-1822` `keep_stock_paused` (`os.kill(pid, 19)` at `:1819`) | The cached `k3_pid` is SIGSTOPped after checking only `/proc/<pid>/stat` state. `comm` is not re-read. If K3SysUi exits and its PID is reused, the UI SIGSTOPs an unrelated process. That could be klippy/gklib or Moonraker, which would freeze the printer mid-move. The same code exists in the baseline (~line 863). | K3SysUi crashes or is restarted by the stock supervisor, and PID wrap hands the PID to another daemon. On a long uptime with many short-lived processes this is rare but possible. | Re-read `/proc/<pid>/comm` (and ideally the start time from `stat` field 22) right before `os.kill`. If it does not match, drop `k3_pid`. |
| 8 | leak (minor) | `design3d/integ3d/home/hero3d.py` `detach()` → `_stop_worker` | The tint subprocess (`nice -n 19 hero_tint.py`) is `terminate()`d but never `wait()`ed or `poll()`ed, so every Home teardown can leave a zombie. Separately, `BootReveal` (bootscreen) uses raw `add_event_cb` and `obj.delete()`, bypassing the `widget_event`/`delete_widgets` registry. Its callbacks are therefore not unregistered through the usual path (a cffi handle can outlive the object). | Repeated Home destroy/rebuild, e.g. a memory-pressure retained-screen drop or a theme change, while a tint job runs. | After `terminate()`, call `wait(timeout=0.2)` and then `kill()`+`wait()`, or reap later from `tick`. Route the BootReveal callbacks through `widget_event`. |
| 9 | perf | `PATCH-FRESH-DELTA.diff` (`snapshot_stamp` includes the wall-clock minute; `refresh_hidden` now also runs `refresh_labels`) | Every minute, all 5 rail snapshots become stale at once. Recapture is spread over about 5 idle ticks (each ≤5 s), so for most of each minute at least one tab is stale and navigating to it is a cold render. Hidden tabs also run full label refreshes, which adds idle CPU on the single A7. | Leave the UI idle on any view: one capture per tick, continuously, around the clock. | Leave the minute out of the stamp for tabs that do not show a clock, or patch the clock label after `present_snapshot` instead of recapturing. Rate-limit `refresh_labels` on hidden tabs. |
| 10 | perf | `thumb_cache.py:483-495` (`FilesThumbnailWindow._run`) vs `:394-398` (`request`) | The worker checks `self._window is window`, then writes `_retry_at = now + delay`. If the UI thread calls `request()` with a new window between that check and the write, the UI's `_retry_at = 0.0` is overwritten. Thumbnails for the new window then wait for `delay`, the 5 s memory check, or the next K3 tick. The GIL can switch threads between those bytecodes. | Fast scroll or page change in Files while the worker is finishing the previous window. | Under a small lock, do the identity check and the write together. Or have the UI keep a generation counter, and have the worker write `_retry_at` only if the generation is unchanged. |
| 11 | perf | `thumb_cache.py:350` and `_check_memory` (MEMGATE 40/32/24 MB thresholds) | The gates have no hysteresis. With MemAvailable near 40 MB (typical mid-print with Moonraker active), `allow_read_ahead` flips on almost every check. Each flip changes persist/read-ahead behaviour, triggers `parts_changed`, and starts metadata prefetch again. | Print running with about 38–42 MB available while on the Files tab. | Use separate enter and leave thresholds, e.g. admit at ≥44 MB and revoke at <40 MB. |
| 12 | perf | `hero_tint.py` / `hero3d.py` (60 MB floor) vs `kms_display.py:289-316` (67 MB) and the thumbnail prewarm floor (72 MB) | The tint worker will run with 60–67 MB available. A long tint run therefore holds memory at the point where KMS re-init (after a `_fallback`) and thumbnail prewarm refuse to start, which compounds finding #2. | KMS fallback during a tint job with ~65 MB available. | Raise the tint floor to at least 72 MB, or pause the tint while `pipeline` is on fbdev fallback or a KMS retry is pending. |
| 13 | nit | `main.py:3290` (`self.render()` in the `run` loop) | The call is outside any `try`. A non-DRM exception from the pre-`try` section of `show_view`/`set_view`, `snapshots.candidate()` or `snapshots.start()` exits the app. The supervisor restarts it, but you get a black-screen gap and lose state. | A snapshot entry left half-built after `sync_backend` clears entries during a backend change. | Wrap the call in `try/except Exception`: log the error, `self.snapshots.drop_all()`, and fall back to a cold render. |
| 14 | nit | `FILAMENT.diff` (`filament_message` reads `mmu.gate_temperature`) | The field is not in the subscription (`COMMON_FIELDS['mmu']` from MMU-DELTA does not include it), so the value is always the default. Harmless. | — | Add the field to the subscription or remove the read. |
| 15 | nit | `FILAMENT.diff` (`dryer_status` Region updates on the `upd` path) | Live dryer updates rebuild Region widgets even while the user is touching. Other views defer this with `touching()`. This can cause a scroll or press glitch. | Dragging on the Filament view while the dryer timer ticks. | Gate the Region rebuild on `not self.touching()`, as the other live updates do. |

### Notes on uncertain items (what would confirm)
- **#1:** Run fx60 with `KOBRA_TRANSITION=slide`, slide into Home with hero3d active, and screenshot after the transition. A stale hero rectangle, or a stale region on the ACE panel, confirms it. Alternatively, log `area` in `flush` while `_paused`.
- **#3:** Add a log line in the button callbacks when `pipelined_active` is true, then double-tap through the rail.
- **#4:** `cat /proc/<pid>/task/*/stat` during a G28 from Controls, with NICE applied.
- **#5:** See the confirm step in the table.
- **#6:** Start with the hero asset missing, then check `app.boot_reveal.desc` and whether `capture_idle_snapshot` runs (instant-nav trace).

---

## 2. Stack-order hazards

1. **kms-tune `PATCH-INTEG` and hotpath `PATCH-FLAG-DELTA` are already in the candidate.** `git apply -R --check` succeeds for kms-tune. Re-applying either one will fail or duplicate hunks, so drop both from the apply list.
2. **NICE does not apply to the candidate.**
   - `main.py` hunk #2 (~782) fails because NOFLASH changed the `Moon(...)` constructor context.
   - Hunk #4 (~902) fails because the boot wait loop now waits on `online`, not `booting`.
   - NICE needs a rebase onto NOFLASH. NICE and bootscreen both edit `startup_frame`'s restore-priority lines (`main.py:933-935`), so whichever lands second must be re-merged by hand.
3. **FRESH does not apply.**
   - `main.py:~1850` (topbar `u()`) fails because NOFLASH's `None`-temperature branch changed the context.
   - After fx60, FRESH also fails at `instant_nav.py` hunks #9 and #10 (`start` trace line and `activate`).
   - Either apply FRESH before fx60 and rebase it on NOFLASH, or rebase it onto fx60.
4. **HERO-HOOK depends on FRESH** (`snapshot_busy`/`snapshot_key` use FRESH's revision machinery). It cannot be applied without FRESH.
5. **bootscreen fails and conflicts semantically with NOFLASH.**
   - Textual: it fails at `main.py:~1313` (`desired_view`) and `app.sh:49` (`kill_app` changed). On the full stack its import hunks also fail.
   - Semantic: NOFLASH shows Home when offline at boot, so the bootscreen bridge condition `screen.key == VIEWS['offline']` never fires. When it is re-merged, the `BOOT_VIEW` check must come **before** the NOFLASH Home branch in `desired_view`.
   - bootscreen also removes `finish_boot_player`. Check that nothing in NOFLASH still calls it.
6. **`HOOKS.md` (design3d home) is stale against FRESH.** Sections 4 and 5 tell the porter to call `snapshots.hidden_changed(...)` and read `entry.damage`. FRESH removes both, so following the doc on a FRESH stack gives `AttributeError` in the hero hook. FILAMENT guards this with `hasattr` and so silently becomes a no-op; it should use `snapshot_revision` bumps instead.
7. **fx60 silently changes user-visible behaviour.**
   - The default rail effect changes from cut to `slide`, which enables #1 and #3.
   - It needs `artifacts/ui_transition.so` deployed. Without it, check that the fallback is a cut and not the `_fallback` path from #2.
8. **fx60 interacts with every `lv.refr_now` caller** (hero3d, FILAMENT `present_pending`) — see #1. Apply fx60 last, or add the `_paused → _redraw` fix in the same layer.
9. **MMU-DELTA** adds `mmu` fields to every view's subscription. That means a bit more websocket traffic and JSON parsing on the A7. Harmless, but it is not scoped to the Filament view.
10. **VIEWDEADLINE and MMU** apply cleanly in either order. **FILAMENT** applies with offset 39. No conflicts were found among these three.

**Suggested order:** candidate → VIEWDEADLINE → MMU → FRESH (rebased on NOFLASH) → HERO-HOOK → hero3d/FILAMENT (updated to use the FRESH API) → NICE (rebased) → bootscreen (rebased, `BOOT_VIEW` before NOFLASH) → fx60 (with fixes #1 and #2, default cut until #3 is fixed).

---

## 3. Safety check

**Printer commands only from explicit user UI actions — PASS**

Every motion, heat, print, cancel, G-code and delete path starts in a button tap or hold callback. Destructive actions use hold-to-confirm:

| Action | Input |
|---|---|
| Cancel (`print_stop`) | hold |
| Delete (`draw_actions`) | hold |
| Start print with a plan mismatch (`start_submit`) | hold |
| Reboot / Anycubic screen | hold |
| Pause / resume | single tap |
| Temperature presets and bump (`main.py:2755`, `:2801`) | single tap |
| G28, M84, jog (`:2833-2848`) | single tap |
| Load / unload | single tap |
| Dryer | single tap |
| Light | single tap |
| Firmware restart (`:3269`) | single tap |
| Speed (in a modal) | single tap |

- `guard()` (`main.py:1051`) blocks taps while dimmed or offline, and holds check `guard()` again when they complete.
- No background, timer, or Moon thread sends commands. Moon worker threads only issue GETs and websocket subscriptions. hero3d, hero_tint, thumb workers, instant-nav and bootscreen send nothing to the printer.
- **Caveat:** finding #3 is not a background command, but it can turn a navigation tap into an unseen single-tap heat or home command during the default fx60 slide.

**Nothing lowers gklib's priority or renices non-UI threads — PASS, with notes**

- NICE `ui_priority.py` reads only `/proc/self/task` TIDs and checks each TID's start time before renicing. It never touches other PIDs.
- Moon and thumbnail workers lower *themselves* to nice 19. The tint worker is started with `nice -n 19`.
- `kms-tunables.sh` writes global sysctls, but it is opt-in and off by default.
- **Note:** NICE raises the UI to nice 0, the same as klippy, in 'idle' mode, including standby states where Klipper is busy (#4). gklib is not lowered, but it is no longer favoured.
- **Exception (pre-existing):** `keep_stock_paused` can SIGSTOP a reused PID (#7). It does not renice, but it could stop a non-UI process, including klippy, in the rare PID-reuse case. Fix it before shipping.
