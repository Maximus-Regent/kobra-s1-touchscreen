# Re-review (round 2): deploy and rollback package (`scratch/deploy/`)

Reviewer: Opus. This was a static review plus local host repros in WSL. Nothing ran on the printer, and no files outside this folder were edited.
Candidate: `scratch/integ/stack/L17.1-touch-grab/app`. Current deployed app: `project/app` (legacy fbdev, no journal, no build marker).

**Verdict: SHIP-WITH-FIXES.** All 6 prior Important findings are fixed, and I verified each one in both the code and a run. One new Important gap blocks the first deploy: the deploy preflight does not check ACE/MMU activity, although the lead required it. Fixing it is roughly a copy of `check_mmu` plus fixture cases. The other new findings are minor or nits.

## Evidence I produced (all in this folder)

| File | What it shows |
|---|---|
| `dryrun.out` | `scratch/deploy/dry-run.py` re-run in WSL: **49/49 PASS**, rc=0, 96 s. Matches the author's `DRY-RUN.txt`. |
| `repro.out` | The round-1 `repro.py` re-run. [1] late crash → `rc=1, Automatic rollback verified`, old app running. [2] clock skew → rollback restored A. [3] two default rollbacks → both left `old`. Matches `OPUS-REPRO.txt`. (The `[]` backup columns are now always empty because that old repro scans `apps/*.bak-*`. The version checks are the meaningful part.) |
| `repro_r2.py`, `repro_r2.out`, `run-repro-r2.sh` | New repros [A], [B] and [C] for the findings below. |

## Status of prior findings

| # | Prior finding | Status | Evidence |
|---|---|---|---|
| 1 | A second rollback undid the first | **FIXED** | `rollback` targets `previous_good` and sets it to `None` on commit (`transaction.py:511`). A repeat run prints `Already at build …` (`:470-476`). Repro [3] and the dry-run "idempotent rollback" both pass. |
| 2 | Clock skew picked the wrong backup | **FIXED** | Ordering uses the journal `sequence` and the build marker `.kobra-deploy-seq` (`journal.py:51-54,112`). The wall clock is only a label (`:97`). Repro [2] and the dry-run TZ ±12/14 h case both pass. |
| 3 | Unbounded disk use and partial backups | **FIXED** | `statvfs` preflight (`transaction.py:155-161`). `.partial` directory plus a `finally` rmtree (`journal.py:80-108`). Retention of 2 plus orphan sweep (`journal.py:110-125`). `cache/` excluded (`journal.py:14`). The stage and `work-*` are removed on every run (`transaction.py:235-238,427-437`). Dry-run cases pass. One leftover: the tars and `run-*` directories in `/useremain/tmp/kobra-deploy` are never cleaned and the README does not mention them (N10). |
| 4 | 1 s of readiness counted as healthy | **FIXED** | The default is 20 s, and the printer refuses less than 20 (`:96,571-573`). The app PID and supervisor PID must stay unchanged (`:346`). Readiness must hold for the whole window (`:366`). Any `app exited rc=` or a second `launching main.py` fails the trial (`:333-338`). Memory is a median over at least 5 samples. Repro [1] and the dry-run late-crash case pass. |
| 5 | Touch and Home were unproven | **FIXED** | The KMS path requires `touch grabbed pid=<same PID>` at end of line, an `event0` fd, `card0` fd, the KMS line, and `home rendered` / `first LVGL frame rendered: home` (`:24,352-361`). I checked these against L17.1: `queued_pointer.py:76-77` logs only after `EVIOCGRAB` succeeds, `main.py:1442-1444` logs the Home lines, and the build is refused if the marker is absent (`:265-268`). The fixture covers no-grab and wrong-grab-pid. |
| 6 | Backups were kept inside `apps/` | **FIXED** | Backups, stage and work directories are now in `/useremain/home/rinkhals/.kobra-ui-backups` (`:94-95`). It has an `st_dev` same-filesystem check (`:227-230`) and the exchange is cross-directory (`:391-397`). The dry-run asserts `apps/` holds only `90-kobra-ui` (`dry-run.py:355`). The lead confirmed in `tools.sh:493` that `.disabled` wins. One nit remains on the probe (N9). |
| 7 | Cold boot never exercised (was Important) | **PARTIAL** | The README now says the next power-on is the first cold check. There is still no supervised idle-reboot acceptance step and no `--verify-boot` option. |
| 8 | Memory gate used a single sample and counted the tool's RSS | **FIXED** | `VmRSS` is added back (`:142-146`). The preflight and the window both use a median (`:148-153,367-370`). The dry-run brief-dip case passes. |
| 9 | An SSH drop killed the trial | **FIXED** | The run detaches with `start_new_session=True` and writes `run.log` and `result.json` (`:574-584,593-597`). The dry-run detached case passes. |
| 10 | Rollback refused in complete/cancelled/error or with a damaged live dir | **PARTIAL** | Rollback is fixed: it accepts complete/cancelled/error (`printer_idle.py:70`), and damaged or missing live directories recover (dry-run cases pass). Deploy still requires `standby`, so it cannot run after any finished print (N5). A dead Moonraker still blocks rollback, with no override flag. |
| 11 | Nonzero `app.sh stop` aborted the deploy | **FIXED** | `CalledProcessError` is ignored and the process scan decides (`:298-314`). The dry-run uses `KOBRA_FIXTURE_NONZERO_STOP`. A timeout is still unhandled (N7). |
| 12 | The trial inherited the operator's environment | **FIXED** | It uses a minimal environment (`:288-296`). The new environment introduces its own risk (N6). |
| 13 | The README wasn't usable by the owner | **MOSTLY FIXED** | It now has copy-paste steps, success strings, a space figure, and an emergency section. Issues remain (N4, N10). |
| 14 | `stock-screen.sh` ran without an argument | **FIXED** | It requires `--dry-run` and prints a plan only. The plan still says "The lead performs these steps" (N10). |
| 15 | The `reboot` shim relies on PATH | **NOT FIXED** (nit) | Unchanged (`:246-253`). Impact is still low. |

## Regression checks requested by the lead

- **Journal corruption on a power cut: OK (CONFIRMED by reading).**
  - `write_json` writes a `.tmp` with `O_EXCL`, fsyncs it, `os.replace`s it, then fsyncs the directory (`tree.py:80-88`).
  - `Journal.__init__` deletes a stale `journal.json.tmp` (`journal.py:40`).
  - If a cut lands between `partial.rename(final)` and `save()`, the result is an orphan `good-N`, which `prune` sweeps (`journal.py:121-124`).
  - The SIGKILL dry-run at every checkpoint passes.
- **Missing journal on first deploy: OK (CONFIRMED).** A fresh journal has `last_good=0`, and `build_id()` returns 0 when the marker is absent. The current deployed app therefore matches, its backup is stored under key `0`, and rollback can return to it. Every dry-run fixture starts in this state. The reverse case (a journal lost **after** deploys) wedges the tool (N2).
- **Backups in the new location: OK.**
  - The location is the same filesystem, enforced by `st_dev`.
  - `RENAME_EXCHANGE` across two directories is one ext4 journal transaction, and both parents are fsynced afterwards.
  - The probe checks only a same-directory exchange (N9).
- **20 s health window vs supervisor backoff: adequate.**
  - The L17.1 supervisor logs `app exited rc=` immediately and relaunches after `sleep 2` (`kobra-ui.sh:178-187`), so any crash inside the window is caught on the next 0.2 s poll. A PID change is caught too.
  - Moonraker polling starts at the first frame (`main.py:1441`), well inside 20 s.
  - Residual risk: a crash after the window. Once committed, the shim directory is gone with the lock, so three crashes in 60 s while idle cause `.skip-once; reboot`. The stock screen then comes up and default `rollback.sh` restores `previous_good`. That outcome is acceptable and documented.
- **Legacy framebuffer path: OK, with a nit.**
  - `project/app/main.py:1793` writes `kobra-ui-app.pid` before `App()`, so `check_live` and the candidate check work.
  - It keeps `/dev/fb0`, `/dev/input/event0` and the `RotatingFileHandler('/tmp/kobra-ui.log')` fds open, so legacy readiness is reachable.
  - The legacy supervisor adds a fixed `sleep 10` inside the 30 s readiness deadline (N8).
- **Preflight vs `reboot-preflight.sh` / `reboot_guard.py`: NOT equivalent.** See N1.

## New findings

### N1. Important: the deploy preflight does not check ACE/MMU activity (CONFIRMED, repro [C])
- **Where:** `printer_idle.py:55-77` (the fields at `:64` never request `mmu`) and `:30-52`. The reference is `perf/stockload/retirement/app/reboot_guard.py:38-90` and `:100`. Note that the reference was edited at 22:18 during this review: the signature became `preflight(*, states=…)`, but its MMU checks are unchanged.
- **Scenario:** with heaters off, the queue empty and `print_stats=standby`, the deploy proceeds even though the ACE is busy. Repro [C] fed the same Moonraker state to both functions:

  | ACE state | Deploy | Reference |
  |---|---|---|
  | `mmu.action=Loading` | PASS | BLOCK |
  | `operation` set | PASS | BLOCK |
  | `is_paused` | PASS | BLOCK |
  | `espooler_active` | PASS | BLOCK |
  | `filament_direction=1` | PASS | BLOCK |
  | slot shifting (`gate_status=-1`) | PASS | BLOCK |
  | `dryer_remaining>0` | PASS | BLOCK |
  | external cutter active | PASS | BLOCK |
  | hub busy | PASS | BLOCK |

- **Why it matters:** the UI goes dark and K3SysUi stays paused during an ACE load, unload or dry, so the owner loses feedback and prompts mid-operation. This is also the acceptance criterion the lead set.
- **Test gap:** the dry-run mock (`dry-run.py:104-127`) never serves `mmu`, so its "blocks active ace/hub" cases cover only the dryer status.
- **Fix:**
  - Vendor `check_mmu` verbatim, including the `mmu` field list, `dryer_remaining`, hub `remaining_time`/`remain_time`, `ext_spool_status`/`cutter_state`, and hub and slot status.
  - Add the `status['heaters'] == discovery` recheck.
  - Add one fixture case per row above.

### N2. Minor: a lost journal wedges both deploy and rollback (CONFIRMED, repro [B])
- **Where:** `journal.py:41-46` (the default is `last_good=0`), `transaction.py:482`, `:466-471` and `journal.py:62-64`.
- **Scenario:**
  1. After any deploy, the hidden `.kobra-ui-backups` directory or its `journal.json` is lost. For example, an owner frees space, since the README never says not to.
  2. `deploy.sh` then fails with `Live build disagrees with the journal; run rollback`.
  3. `rollback.sh` fails with `No retained good backup for sequence 0`.
  4. Only manual surgery recovers the tool.
- **Fix:**
  - When the journal is absent and the live app has a marker, bootstrap `last_good=current` with a printed warning, or add `deploy --adopt-live`.
  - Add a README line: "Do not delete `.kobra-ui-backups`. The tool keeps it at 2 builds."

### N3. Minor: every rollback copies a full "rolled-back" snapshot, which is deleted at the end of the same run (CONFIRMED, repro [A])
- **Where:** `transaction.py:488-490` (`snapshot(... 'rolled-back')`), `journal.py:102-104` and `journal.py:120-124` (prune keeps only `backups[*].name`).
- **Scenario:**
  1. Rollback prints `Verified rolled-back snapshot for build 1`.
  2. After the run, the backup directory holds only `good-000000000001` and `journal.json`.
  3. `journal.last_rolled_back.name` (`rolled-back-000000000002`) points at a deleted directory.
- **Cost:** about 60 MB of flash writes and per-file fsyncs on every rollback, plus the space preflight that covers them, while the old app is still running. The snapshot serves no purpose, because `entry()` only accepts `kind=good`.
- **Fix:** skip the snapshot in rollback mode. Alternatively, retain it, exempt it from prune, and allow it through an explicit `--to`.

### N4. Minor: the README tells the owner to pass a "sequence", but `--to` takes the build key (CONFIRMED by reading)
- **Where:** `README.md:33`, `transaction.py:551` (the help text says "sequence"), and `journal.py:101` (backups are keyed by build, and each entry carries a different `sequence`).
- **Example:** after 4 deploys, the journal shows `"2": {"name": "good-000000000003", "sequence": 3}`. An owner who passes the "sequence" `--to 3` restores build 3, which is the other retained build, not the one they read.
- **Impact:** both builds are verified good, so this is confusing rather than dangerous.
- **Fix:**
  - Use "build" consistently.
  - Add `rollback.sh --list`, which prints build, label, and active/previous.

### N5. Minor: deploy is refused after any finished print (PLAUSIBLE)
- **Where:** `printer_idle.py:70`. Deploy allows only `standby`.
- **Scenario:** on GoKlipper, `print_stats` stays `complete` or `cancelled` after a job. The owner sees `Print state is complete`, and the README does not explain how to reset it.
- **Fix:** accept `complete`/`cancelled` for deploy too. Queue, heaters, idle_timeout and ACE remain gated. Otherwise, document the reset.

### N6. Minor: the trial environment is synthetic, not the Rinkhals boot environment (PLAUSIBLE)
- **Where:** `transaction.py:288-296`.
- **Scenario:**
  - The supervisor runs bare `python` and inherits `LD_LIBRARY_PATH` (`kobra-ui.sh:173-174`).
  - If the Rinkhals launcher exports something the app or `tools.sh` relies on, both the trial and the automatic restore start in the same wrong environment.
  - The result would be `AUTOMATIC ROLLBACK COULD NOT BE VERIFIED` with the old app stopped.
- **Mitigation:** the printer's Python is `/usr/bin/python3` per the L8 rehearsal logs, and L17.1 sets its own `sys.path`.
- **Fix:**
  - Before the first deploy, run one read-only check: `ssh kobra 'tr "\0" "\n" </proc/$(cat /tmp/kobra-ui.pid)/environ; command -v python'`.
  - Better: replay the running supervisor's `/proc/<pid>/environ`, with the shim prepended to `PATH`, and preflight `command -v python` in that environment before stopping anything.

### N7. Nit: an `app.sh stop` timeout is not handled like a nonzero exit (PLAUSIBLE)
- **Where:** `transaction.py:295-303`. The timeout is 10 s, and only `CalledProcessError` is caught.
- **Scenario:**
  - L17.1's `kill_app` (`app.sh:38-65`) runs `sleep 1`, a `flock` on the boot `stage.lock`, `kms_tunables restore`, and a Python `kms_restore.py`. Its first `stop` also runs `ffmpeg`.
  - On a single A7 under load, this can exceed 10 s.
  - The resulting `TimeoutExpired` is raised. Restore then calls `stop()` again, which may time out again and leave the result unverified.
- **Fix:**
  - Catch `TimeoutExpired`.
  - Fall back to SIGKILL of `processes()`.
  - Raise the timeout to 30 s.

### N8. Nit: health tokens can reject a working build, and the legacy deadline is tight (PLAUSIBLE)
- **The `Traceback` token (`transaction.py:333`) matches handled warnings.** L17.1 logs these with `exc_info=True`: `boot_handoff.py:148,184`, `thumb_cache.py:141,269,542`, `files_thumb_pixels.py:60,71` and `moon.py:105`. One missing thumbnail during startup would roll back a good build. That is the safe direction, but it can block deploys.
- **The legacy deadline:** recovery to `project/app` has a 30 s readiness deadline (`:320`). That includes the legacy supervisor's fixed `sleep 10` and the Wi-Fi check (`project/app/kobra-ui.sh:79-88`), plus about 6.4–7.4 s of startup (`STATE.md:178`), leaving about 13 s of margin.
- **Fix:**
  - Key failure on `app exited rc=` or a PID change, plus the app's top-level fatal handler line, not on any `Traceback`.
  - Allow 60 s for legacy readiness.

### N9. Nit: the exchange probe does not test the real cross-directory exchange (PLAUSIBLE)
- **Where:** `transaction.py:239-245` (both probe directories are in `work/`) and `:227-228` (`st_dev`).
- **Scenario:** a bind-mounted `apps/` shares `st_dev`, but `renameat2` across the mounts returns `EXDEV`. That error would appear only after `stop`. The fixture shows `restore()` recovers, so the only cost is downtime.
- **Fix:** probe with one dot-named directory in `apps/` and one in the backups directory, or compare mount IDs in `/proc/self/mountinfo`.

### N10. Nit: README and owner-flow gaps (CONFIRMED by reading)
- **Step 1 (`README.md:13-21`):**
  - If `deploy.sh` fails before detaching, `$run` is empty and step 2 then runs `cat '/run.log'`. Add `[ -n "$run" ] || { echo "Deploy did not start"; exit 1; }`.
  - It gives no expected duration. The backup copy, extract and 20 s trial take on the order of minutes on the printer.
- **Emergency section (`:44-46`):**
  - It sends the owner to `stock-screen.sh --dry-run` for instructions instead of giving the command directly.
  - The plan is addressed to "the lead" and says to restart "from the printer controls", which are blank in this scenario.
  - Give the one-liner directly: `ssh kobra '. /useremain/rinkhals/.current/tools.sh && disable_app 90-kobra-ui && sync && reboot'`. Its return path is `enable_app 90-kobra-ui`, then reboot while idle.
- **Cleanup:** the README never says to delete old tars and `run-*` directories in `/useremain/tmp/kobra-deploy`, or to leave `.kobra-ui-backups` alone (see N2).
- **Already correct:** the `.disable-rinkhals` USB recovery matches `project/RUNBOOK.md:9`.

## Must-fix before the first real deploy
1. **N1:** port the full `check_mmu` and the hub/cutter checks into `printer_idle.py`, and add the fixture cases.
2. **N6:** run the read-only environment check, or replay the supervisor's environment.
3. Recommended in the same pass because each is small: N2 (journal bootstrap), N3 (drop the rolled-back snapshot), N4 (build vs sequence wording) and the N10 emergency one-liner.

## Summary
1. All six prior Important findings are FIXED and verified in both the code and a run: rollback targeting, sequence ordering, retention/space/partial cleanup, the 20 s same-PID window, PID-tagged touch plus Home proof, and backups outside `apps/`.
2. I re-ran the dry-run: 49/49 PASS in 96 s. The round-1 repros now pass: the late crash is rolled back, clock skew restores A, and a second rollback is idempotent.
3. Prior minors: 8, 9, 11, 12 and 14 are fixed. 7 and 10 are partial. 13 is mostly fixed. 15 is unchanged (nit).
4. The journal survives a power cut (atomic replace plus fsync, stale `.tmp` removed, orphans swept). The first deploy on the journal-less legacy app works.
5. The new backup location shares the filesystem, the exchange stays atomic across directories, and the legacy fbdev recovery is reachable (pid file and fds present).
6. **New Important (N1):** the deploy preflight skips every ACE/MMU activity check. Repro [C] shows 9 busy-ACE states that the deploy passes and the reference blocks.
7. New minors: a lost journal wedges both entry points (N2, CONFIRMED); each rollback writes about 60 MB that is deleted immediately (N3, CONFIRMED); the README says "sequence" where `--to` takes the build key (N4).
8. Plausible minors: deploy is blocked after a finished print (N5), and the synthetic trial environment could break both the trial and the restore (N6). A one-line read-only check settles N6.
9. Nits: the stop timeout (N7), `Traceback` false positives and the tight legacy deadline (N8), the same-directory exchange probe (N9), and README emergency/cleanup polish (N10).
10. **Verdict: SHIP-WITH-FIXES.** Fix N1 and verify N6, then ship. N2–N4 and N10 are cheap to fold into the same pass.
