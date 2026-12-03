# K3SysUi retirement, round 2: static re-review (Opus, report-only)

**Target:** `scratch/perf/stockload/retirement/20261203T032724Z.PkWnwb/` (`RETIREMENT-L17-r2.diff`, candidate and same-boot recovery archives, `verify.py`, `make-recovery.py`, `promote-recovery.sh`), plus `retirement/PANEL-PLAN.md`, `README.md` and `SUPERSEDED.md`.
**Prior review:** `scratch/review/opus-retirement/REPORT.md` (SHIP-WITH-FIXES).

**Verdict: SHIP-WITH-FIXES.**
- The code changes close I1, I2, I3, I5 and M2, and add the Wi-Fi Settings route. I found no new code-level blocker.
- What's left sits mostly in the panel plan. The same-boot rollback is real and rehearsed now, but it isn't a complete safety net. Fix these before the hold (most are plan edits; the rest are one-line code changes):
  - **N1:** `.no-auto-reboot` has no expiry.
  - **N2:** nothing checks `.skip-once` right before the single reboot.
  - **N5:** no gate for the owner being present.
  - **I4 remainder:** no terminal fallback.

Line numbers refer to the extracted candidate (`app/…`) unless prefixed with `PANEL-PLAN.md`.

## 1. What I verified

| Check | Result |
|---|---|
| Candidate `L17-r2-stock-retirement.tar.gz` SHA256 | `417b7357…192519db` **matches** |
| Recovery `L17-same-boot-recovery.tar.gz` SHA256 | `24cd26a3…c1726179` **matches** |
| `verify.py`, `make-recovery.py`, `promote-recovery.sh` hashes | Match the values recorded in `host-rehearsal.log` (`de90d0fa…`, `f6b0a474…`, `a282fa87…`). X1 is resolved: hashes are recorded and the run sits in its own dated directory. |
| Manifests | Candidate: 522 entries, 0 failures. Recovery: 524 entries, 0 failures. The L17.1 base manifest is OK. |
| Candidate vs L17.1 base | Exactly 6 files differ: 4 changed (`app.sh`, `kobra-ui.sh`, `main.py`, `moon.py`) and 2 new (`reboot_guard.py`, `stock_ui.py`). |
| Diff applied to a **copy** of the base | Result is byte-identical to the candidate tree. |
| Candidate vs `retirement/app-l17/` overlay | All 6 files are identical. |
| Recovery tree | Base renderer, with the 6 replaced methods spliced in. Supervisor, guard, `stock_ui` and `moon.py` are identical to the candidate. It also ships `.keep-stock-ui` and `.no-auto-reboot`. `pyflakes` reports no undefined names in either `main.py`. |
| Diff applied to a **copy** of `ux-fix1/work/app` | Applies with `--fuzz=0` (offsets only). The result parses. **The UX1 `main.py` has changed since the logged dry run** (`c635ff…` in the log, `71565f…` now). It still applies. |
| `sh -n` | OK. BusyBox isn't installed in WSL, so I did **not** run the BusyBox ash syntax check or a BusyBox rehearsal. |
| Host rehearsal | Ran from a copy: `scratch/review/opus-retirement-r2/rehearse.sh`, log in `rehearsal.log`. **All 17 scenarios pass.** Nothing was written into `retirement/` or into `~`. |

## 2. Status of the prior findings

| Item | Status | Evidence |
|---|---|---|
| **I1** Kill mid-print | **FIXED** | `stock_ui.py:126` runs `preflight(states=RETIREMENT_STATES, retirement=True)`. That means standby, complete or cancelled; an empty queue; idle `idle_timeout`; Klipper ready; and `check_mmu`, which covers ACE action, operation, pause, gates, the unit dryers and the hub dryer. Any failure raises `KeepStockForBoot` (`:128`), exit 2 (`:163`). The supervisor then writes the per-boot `retain_marker` (`kobra-ui.sh:209`). `home_ready` is re-checked after the preflight (`:129`), and state, start time and comm are re-checked immediately before each SIGKILL. The rehearsal covers printing, ACE drying and MMU loading: each one keeps stock for the boot. **Residual risk:** see N6 (the first real print after retirement). |
| **I2** No stock route when Moonraker or Klipper is down | **FIXED** | Offline (long) shows **Retry connection** and **Stock screen at next power-on** (`main.py:4526-4530`). The firmware-error screen has the same hold (`:4583-4588`). `schedule_stock_screen` (`:4532`) only writes a boot-ID-stamped `.skip-once`, using fsync, `os.link` and a directory fsync (`reboot_guard.py:134-150`). `/useremain` is ext4, so hard links work. There is no reboot and no printer command; the `verify.py` AST and mock test confirms that. |
| **I3** Fallback refuses complete/cancelled | **FIXED** | `IDLE_STATES = standby, complete, cancelled, error` (`reboot_guard.py:13`), with heater targets at 0, an empty queue and an idle ACE. Rehearsal: `complete` → one guarded reboot. This makes M4 more relevant (see below). |
| **I4** Concrete same-boot rollback | **PARTIAL** | Concrete and rehearsed on the host: dated recovery archive, `promote-recovery.sh` (manifest check, atomic rename, previous app kept), and the `PANEL-PLAN.md:39-52` commands. Gaps: **(a)** the recovery shares the candidate's supervisor, guard and backlight path, so a fault in the supervisor or a dark panel is **not** rolled back by it. **(b)** There's no terminal fallback if the recovery fails ("keep the hold and report", `:52`). **(c)** It was rehearsed with GNU tar, sha256sum and mktemp, not BusyBox 1.27.2. **(d)** The recovery permanently carries `.no-auto-reboot` (N1). **(e)** N4. |
| **I5** Auto reboot during the hold | **FIXED** | `.no-auto-reboot` is checked before and after sync for `automatic` mode (`reboot_guard.py:160,169`). The supervisor then schedules stock and shows a notice instead (`kobra-ui.sh:235-238`). Rehearsed (idle crash loop with the hold flag: no reboot). Remaining gap: N2. |
| **M2** Warm backlight failure blocks the relaunch | **FIXED** | `kobra-ui.sh:176-182`: a failure leaves stock in charge only when K3 is live and not paused (cold path). Otherwise it logs and launches. Rehearsed. |
| **Wi-Fi Settings route** | **FIXED** | Label "Stock screen (Wi-Fi setup)" / "Hold · restarts printer", hold only (`main.py:4065-4069`). While printing it's dimmed with no handler (`:4061`). `system_reboot` (`:4075-4110`) first refuses on: printing or paused, offline or stale, and the busy tags start, filament, dryer and move. It then runs the guard subprocess with `IDLE_STATES`, heater discovery plus zero targets for **every** discovered heater, queue, `idle_timeout`, the ACE checks, a re-check after sync, and marker removal if the reboot doesn't happen. Rehearsed refusals: printing, paused, offline or unknown, stale, chamber heater target, hub dryer, MMU "Selecting", busy filament. A refusal shows the reason, writes no marker and doesn't reboot. Gap: N3. |
| **L14 marking** | **FIXED** | Renamed `SUPERSEDED-L14-stock-retirement.tar.gz`. `SUPERSEDED.md` explains why. |
| **Dated evidence** | **FIXED**, with nits | `verify-retirement.sh` now uses `mktemp -d retirement/<UTC>.XXXXXX`, copies the exact test scripts and records their hashes. Nits in N8. |
| M1 Retirement poll cost | PARTIAL | `nice 19`, back-off 2→16 s, and Python only after READY plus association plus IPv4 (`kobra-ui.sh:205-213`). There's no cap on attempts. Acceptable. |
| M3 Reboot returns 0 but stalls | NOT FIXED | `kobra-ui.sh:232-233` still exits immediately. Minor. |
| M4 Hot-nozzle reboot | NOT FIXED, **now more exposed** | The guard checks targets only (`reboot_guard.py:121`). I3 now allows the automatic fallback and the Settings route at `complete`, which is exactly when the nozzle is hottest. Add `extruder.temperature < 60` for non-panel reboots. |
| M5 No ACE integration | Behaviour is fail-safe | Retirement becomes sticky-deferred every boot, and reboots are refused. That's safe, but see N3. |
| M6 `app.sh stop` slate after retirement | NOT FIXED | `app.sh:83-92`. Cosmetic. |
| M7 K3 respawn | PARTIAL | The plan checks "K3 respawns" and "K3SysUi remains absent" about 8 minutes after retirement. PPID logging wasn't added. |
| X2 Rebuild overwrites evidence | FIXED in effect | New dated directory per run. There's still no `--check` mode. |

## 3. Regression questions

**Sticky retention (deferred because of printing or drying).** Yes, today's SIGSTOP behaviour is kept.
- `pause_stock` runs before every launch, and `main.py`'s 30 s scan re-pauses K3. The rehearsal confirms stock stays alive and stopped even after an idle app restart on the same boot.
- **Retirement is not retried later in the same boot.** The `retain_marker` holds for the whole boot (`kobra-ui.sh:199-200,209`). It is retried on the next boot, because the marker lives in `/tmp` and is keyed to the boot ID.
- That's safe, but it is broader than "printing or drying". *Any* preflight exception becomes sticky, including a transient Moonraker HTTP timeout (`URLError` is an `OSError`; `stock_ui.py:127`). One hiccup gives up about 25 MiB for the boot. See N7.

**Marker consumption.** Correct. `.skip-once` holds the boot ID that wrote it.
- `app.sh start` (`:70-78`) consumes it, and skips the app, only when the stored ID differs from the current boot or the file is empty (the old format).
- On the same boot it leaves the marker in place and starts normally. That's the documented "`app.sh start` returns to custom" route, and it also keeps the rollback start working.
- The stock boot consumes it exactly once. The next boot is custom, so there's no stuck stock-forever.
- `os.link` makes a second scheduling call a no-op, and the guard removes only a marker it created itself.
- Edge cases, both safe:
  - An unreadable marker returns 1, so stock stays live, but it is never removed. Not realistic on ext4.
  - A marker scheduled by the crash loop (or an Offline tap) persists until the next power-on, possibly days later, and can't be cancelled from the UI. A later Settings **normal** reboot will also land on stock. See N2.

**`.no-auto-reboot`.** It **can be left behind**: CONFIRMED (N1).

**Wi-Fi Settings route in unsafe states.** It refuses printing, paused, heater targets (including the chamber heater), ACE dryer (unit and hub), MMU action, operation and gates, and unknown or offline. Each refusal surfaces a reason and leaves no marker.
- It *accepts* `complete`, `cancelled` and `error` with zero targets. That's by design, but the nozzle can still be hot (M4).
- It does not check nozzle temperature.

## 4. New findings

### N1 — minor — CONFIRMED — `.no-auto-reboot` has no expiry and is baked into the recovery archive
`rec/app/.no-auto-reboot` (the `verify.py` rollback scenario asserts it is present). `PANEL-PLAN.md:31` says "Leave the flag set through any rollback". The plan removes it only "on success and after the lead accepts the hold" (`:11`).
- **Scenario:** the hold is aborted, SSH is lost, the session overruns, or the hold rolls back. The flag stays set indefinitely.
- **Effect:** an idle crash loop no longer self-heals. It schedules `.skip-once` and retries, so a crash before the first frame leaves the screen dark until the owner power-cycles. Nothing tells the owner, because the flag isn't logged at startup.
- **Fix:** make the flag self-expiring. For example, the guard ignores it if its mtime is more than 2 h old, or `app.sh start` deletes it on the second boot after it was written. Also add an unconditional "remove `.no-auto-reboot` (and decide on `.keep-stock-ui`)" step at the end of the hold, whether it passed or failed. Log the flag at supervisor start.

### N2 — minor — CONFIRMED (code) — the single authorized reboot doesn't re-check `.skip-once`
`PANEL-PLAN.md:23-29`. `panel` mode calls `guarded_reboot(stock=False)` (`reboot_guard.py:153-170`), which never looks at the marker. The plan checks that `.skip-once` is absent only at 0–2 min.
- **How a marker appears in between:** a crash loop under the hold flag schedules one; so does an Offline or error-screen hold tap.
- **Effect:** the planned reboot boots **stock**, the 5–9 min checks fail, and the session's only reboot is spent.
- **After the reboot:** any marker scheduled during the post-reboot hold survives the hold. The owner's next power-on then shows stock unexpectedly.
- **Fix:**
  - add `test ! -e .skip-once || exit 1` to the reboot snippet;
  - at the end of the hold, list `.skip-once` and `/tmp/kobra-ui.recovery`, and have the lead decide whether to clear them.

### N3 — minor — PLAUSIBLE — no marker-only stock route from Settings while online
`main.py:4060-4069`. The Offline and error holds appear only when the printer is offline or Klipper has failed.
- **Scenario:** while Moonraker is online, the guard keeps refusing for a reason that won't clear on its own. Examples: the ACE plugin is disabled ("ACE activity status unavailable"), heater discovery is missing, or `idle_timeout` reads an unexpected value. The owner then has **no on-screen route** to stock Wi-Fi setup.
- **Second gap:** during a long print they can't pre-schedule stock for after the print.
- **Fix:** when the guard refuses, or while printing, offer **Stock screen at next power-on** in Settings. It's the same marker-only, no-reboot action as Offline.

### N4 — minor — PLAUSIBLE — a rollback before retirement with Wi-Fi down hangs in the gate
`kobra-ui.sh:141-160`.
- **Scenario:** retirement hasn't happened (no warm marker), K3 is paused by the stopped app, and wlan0 isn't associated. The recovery supervisor loops in `wifi_gate` indefinitely with K3 frozen, so no screen comes up.
- Normal restarts behave the same way (that's pre-existing). It matters here because "a required health check fails" is a rollback trigger, and Wi-Fi is one of those checks (`PANEL-PLAN.md:43`).
- **Fix (plan):** before a pre-retirement rollback, confirm association. If it's down, go to the terminal fallback below rather than the same-boot swap.

### N5 — important (plan) — CONFIRMED — no owner go/no-go gate, and no rule for losing the owner mid-hold
`PANEL-PLAN.md:3` ("Schedule a person…"), `:35` ("Require visual confirmation to pass this hold"), `:43` (the rollback trigger "lit Home is absent 120 s after SSH returns").
- The lit-panel requirement is binding, which is good. But nothing says **do not start** if the owner can't commit to the whole window.
- Nothing covers the owner disappearing after the reboot. The 120 s rollback trigger can't be evaluated, and the hold has no defined outcome.
- The chamber camera almost certainly can't see the screen, so in practice this check depends on the owner.
- A dark panel after retirement is not recoverable on-screen. Every cold boot would retire K3 again, and the same-boot recovery shares the backlight path.
- **Fix:**
  - **Step 0 gate:** the owner confirms they're present for about 20 min; otherwise **defer the session** (no staging, no reboot).
  - **Pass/fail:** define it as a crisp owner answer at two moments, taken after the `retired paused K3SysUi` log line and after the warm restart: "Home visible, readable, and responds to a tap".
  - Add one dim → touch-to-wake cycle after retirement; it was requested before and is still missing.
  - **If the owner drops out after the reboot:** create `.keep-stock-ui` in the installed app. Retirement then stops from the next boot, keeping today's known-lit SIGSTOP behaviour. Mark the hold INCONCLUSIVE and remove `.no-auto-reboot`.

### N6 — minor — PLAUSIBLE — the first real print after retirement is still untested
I1 now prevents killing K3 *during* a print. But every later print runs with K3's gkapi `:18086` client gone, and the plan forbids prints. The prior evidence covers about 5 idle minutes only.
**Fix:** schedule a supervised first print, short and with the owner present, before calling retirement done. Until then, keep the rollback archive and `.keep-stock-ui` ready.

### N7 — nit — CONFIRMED — sticky deferral also covers transient errors
`stock_ui.py:126-128`. Treat `OSError` (HTTP timeout) as retryable (`return 1`, with back-off). Keep `ValueError` (a positive active or unknown state) sticky. Optionally, re-arm once `print_stats` reaches `complete`. This only affects the memory gain, not safety.

### N8 — nit — CONFIRMED — evidence and housekeeping
- **(a)** The preflight query always requests `mmu` and `mmu_machine` (`reboot_guard.py:101`), but the comment at `:56` says the native object is queried "only when listed, since GoKlipper can panic". On this printer both are synthetic Moonraker fields (`mmu-read.sh` already queried them on the device), so it's harmless here. If the ACE plugin is disabled, though, the query would fall through to GoKlipper. Either gate the field on `objects` or fix the comment.
- **(b)** The first R2 attempt's directory `20261203T032248Z.PQ1StW` (different diff and archives) isn't listed in `SUPERSEDED.md`.
- **(c)** `reboot-preflight.sh` pipes the undated `retirement/app/reboot_guard.py`. It's identical to the candidate today, but should be pinned to the dated copy.
- **(d)** The logged UX1 hash is stale (see §1).
- **(e)** The Settings hold shows no "Checking… / Restarting…" notice on the success path.
- **(f)** The rollback stages an 18 MB archive in `/tmp` (tmpfs) on a device that has about 70–95 MiB available. Delete it straight after promotion.

## 5. PANEL-PLAN.md

| Question | Answer |
|---|---|
| ≤15 min? | **Tight.** The 0–2 min slot packs in: lock, preflight, records, streaming the 18 MB host backup, staging the 18 MB archive, checking 522 checksums on one A7 core, and creating the flag. Realistically that takes 3–5 min. The rollback isn't in the budget. Do the host backup and upload staging before the timed hold, or budget 20 min plus 5 for rollback. |
| Exactly one reboot? | **Yes, by construction.** It's one `reboot panel` through the guard, with standby and memory checks before and after sync. `.no-auto-reboot` blocks the automatic ones. The gap is N2 (`.skip-once`). |
| Lit-panel check hard pass/fail? | **Required but not crisp** (`:35`). It needs the owner's eyes, a defined moment, a defined criterion, and a touch-to-wake cycle (N5). |
| Rollback rehearsed? | **On the host, yes** (`verify.py`: promote, keep the prior app, stockless Home). It wasn't rehearsed under BusyBox. The real recovery renderer has been checked statically only (pyflakes clean). The rehearsal's fake `main.py` loads only `startup_frame` and `run` from the recovery source. |
| Rollback effective? | Only for faults in the renderer. A fault in the supervisor or backlight, or a dark panel, isn't addressed. **Add a terminal fallback:** restore the host `pre-L17-r2` tarball (its `app.sh` consumes any `.skip-once`), write `.skip-once`, and have the owner power-cycle when the printer is idle. The result is stock once, then the old custom UI. Or pre-authorize a second guarded `reboot stock` for that case only. |
| Owner unavailable? | **Not handled.** Add a step-0 defer, plus the mid-hold `.keep-stock-ui` interim (N5). |

## 6. Files written by this review

All inside `scratch/review/opus-retirement-r2/`:
- `REPORT.md` (this file)
- `rehearse.sh`, `rehearsal.log`
- `probe.sh`, `probe2.sh`
- `work/`: an extracted copy of the evidence, candidate, recovery, patched-base and UX copies, and a pyflakes venv. It's disposable.

Nothing was run against the printer. Nothing under `retirement/` or `~` was modified.

## Summary

1. SHAs verified: candidate `417b7357…` and recovery `24cd26a3…` match, both manifests pass, and the diff applied to the base equals the candidate.
2. Host rehearsal from a copy: 17/17 pass. The UX1 copy still applies; its hash changed since the logged run. BusyBox was not tested.
3. I1 FIXED: retirement requires standby/complete/cancelled with an idle ACE, otherwise stock stays SIGSTOPped for the boot.
4. I2 FIXED: Offline and error screens get a marker-only "Stock screen at next power-on", with no reboot and no printer command.
5. I3, I5 and M2 FIXED. The Wi-Fi Settings route refuses printing, paused, heater, dryer, MMU and unknown states, and accepts only idle states.
6. I4 PARTIAL: the rollback is concrete and rehearsed, but it shares the new supervisor and backlight path and has no terminal fallback.
7. `.skip-once` is consumed exactly once on the next boot, with no stuck stock-forever. Sticky deferral holds for the whole boot, including transient errors.
8. N1: `.no-auto-reboot` can be left behind (baked into the recovery, no expiry). N2: the single reboot doesn't re-check `.skip-once`.
9. N5 (important, plan): no owner go/no-go gate and no mid-hold dropout rule; the lit check needs a crisp pass/fail. N6: the first print after retirement is untested.
10. Verdict: **SHIP-WITH-FIXES**. Patch PANEL-PLAN (N2, N5, terminal fallback, time budget) and give `.no-auto-reboot` an expiry before the hold.
