# Kobra S1 UI stack: independent review, round 2 (Opus, report only)

**Frozen layers reviewed**
- `scratch/integ/stack/L11-r5-waiting/app`, newest, reviewed in full. Diffed against the base `scratch/integ/sprint-stack/L8-scaler2-final-boot/app`.
- `L9-design-r5-port`, diffed against the base.
- `L10-filament-r5`, diffed against L9.
- `L11`, diffed against L10.

**Pending layers reviewed against L11**
- `perf/files-fast/PATCH-FLASHGATE-DELTA.diff`.
- `design/PATCH-R5.1-DELTA.diff`.
- fx60 final set, read from the L11 rebase at `perf/fx60-rga/.build/through-l11-work/new3`. It contains `PATCH-INTEG`, `-DELTA` and `-FIXES-DELTA`, plus the first-submit watchdog.
- `perf/memory/PATCH-BUDGET-L11(-FX).diff` and `BUDGET.md`.
- `design3d/integ3d/home/{hero3d.py, hero_tint.py, hero_tint_worker.c}`.
- `design3d/integ3d/fil/*`.
- `perf/bootscreen/*`.
- `perf/print-live/PATCH-PRINTMODE.diff` does not exist yet.

**Method**
- Static reading, plus `git apply --check` / `--reject` on scratch copies.
- `compile()` and pyflakes on L11, with no undefined names found.
- No ssh, no edits to any tree.

**Counts**
- Round 1: 15 findings. 7 are FIXED in L11. 4 more are FIXED only in pending layers (fx60 ×3, memory ×1). 1 is PARTLY fixed. 3 are NOT FIXED.
- New findings: 14 in total.
  - By severity: 2 important (safety-adjacent), 4 wrong-behaviour, 1 crash, 3 perf, 2 leak, 2 nit.
  - 5 are PLAUSIBLE: N3, N5 (second half), N11, N13 and N14.

---

## 1. Round-1 verification

L11 line numbers refer to `L11-r5-waiting/app`. "fx60" refers to `perf/fx60-rga/.build/through-l11-work/new3`.

| R1 # | Finding | Status | Evidence |
|---|---|---|---|
| 1 | Flush while `_paused` drops pixels, and a `refr_now` consumes the invalidation | **NOT FIXED in L11, FIXED in fx60** | L11 `fbdev_180.py:52-53` still returns with no `_redraw`. This is latent: L11 has no pipelined producer, and `instant_nav` uses the serial `compose`/cut path. fx60 `fbdev_180.py` sets `self._redraw = True` in the paused branch. L11's hero `can_animate()` (`main.py:2593-2598`) also stops hero steps while `snapshots.transition` is set, which removes the main `refr_now` source. |
| 2 | A producer bug is wrapped as `RuntimeError`, so KMS falls back to fbdev | **Moot in L11, FIXED in fx60** | L11 `kms_display.py:465-484` is unchanged, but no producer calls it. fx60 adds `TransitionRenderError` (not in `DRM_ERRORS`), catches it in `fbdev_180.service/present`, and in `start_neon` falls back to `present_snapshot`. |
| 3 | A tap during the slide hits an invisible destination widget (heat or G28) | **FIXED in fx60** (see N3 for the caveat) | fx60 `queued_pointer.py:120-121` gives `reject_press` to `RailSnapshots.reject_press`. A press that begins during, or was buffered before the end of, a transition is swallowed through release, and the transition jumps to its endpoint. |
| 4 | 'idle' nice 0 during standby homing, preheat and MMU | **FIXED** | `ui_priority.py:36-56`: 'idle' now also needs `idle_timeout` to be quiescent, every heater target known and 0, the MMU action idle, and webhooks ready. `main.py:2236-2242` adds `locally_active` (pending start, priority jobs, move/mmu/filament busy, and recent target sets). |
| 5 | `setpriority(0)` reniced only the main thread | **FIXED** | `ui_priority.py:59-83` `Foreground` captures native TIDs created after the LVGL import (excluding Python workers) and renices each one, with a start-time identity check. `first_frame()` (`:116-119`) re-captures and forces the level. |
| 6 | `BootReveal.reveal()` early exits left `desc` set and the hero frozen | **FIXED** | `boot_handoff.py:215-220`: `finally: if not armed: self.cancel()`. `bridge()` has the same guard at `:186-188`. |
| 7 | K3SysUi SIGSTOP on a reused PID | **FIXED** (residual µs race) | `main.py:2386-2395` re-reads `/proc/<pid>/comm` immediately before `os.kill(pid, 19)`. It does not check start time, but the read-to-kill window is microseconds. |
| 8 | Tint child never reaped; BootReveal used raw `add_event_cb` | **FIXED** | `hero3d.py:332-347`: `_stop_worker(reap=True)` does `wait(.2)` → `kill` → `wait`, and is called from `detach()` at `:537`. `poll_tint` reaps on poll. `boot_handoff.py:179-180,256` now registers through `widget_event`. R5.1's `outline_flash` reintroduces the raw pattern (N9). |
| 9 | Wall-clock minute in `snapshot_stamp` makes every snapshot stale each minute | **NOT FIXED** | `main.py:2049-2055` still returns `int(now // 60)` for every screen, including views with no clock. |
| 10 | `_retry_at` check-then-write race between the worker and `request()` | **NOT FIXED** | `thumb_cache.py:527-528` (worker: `if self._window is window: self._retry_at = …`) vs `:402-406` (UI). The memory delta's new `set_lean()` adds a third unlocked writer. |
| 11 | No hysteresis on the Files memory gates | **NOT FIXED in L11, FIXED by the pending memory delta** | L11 `thumb_cache.py:430-441`. `PATCH-BUDGET-L11-FX.diff` adds shed at 66 MiB / recover at 70 MiB to `_check_memory`. The 40/32/24 MiB inner gates still have none, but `BUDGET.md` accepts them. |
| 12 | Tint floor (60 MB) below the KMS re-init and prewarm floors | **PARTLY** | `hero_tint.py:14` is now 68 MiB, above KMS's 67. `BUDGET.md` requires **≥80 MiB** for the Python worker that L11 ships. The pending native worker uses 68 MiB at spawn, 66 MiB during the run and 63 MiB in the child. This is moot today because `poll_tint` is never called (N5). |
| 13 | `self.render()` in the run loop is outside any `try` | **NOT FIXED** | `main.py:4202`. fx60 adds new raise paths into it (N7). |
| 14 | `mmu.gate_temperature` read but not subscribed | **FIXED** | Removed. `filament_message` (`main.py:3404`) uses a fixed 170 °C threshold. |
| 15 | Dryer Region rebuilt under a finger | **FIXED** | `main.py:3346-3348`: `live()` returns early while `touching()`. |

---

## 2. New findings (most severe first)

| # | Severity | file:line | What happens | Trigger scenario | Fix |
|---|---|---|---|---|---|
| N1 | **important** (safety-adjacent, CONFIRMED) | L11 `main.py:4137` (`offline_actions`) | The r5 waiting redesign dropped the base's `'Hold · stops a print' if was` sub-label. The Offline "Stock screen" hold now always reads **"Hold · restarts"**, but it calls `to_stock(force=True)`, which runs `sync; reboot` and bypasses the printing check. The Reboot button beside it still says "ends print". | Moonraker drops mid-print (Klipper keeps printing) and Offline goes long. The user holds "Stock screen", expecting a screen restart, and the printer reboots and kills the print. | Restore `sub='Hold · stops a print' if was else 'Hold · restarts'` (base L8 ~`:2630`). Better still, when `was`, show it as `dim` with a reason, as Settings does at `:3715`. |
| N2 | **important** (safety, pending port, CONFIRMED by reading) | `design/PATCH-R5.1-DELTA.diff` hunks `@@ -2242` / `@@ -2271` (Controls) | R5.1 was cut against the design prototype, which wires *Home all*, *Motors off* and jog straight to `self.moon.send('gcode', 'G28'/'M84'/…)`. L11 routes these through `move_command()` (`main.py:3659-3661`), which refuses while printing or while a move is busy, and refuses jog on unhomed axes. The patch rejects on L11 (see hazards), so it will be hand-ported. Copying these hunks verbatim drops the guard. | Ported Controls: G28 or M84 tapped during a **paused** print, or a second G28 queued while homing. | Port only the `outline_flash` hint. Keep every motion callback on `move_command`. Keep `hard_exit(3)` rather than the prototype's `os._exit(3)` (`scr_fallback`, Settings). |
| N3 | wrong-behaviour (PLAUSIBLE) | fx60 `instant_nav.py` `reject_press` / `finished_press_us = time.time_ns()//1000`; `queued_pointer.py:120-121` | The check compares evdev timestamps (CLOCK_REALTIME, because no `EVIOCSCLOCKID` is set) with a stored wall-clock value that is never cleared. If the wall clock steps **backwards** after any transition, **every new press is swallowed** until real time passes the stored value. That could be minutes to hours. The screen still wakes, but no tap registers. | An NTP or RTC correction backwards (or a `date` set) after the first rail slide since boot. Confirm by sliding once, then `date -s` 10 min back: taps are ignored. | Set `EVIOCSCLOCKID` to `CLOCK_MONOTONIC` on the evdev fd and store `time.monotonic_ns()//1000`. Or clear `finished_press_us` after the first accepted press, or once it is more than 1 s old. |
| N4 | wrong-behaviour (CONFIRMED, assets) | L11 `boot-assets/`; `main.py:4093-4101`; `boot_handoff.py:96` | `waiting.lvraw` is **missing** from L11. `loading.lvraw`, `status.raw`, `ssid.raw`, `startup.raw` and `boot-player` all differ from `perf/bootscreen/{assets,boot-player}`, the R5-WAITING bundle its REPORT says to stage. As a result the Offline/waiting view always uses the text fallback, and the boot→app reveal fades old-design status pixels into the r5 layout. The player/stage protocol (`connecting` / SSID tokens) may also be mismatched (PLAUSIBLE). | Any cold boot or Offline view on L11 as frozen. | Restage the full `perf/bootscreen/assets/` and `boot-player`, then refresh `SHA256SUMS`. Add `waiting.lvraw` to `boot_assets_ready()` (`kobra-ui.sh:85`). |
| N5 | wrong-behaviour (CONFIRMED) + memory (PLAUSIBLE) | L11 `main.py` (no caller); `hero3d.py:349` `poll_tint` | **`poll_tint()` is never called** in L11, the fx60 rebase or any pending main.py layer, so no tint cache is ever built. The integ3d native `hero_tint_worker` would also be dead code, and Home always draws live overlays. If someone wires it as `HOOKS.md` §4 says while L11's **Python** worker is still in place: the 68 MiB spawn gate is below BUDGET's 80 MiB rule for the 11.2 MiB Python worker. CPython start-up pushes MemAvailable below the child's 68 MiB check, so it exits with status 1 and respawns every 10 s while memory sits at about 68–80 MiB. | Wiring the hook before the native worker lands. | Wire `poll_tint(colour)` from Home's `upd` only together with integ3d's `hero3d.py`/`hero_tint.py` and an executable ARM `hero_tint_worker`. Never wire it with the Python worker below 80 MiB. |
| N6 | wrong-behaviour (CONFIRMED, pending) | `PATCH-BUDGET-L11-FX.diff` (`FilesThumbnailWindow.set_lean`); `BUDGET.md` "RICH idle and LEAN print" | `set_lean()` has no caller, because Print Live's `PATCH-PRINTMODE.diff` does not exist yet. During a print the stack therefore keeps RICH budgets: 5 CMA snapshots (7.3 MiB), the 18-tile window and read-ahead flash writes. Shedding happens only once MemAvailable falls below 66 MiB. The ≤42 MiB LEAN target is not enforced. | Print started with MemAvailable ≥ 66 MiB, camera on. | Land PRINTMODE, or call `set_lean(mode in ('print','active'))` and `snapshots.shed_snapshots()` from `update_priority()` until it lands. |
| N7 | crash (nit, CONFIRMED path) | fx60 `instant_nav.py` `start()` catches only `DRM_ERRORS`; L11 `main.py:1858` (pre-`try`) and `:4202` | Non-DRM errors from `start_neon` propagate through `show_view` before its `try:` and then out of `run()`, so the app exits. Examples: `FrameProducer` `ValueError`, `AttributeError` from `backend.shadow_ptr`, `TypeError` from cffi. The supervisor restarts it, at the cost of a black gap and lost state. Round-1 #13 is still open. | A stale or mismatched `artifacts/ui_transition.so` ABI, or a backend swap racing `sync_backend`. | `except Exception` in `start()`: log it, `resume_flushes()`, return False. Wrap `main.py:4202` as round 1 suggested. |
| N8 | perf (nit, pending) | `PATCH-R5.1-DELTA.diff` `request_versions()` → `send('versions', long=True)`; L11 `moon.py:786` | The versions probe (two HTTP GETs, 2 s timeout each) runs on the **`_long` queue**, which also carries G28 (`long=True`) and MMU load/unload (up to 420 s). A Settings visit can delay a user's Home-all or Load by up to ~4 s. Behind a load, one probe a minute piles up in the queue. | Open Settings, then tap Home all on Controls while Moonraker is slow. | Run it on `_jobs` or the meta loop. Skip it while `_long` is busy. |
| N9 | leak (nit, pending) | `PATCH-R5.1-DELTA.diff` `outline_flash()` (`o.add_event_cb(cancel, DELETE, None)`) | This bypasses `widget_event`. The binding's class-wide callback registry keeps each `cancel` closure, and with it the button wrapper and timer, alive after the button is deleted. It grows by one per Controls rebuild. | Controls rebuilt on homed-state, tab or busy changes over a long session. | Use `widget_event(o, cancel, lv.EVENT_CODE.DELETE)`. |
| N10 | perf (nit) | fx60 `fbdev_180.py` flush (`_redraw = True` while paused) | The fix for R1 #1 is correct but coarse. Any `refr_now` during a transition, such as ACE `present_pending(flush_input=True)` (`ace_widget.py:239`), forces a full 800×480 invalidate and render after resume (~20–40 ms on the A7). Hero steps are already gated (`can_animate`). | ACE state update during a slide into Filament. | Optional: accumulate the dropped areas and invalidate only those, or skip `refr_now` in `present_pending` while `pipelined_active`. |
| N11 | leak (nit, PLAUSIBLE) | L11 `kobra-ui.sh:115` (player launched `&`) vs `finish_boot_screen` (runs only after `python main.py` returns) | If `boot-player` exits on its own after the handoff, it stays a **zombie** of the supervisor shell for the app's whole lifetime. That is one PID with no memory. | Any boot-player boot. Confirm with `ps | grep boot-player` showing `Z` after Home appears. | `wait` for the player PID in a background reaper, or have the app signal the supervisor once the handoff is claimed. |
| N12 | perf (nit, pending) | integ3d `hero3d.py` `poll_tint` (stop below 66 MiB; restart gate 68 MiB with `worker_retry` unset when `worker_stopping`) | A parent-initiated stop applies no back-off. Around 66–68 MiB the job can stop and restart on every poll that crosses the band, rewriting the frame plan in `/tmp` and exec'ing each time. Completed frames are skipped, so the cost is CPU and churn, not data. | Idle Home with MemAvailable oscillating around 66–68 MiB, e.g. Moonraker metadata churn. | Set `worker_retry = now + 30` when the parent stops the child for memory. |
| N13 | nit (PLAUSIBLE) | integ3d `hero3d.py` (`NATIVE_TINT.is_file()`) | The check does not test the exec bit. A worker staged from Windows or scp without `+x` fails `Popen` with `EACCES`, logged as a warning every 10 s. | Staging without `chmod +x`. | Use `os.access(NATIVE_TINT, os.X_OK)`, and add the worker to the staging manifest with its mode. |
| N14 | nit (PLAUSIBLE) | `hero_tint*` cache in `app/cache/hero` (or `KOBRA_CACHE`) | Each loaded colour writes ~11.6 MB to app flash. Peak use is about 23 MB until the old colour is pruned after `complete`. Every idle colour change rewrites it, which means flash wear and space on a small `/useremain`. | Swapping spools of different colours between prints. | Put the cache on a size-checked path, require free space ≥ 2× the pack, or keep at most one colour and delete the old one before generating. |

### How to confirm the uncertain items
- **N3:** see the trigger column. Alternatively, log `us` and `finished_press_us` in `reject_press`.
- **N5 (memory half):** wire `poll_tint` with the Python worker and watch the `Hero tint worker exited with status 1` cadence at ~70 MiB.
- **N11:** `ps` during Home.
- **N13:** `ls -l hero_tint_worker` on the staged tree.
- **N14:** `df /useremain` before and after one colour.

---

## 3. Stack-order hazards

1. **R5-WAITING and FILAMENT-R5 are already in L11.** `git apply -R --check` succeeds for both. **FILAMENT-LED-DELTA's** content (`selection_only`, `snapshot_busy`, the `touching()` guard and the revision bump) is already merged into L10/L11, so the patch now applies in neither direction. Drop all three from the apply list.
2. **R5.1 does not apply to L11.**
   - `git apply --reject`: **19 of 21** `main.py` hunks and **2 of 3** `moon.py` hunks reject. It targets the design prototype, whose Controls, Settings and fallback structure differs from L8/L11. It needs a manual port: see N2, N8, N9, and keep `hard_exit`.
   - Do not use `--reject` partially. The one `moon.py` hunk that applies (the `_job_loop` `versions` branch) would land without `request_versions` / `_read_versions`. Each Settings visit would then raise an `AttributeError`, which `_job_loop` catches and reports as an error toast.
3. **Order that checks clean on scratch copies:** L11 → FLASHGATE → fx60 final set (`rebase-final-layer.sh` + `apply-final-watchdog.sh`, as in `through-l11-work/new3`) → `PATCH-BUDGET-L11-FX.diff`.
   - FLASHGATE and BUDGET-FX both apply cleanly to fx60 `new3`.
   - `-L11` and `-L11-FX` differ only in hunk offsets. Use `-FX` after fx60.
4. **fx60 needs `artifacts/ui_transition.so`.** It is absent from `new3`; build it with `build-transition.sh`. Without it, `Neon()` fails and slide degrades to a cached cut. That is safe, but no animation.
   - Default `KOBRA_TRANSITION` becomes `slide`. Keep the FIXES delta in the same layer, because R1 #3 depends on it.
5. **Boot assets in L11 are stale** (N4). Restage `perf/bootscreen/assets` and `boot-player` together; they are a protocol pair. The bootscreen REPORT also notes the B-3 pack replacement is pending. Regenerate `hero.raw` / `hero.index` when it lands, or the receipt digest check (`wait_hero` / `adopt_boot_frame`) will reject the handoff and fall back to an ordinary Home.
6. **integ3d/home `hero3d.py` / `hero_tint.py` replace L11's copies.** They need the ARM `hero_tint_worker` with `+x` (N13) and a `poll_tint` call site, which no layer adds yet (N5). `HOOKS.md` §4-5 now matches the FRESH API (`snapshot_revision`, `snapshot_busy` / `snapshot_key`), and L11 uses those names. The round-1 hazard #6 is resolved.
7. **PRINTMODE is missing** (N6). The memory delta's `set_lean` and BUDGET's LEAN column depend on it. Until it lands, the stack meets only the shed-at-66 MiB path.
8. **Memory delta vs fx60.** `shed_snapshots()` correctly refuses while `transition is not None` or the backend is busy, and `release_snapshot` refuses front, pending, prepared and writable pages. The borrowed FX60 `incoming` pointer is therefore never freed mid-transition. No conflict.

---

## 4. Safety check

**Printer commands only from explicit user action: PASS for L11 + FLASHGATE + fx60 + memory. Two port/label exceptions (N1, N2).**
- Every `moon.send` / `act` call site in L11 is a button or hold callback, or `start_print` behind a confirm. Sites checked: `main.py:1749-1760`, `2481`, `3223-3245`, `3465-3487`, `3614-3661`, `3723-3735`, `3971-4004` and `4180`.
- **Holds:**
  - Cancel (`:3993` hold).
  - Delete (hold, and now disabled while the file is in use).
  - Reboot.
  - Stock screen.
  - Start on a plan mismatch.
- **Single taps (unchanged from round 1):** pause/resume, temperature presets and bump, Home all, M84 and jog (through `move_command` guards), load/unload, dryer, light, firmware restart (Error view), speed.
- No background path sends anything. The hero tint child, boot player, thumbnail workers, FX60 producer and memory shedding never touch Moonraker. R5.1's `versions` job is a GET-only probe.
- fx60 closes the round-1 "invisible tap during slide" gap (R1 #3), subject to the clock caveat in N3.
- **Exceptions:**
  - **N1** (mislabelled destructive hold on Offline, live in L11).
  - **N2** (R5.1 hand-port could drop the motion guards).

**gklib never reniced: PASS.**
- `ui_priority.py` renices only TIDs under `/proc/self/task`, with a start-time identity check.
- The boot player, the tint worker (Python and native) and the Moon/thumbnail workers run at nice 19 or lower themselves.
- `kms-tunables.sh` only writes opt-in global sysctls/params (default off), and nothing touches other PIDs' priority.
- 'idle' nice 0 now requires a truly quiescent printer (R1 #4 fixed).

**K3SysUi SIGSTOP only on a verified K3SysUi: PASS.**
- App side: `main.py:2386-2395` re-reads `comm` immediately before `kill(pid, 19)`, with no start-time check (microsecond race, acceptable).
- Supervisor side: `kobra-ui.sh:15,66-72` `k3()` selects busybox `ps` rows whose COMMAND basename is exactly `K3SysUi`, and `pause_stock` then verifies state `T`. The `ps`→`kill` TOCTOU is the same as before.

---

## Top 5
1. **N1:** the Offline "Stock screen" hold says "restarts" but reboots the printer mid-print. Live in L11.
2. **N2:** an R5.1 hand-port would bypass `move_command` (G28/M84/jog during a paused print).
3. **N3:** fx60's press rejection uses a wall-clock timestamp that is never cleared. A backward clock step could make every tap fail.
4. **N6 / hazard 7:** LEAN print mode is unwired (no PRINTMODE), so print-time budgets are not enforced.
5. **N4:** L11 boot assets are stale (`waiting.lvraw` missing, old player). The r5 waiting art never shows and the reveal mixes designs.

Also open from round 1: #9 (minute stamp), #10 (`_retry_at` race) and #13 (unguarded `render()` in `run()`).
