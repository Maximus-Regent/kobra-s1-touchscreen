# K3SysUi retirement, round 3: verification (Opus, report-only)

**Target:** `scratch/perf/stockload/retirement/20261203T035751Z.PGes6m/` (`RETIREMENT-L17.2-r3.diff`, both archives, the dated `deploy-kit/`), plus `retirement/PANEL-PLAN.md` and `README.md`.
**Prior review:** `scratch/review/opus-retirement-r2/REPORT.md`.
Line numbers refer to the extracted candidate (`work/cand/app/…`) unless prefixed.

## Verdict: GO WITH FIXES

- The code side is done. Items 1–4 are fixed and rehearsed, and I found no new code regression.
- The fixes still needed are all in the plan text (§4, F1–F6). None of them needs a rebuild or a re-review.
- **F1 is mandatory:** the plan never builds or checks the tar that actually gets deployed against the reviewed candidate.

## 1. What I verified

| Check | Result |
|---|---|
| Candidate SHA256 `3bb081e4…784658cff` | **match** |
| Recovery SHA256 `4bef0bb1…a317ab135` | **match** |
| L17.2 base | manifest `d9aff6e3…` and `main.py` `fa349e4c…` **match**; 523 entries OK |
| Diff applied with `patch --fuzz=0` to a copy of L17.2 | applies cleanly (6 files); the patched tree is **byte-identical** to the candidate |
| Manifests | candidate 525 entries OK; recovery 526 entries OK |
| `.no-auto-reboot` in either archive | **absent** from both |
| Dotfiles | the candidate has none; the recovery has only `.keep-stock-ui` |
| Recovery vs candidate | `app.sh`, `kobra-ui.sh`, `stock_ui.py`, `reboot_guard.py` and `moon.py` are identical |
| Kit guard | `deploy-kit/reboot_guard.py` is identical to the candidate guard |
| Kit `stockload_idle.py` | adds the same 50/45 °C check |
| Other kit files | identical to `scratch/deploy/` |
| `sh -n` and `dash -n` | OK. BusyBox isn't installed in WSL, so this is still not BusyBox-checked. |
| Host rehearsal from a copy (`rehearse.sh` → `rehearsal.log`) | **`verify.py` 19/19 pass**, and `verify-terminal-rollback.py` passes. Nothing was written into `retirement/` or `~`. The terminal test uses its own auto-deleted `TemporaryDirectory` under WSL `/tmp`. |

## 2. Requested fixes

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | `.no-auto-reboot` expires and is not baked into the recovery | **FIXED** | See the detail below this table. |
| 2 | N2: the authorized reboot refuses when `.skip-once` exists | **FIXED** | `reboot_guard.py:205-206` checks before sync and `:217-218` after it, using `lexists`, so it also catches a symlink. The plan checks it again at `PANEL-PLAN.md:54`. Rehearsed: "refuses early or late .skip-once". |
| 3 | M4: actual temperature limits plus a "Cooling down" notice | **FIXED** | See the detail below this table. |
| 4 | I4: last-resort rollback via the deploy backup | **FIXED** (with residuals) | See the detail below this table. |
| 5a | Step-0 owner gate | **FIXED** | `PANEL-PLAN.md:3-5`: the owner commits for about 20 minutes, or the session is deferred before anything is staged. |
| 5b | Lit-Home and dim/wake pass/fail | **FIXED** | `PANEL-PLAN.md:15-16`: lit Home within 120 s, a Settings→Home round trip, and dim → touch-wake after 180 s (`DIM_AFTER`). `:19` defines failure; a camera or DRM buffer doesn't count as seeing the panel. |
| 5c | Owner dropout | **FIXED** (with a nit) | `PANEL-PLAN.md:21`: mark INCONCLUSIVE, create `.keep-stock-ui`, restore. See F5. |
| 5d | Realistic 20 min budget including rollback | **PARTIAL** | `PANEL-PLAN.md:9-17`. See F4. |
| 5e | Temperature check in the preflight | **FIXED** | `PANEL-PLAN.md:31`. `panel-standby` runs through the same non-retirement `preflight`. |

**Item 1 (FIXED).**
- How it expires:
  - `hold_active` (`reboot_guard.py:143-159`, `HOLD_MAX_AGE` at `:15`) measures age by uptime on the same boot, and by wall-clock on a later boot.
  - If the clock is behind after boot, it falls back to uptime, so the hold still ends within 45 minutes either way.
  - If the clock is wrong in the other direction, the hold expires early. That is the safer direction.
- How it's armed: `arm_hold` (`:162-173`) writes the flag with an atomic link and refuses to overwrite an expired one.
- The supervisor's fallback (`:204,216`) and panel mode (`:207,219`) both check `hold_active`, not just whether the file exists.
- **Recovery:** the archive doesn't contain the flag. `verify-retirement.sh` asserts this, and I confirmed it above. `promote-recovery.sh:14-18` checks the flag is absent, then arms a fresh one at runtime.
- **Behaviour across the reboot:** the flag isn't deleted at the next boot. It deliberately survives the planned reboot for at most 45 minutes. An expired flag stays on disk but has no effect.
- Not done (optional from r2): the supervisor still doesn't log the flag at start.

**Item 3 (FIXED).**
- `preflight` reads `extruder` and `heater_bed` with `target,temperature` (`reboot_guard.py:114`). It requires a valid reading, nozzle below 50 °C and bed below 45 °C (`:126-130`).
- This runs for every guarded reboot mode: stock, normal, fallback and panel.
- The deploy and rollback idle check gets the same limits through `deploy-kit/stockload_idle.py`.
- Settings removes the `Reboot blocked:` prefix (`main.py:4440`), so the owner sees "Cooling down — try again in a few minutes."
- If the crash-loop fallback is refused for heat, it schedules stock (`kobra-ui.sh:237-243`) and keeps retrying. That is safe.
- Rehearsed: "50/45 C actual limits".

**Item 4 (FIXED, with residuals).**
- `PANEL-PLAN.md:77-107` gives exact commands:
  1. Emergency stock boot: `panel-standby`, then `disable_app`, check `is_app_enabled` returns 0, then `reboot normal` through the guard. If the reboot is refused, the snippet runs `enable_app` again.
  2. The owner confirms the stock screen and Wi-Fi.
  3. `rollback.sh --to PRE_BUILD`.
- The deploy tool supports `--to`, `--list` and the "Trial started… / Rollback complete. Active build N." strings (`deploy-kit/transaction.py:240-252, 586, 659, 675-712`). On success it removes the external `.disabled` marker (`:629`).
- Rehearsed: the old SIGSTOP supervisor waits for stock, then reaches Home, and the disable marker is cleared.
- Residuals:
  - It ran on a fake-root fixture with GNU userland.
  - `disable_app` and `is_app_enabled` are simulated, not exercised. They come from the existing deploy README §4 procedure.

## 3. New regressions from r3

None found in the code.
- The deploy-trial detection uses the PATH prefix (`kobra-ui.sh:15-17`). It matches the tool's `trial_bin` (`/tmp/panel.lock/trial-<pid>`). It turns off retirement and automatic reboot only for that supervisor's lifetime. Rehearsed.
- The temperature limits in the deploy kit's idle check also make `deploy.sh` and `rollback.sh` refuse while the printer is hot. That's intended, but it can delay an emergency rollback straight after a print.
- Earlier r2 findings (M3, M6, N3, N6, N7) are unchanged and not re-litigated.

## 4. PANEL-PLAN.md, read as the lead

**Exactly one reboot on the happy path?** **Yes.**
- The deploy runs as a warm trial with a reboot shim, and `KOBRA_UI_DEPLOY_TRIAL` blocks the supervisor's fallback reboot.
- The single reboot is `reboot panel` (`:55`). It is guarded by the hold flag, the `.skip-once` check, standby, the temperature limits and ≥60 MiB free memory.
- The same-boot recovery doesn't reboot.

**Is the emergency second reboot gated on the owner?** **Yes.**
- It needs the owner present and the lead's explicit authorization (`:5, :21, :81, :95`).
- It stops if the owner leaves or the reboot is refused (`:95`).
- It is also limited by the temperature checks.

**Are the abort points clear?** Mostly, but they're scattered: Step 0, the preflight, the guard refusal at `:47`, and the 120 s lit-Home check at `:15`. Missing: an explicit rule that a failed deploy or an automatic rollback **ends the session with no reboot**.

**Is every command copy-pasteable?** **No.** These need fixing:
- **F1 (must fix):** `$PKG` is never defined, and the step that builds the deploy tar from the R3 candidate is prose only (`:7`).
  - Add the exact commands: extract `L17.2-r3-stock-retirement.tar.gz`, verify `3bb081e4…`, then run `build-package.sh <extracted>/app …` and set `PKG=`.
  - Add a check that the built tar's `app/` equals the candidate, at least the 6 changed files plus the manifest.
  - Without this, the tar that gets deployed isn't tied to the one that was reviewed.
- **F2:** give `R3` as a literal path (`R3=/home/z/kobra/scratch/perf/stockload/retirement/20261203T035751Z.PGes6m`). Two failed R3 attempt folders sit next to it (`…035212Z.HYu4LI`, `…035555Z.b9IxNP`), contain no archives, and aren't listed in `SUPERSEDED.md`.
- **F3:** host-side snippets use `test -n … || exit 1` (`:43, :100, :103`). Pasted into an interactive WSL shell, that closes the lead's terminal and loses `PKG`, `R3` and `PRE_BUILD`.
  - Use the deploy README's `|| echo '… did not start'` form.
  - `:44` reads `result.json` immediately; add "repeat until `result.json` exists".
- **F4 (budget):**
  - The tar upload is about 61 MiB according to the deploy README, so move it before the timer.
  - Dim fires 180 s after the **last** tap. If the owner taps at 10–12 min, the dim check lands at 13–15 min, not 12–14.
  - The last-resort path doesn't fit in 14–20 min: an emergency boot, plus the owner's stock check, plus a rollback trial is about 8–10 min. Ask the owner for **30 min** at Step 0, and label 14–20 as "same-boot recovery only".
- **F5:** dropout (`:21`) says to restore with the same-boot recovery. That route ends in an owner lit-Home check (`:68`), which can't happen once the owner has gone.
  - If no failure was seen, create `.keep-stock-ui` in the live app and mark INCONCLUSIVE; don't swap builds blind.
  - Give the literal commands: `touch …/90-kobra-ui/.keep-stock-ui` and `rm -f …/.no-auto-reboot`.
- **F6 (nits):**
  - In the reboot block, move `hold-arm` (`:52`) after the `.keep-stock-ui` and `.skip-once` checks. Otherwise a failed check leaves an armed flag, and `:51` then blocks the retry with no instructions.
  - Recovery staging (`:68`) has no `scp` line to `/tmp/stockload/`.
  - There are no commands for taking or releasing the lead's lock, or for the same-boot app restart (`:16`).
  - `scratch/deploy/stockload_idle.py` (checked in, linked from the plan) lacks the 50/45 °C check. Regenerate it per README `:90`. The uploaded kit copy is correct.

## 5. Files written

Everything is under `scratch/review/opus-retirement-r3/`:
- `REPORT.md`
- `rehearse.sh`, `rehearsal.log`, `probe1.sh`
- `work/` (disposable copies)

No SSH, no git, and no edits anywhere else.

## Summary
1. Both archive SHAs and the L17.2 base match. The diff applies with zero fuzz and reproduces the candidate byte for byte.
2. Rehearsal from a copy: 19/19 `verify.py` scenarios pass, and the terminal deploy-backup rollback passes. BusyBox is still not tested.
3. Item 1 FIXED (45 min hold, not in the recovery archive). Item 2 FIXED (`.skip-once` checked before and after sync). Item 3 FIXED (50/45 °C on every reboot path, plus the Cooling-down notice).
4. Item 4 FIXED: `disable_app` → guarded stock boot → `rollback.sh --to PRE_BUILD`, rehearsed. Items 5a/b/c/e FIXED; 5d budget PARTIAL. No new code regressions.
5. The plan has exactly one happy-path reboot, and the emergency reboot is gated on the owner. But `$PKG` isn't defined and the deployed tar isn't tied to `3bb081e4…` (F1). Host `exit 1` lines and the timing need fixing (F3, F4).
6. Verdict: **GO WITH FIXES**. Edit PANEL-PLAN for F1–F5 (text only, no rebuild), then hold the session.
