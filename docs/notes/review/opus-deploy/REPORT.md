# Review: deploy and rollback package (`scratch/deploy/`)

Reviewer: Opus, static review plus local repros. Nothing was run on the printer.
Evidence: the author's `dry-run.py` re-ran in WSL with 32/32 PASS (37 s). Reviewer repros are in `repro.py` and `run-repro.sh` in this folder.
The integrated app read for context: `scratch/integ/stack/L12-r5-shared/app/` (its `app.sh` and `kobra-ui.sh` drive the trial) and the currently deployed `project/app/`.

**Verdict: SHIP-WITH-FIXES.** The core transaction is sound:
- The live path is never half-written.
- The exchange support probe runs before the old app is stopped.
- The lock is taken atomically.
- The package touches nothing outside the app directory.

The fixes are needed in four areas: rollback-target selection, backup retention and free space, health-check depth, and the operator README.

## What was verified OK

- **The live directory is always complete (CONFIRMED).**
  - The backup and the staged tree are fsynced file by file, then their parent directories, before the exchange (`transaction.py:249-253,301-303`, `tree.py:70-77`).
  - `renameat2(RENAME_EXCHANGE)` is one journaled metadata operation on ext4 (since 3.15) and ubifs (since 4.9). The RV1106 5.10 kernel has both.
  - The probe at `transaction.py:209-216` runs before backup and stop. On a filesystem without support, the call fails with EINVAL and the run aborts with the old app still running.
  - ARM EABI syscall 382 is the correct number for `renameat2`.
  - All SIGKILL checkpoints in the dry run leave a complete old or new tree.
- **BusyBox usage (CONFIRMED).** The package shells out only to `cp -a`, `rm -rf` and `sh`, all present in BusyBox 1.27. It never calls `timeout`, `pidof`, `pkill` or `rmdir`. (The app's own `kms-tunables.sh` calls `rmdir ... || :`, which is harmless.)
- **Concurrency (CONFIRMED).** The lock is published with `RENAME_NOREPLACE` on tmpfs (`:137`). A second run, or another track's `mkdir` lock, fails closed, and the FIFO is checked both before and after taking the lock.
- **Scope (CONFIRMED).**
  - The package's only printer I/O is a Moonraker GET.
  - It sends no G-code, reboots nothing and touches no Wi-Fi or Rinkhals files.
  - It never signals K3SysUi directly. It only calls the app's own `app.sh start|stop`; the supervisor's existing SIGSTOP is the app's normal behavior.
  - During the trial, a PATH shim suppresses the supervisor's crash-loop `reboot` (`:228-235`).
- **`stock-screen.sh` (CONFIRMED).** It only prints instructions and executes nothing. It is safe even mid-print. Its plan gates the restart on `standby`.

## Findings

### 1. Important: a second default `rollback.sh` reinstalls the build you just rolled back from (CONFIRMED)
- **Where:** `transaction.py:265-268` (`max(names)`) and `:437` (`backup()` also runs in rollback mode).
- **Scenario (repro [3]):**
  1. Deploy creates `bak-…2147` (old).
  2. `rollback.sh` restores the old build and creates `bak-…2148`, which is a copy of the new build.
  3. A second `rollback.sh` picks `…2148` and reinstalls the build that was just rolled back. Output: `after rollback #2 : new`.
- **Why it matters:** an owner who repeats the command ("did it work?") is put back on the bad build.
- **Fix:**
  - Record `kind: deploy|rollback` and the source build id in each manifest.
  - By default, roll back to the newest backup with kind `deploy`, and print which build it will restore.
  - Alternatively, skip creating a backup during rollback when the live tree matches an existing manifest.

### 2. Important: clock skew picks the wrong default rollback target (CONFIRMED)
- **Where:** `transaction.py:238` (wall-clock name) and `:268` (lexicographic `max`).
- **Context:** the project notes already record the printer clock reading 1970 before NTP.
- **Scenario (repro [2], skew simulated with TZ):**
  1. Deploy A runs with the clock 14 h ahead.
  2. Deploy B runs with the clock 12 h behind.
  3. The default rollback from B restores the original **old** build instead of A. Output: `restored: old (expected A = "new")`.
- **Fix:** keep a monotonic sequence number in a small `90-kobra-ui.backups.json` index, or in each manifest, and select on that. Refuse to name a backup when the year is earlier than the build year, or warn and fall back to sequence numbers.

### 3. Important: backups are never pruned, there is no free-space preflight, and a failed `cp -a` leaks a partial backup (CONFIRMED by trace and repro)
- **Where:** `transaction.py:237-255` and `:403-413`.
- **Growth:** every deploy **and every rollback** adds a full app copy. L12 is 61 MB, plus the runtime `cache/` thumbnails that `moon.py:25` writes inside the app directory. Repro [3] left three full backups after one deploy and two rollbacks.
- **Space needed per deploy:** the tar (61 MB), the backup, and the staged tree, about 190 MB. Nothing checks for it.
- **ENOSPC during backup:** if `cp -a` fails mid-copy (`:250`), it raises before the stop, which is safe for the UI. But the partial `90-kobra-ui.bak-*` directory and its `.disabled` marker are never removed, because `cleanup()` only handles the stage and the work directory. `/useremain` stays full, which also hurts G-code uploads and the printer's own writes. The same leak happens when an interruption leaves `.kobra-ui-deploy-*/previous` or `interrupted-stage` (`:223-224,410-411`).
- **Fix:**
  - Preflight with `os.statvfs` that free space is at least the live size plus the unpacked package size plus a 64 MB margin.
  - On a pre-stop failure, `rmtree` the `created_backup` directory and remove its marker and any manifest `.tmp`.
  - After commit, keep only the N newest manifest-verified backups (N=3), never deleting the one just created or the one restored.
  - Exclude `cache/` from backups.
  - Report retained `.kobra-ui-deploy-*` directories on every run.

### 4. Important: the health check commits a build that crashes seconds after its first frame (CONFIRMED)
- **Where:** `transaction.py:357-362`. One second of stable readiness returns success.
- **Scenario (repro [1]):** a `main.py` that exits 3 s after logging its markers gets `deploy rc = 0`, and 4 s later there are 0 live processes.
- **What happens on the printer:** `moon.start_background()` only starts at the first frame (L12 `main.py:1425`), so Moonraker-driven crashes come after the check. The supervisor then crash-loops and, when idle, runs `touch .skip-once; reboot`. The result is an unannounced reboot into the stock screen after a "Healthy" report.
- **Fix:** require 10–15 s of continuous readiness with the PID unchanged, no new `app exited rc=` lines, and the supervisor PID alive.

### 5. Important: the health check does not prove the touch grab or a Home frame (CONFIRMED)
- **Where:** `transaction.py:24,349-354`.
- **Touch:** the KMS path checks the READY and KMS log lines and a `/dev/dri/card0` descriptor. Only the legacy path checks `/dev/input/event0`. A build whose `EVIOCGRAB` fails (`queued_pointer.py:68`) passes the check, and K3SysUi could still see the taps.
- **Home frame:** `first LVGL frame rendered:` is logged after `present(wait_all=True)`, which is good, but for **any** view. L12 logs a separate `home rendered` event (`main.py:1427-1428`) that the check ignores.
- **Fix:**
  - Require a `/dev/input/event0` descriptor on the main PID.
  - Have the app log an explicit `touch grabbed` line after the ioctl succeeds, and require it.
  - Require `first LVGL frame rendered: home` or `home rendered`.

### 6. Important (verify before ship): backups and the parked old tree live inside `apps/` with an inner `.enabled` (PLAUSIBLE)
- **Where:** `transaction.py:94-95,238,249`.
- **Current safety relies on:** Rinkhals letting a sibling `apps/<name>.disabled` override the copied inner `.enabled`.
- **Gaps:**
  - The repo has no `tools.sh` to confirm that precedence.
  - The fallback stub in `rk/files_3-…rinkhals-ui.py:82` checks only the inner `.enabled`.
  - The dry-run fixture does not model Rinkhals enablement.
- **If the precedence is wrong:** the next boot starts `90-kobra-ui`, `90-kobra-ui.bak-*` and `90-kobra-ui.new` together. That means several supervisors and `main.py` processes fighting over DRM master and the touch grab, crash-loop reboots, and no working UI.
- **Even if it is right:** every backup shows up in the Rinkhals Apps list, where an owner could enable one.
- **Fix:** keep the stage, the parked tree and the backups in a sibling directory on the same filesystem outside `apps/`, such as `/useremain/home/rinkhals/kobra-ui-backups/`. `renameat2` already works across directories (`:385-386`). At minimum, have the lead confirm `is_app_enabled` in `/useremain/rinkhals/.current/tools.sh` with a read-only `cat` first.

### 7. Important: the trial validates only a warm start; the cold-boot path is never exercised (CONFIRMED by reading)
- **Where:** in L12 `kobra-ui.sh`, `stock_paused && cold_takeover=0`. During the trial K3SysUi is already paused, so the boot-player, splash and handoff code (`boot_handoff.py`, `boot-player`) never runs.
- **Consequence:** a cold-path bug first shows at the next power-on, long after the commit.
- **Fix:**
  - Make a supervised idle reboot the README's last acceptance step, and keep the backup until then.
  - Optionally add `deploy.sh --verify-boot`, which checks the startup events after the reboot.

### 8. Minor: memory gate counts the deploy tool's own RSS and fails on a single sample (PLAUSIBLE)
- **Where:** `transaction.py:338-340`.
- **Problem:** CPython 3.11 plus this tool is about 10–15 MB that will not exist at boot. The printer runs at about 90 MB free and the app gates its own caches at 72 MiB, so one transient dip below 60 MiB rolls back a good build.
- **Fix:** add this process's `VmRSS` back, and decide on the minimum over the final stability window rather than on any single sample.

### 9. Minor: an SSH drop mid-trial kills the trial UI, and `say()` then fails with EIO and marks a good restore "could not be verified" (PLAUSIBLE)
- **Where:** `transaction.py:57-58,305-312,459-478`.
- **Why the UI dies:** `app.sh start` backgrounds the supervisor without `setsid`, so it shares the foreground process group of the operator's pty and receives the hangup SIGHUP.
- **What follows:** the restore runs, but `print` to the dead tty raises `OSError`. That sets `preserve=True`, leaves the new tree at `.new` (blocking the next deploy), and nobody sees the outcome.
- **Fix:**
  - Have `say()` write to `/useremain/tmp/kobra-deploy.log` and swallow tty errors.
  - Start the trial under `setsid`.
  - In the README, run the command as `nohup sh deploy.sh X > deploy.log 2>&1 &` followed by `tail -f deploy.log`.

### 10. Minor: the rollback preflight blocks the recovery it exists for (CONFIRMED by reading)
- **Where:** `transaction.py:116-126,182-191`.
- **Blocked cases:**
  - Rollback requires Moonraker `standby`. After any finished print the state stays `complete` (or `cancelled` or `error`) until a reset, and `standby` is required even with a dead Moonraker.
  - Rollback requires the live launch files and `.enabled` to be present, and `.skip-once` and `.disabled` to be absent. A live directory damaged by the old non-atomic `kdev.sh deploy`, a `.skip-once` left by a crash loop, or `stock-screen.sh`'s `disable_app` all make `rollback.sh` refuse.
- **Fix:**
  - For both deploy and rollback, accept `complete` and `cancelled` as idle. For rollback, also accept `error` and an unreachable Moonraker after a confirmation flag, and refuse only `printing` and `paused`.
  - In recovery mode, skip the launch-file and marker checks, which are only needed for the outgoing tree.

### 11. Minor: `stop()` treats a nonzero exit from `app.sh stop` as fatal even when every process is gone (PLAUSIBLE)
- **Where:** `transaction.py:314-319`.
- **Problem:** both the deployed `project/app/app.sh:40` and L12's `stop()` end with `[ -f stopped.raw ] && cat …`, so they exit 1 when `stopped.raw` is missing (for example, if ffmpeg failed). Every deploy then fails and rolls back. The UI stays safe, but the deploy is impossible.
- **Fix:** do what `restore()` already does: ignore the exit status when `processes()` is empty.

### 12. Minor: the trial inherits the operator's environment (PLAUSIBLE)
- **Where:** `transaction.py:306`.
- **Problem:** `PYTHONPATH`, `LD_LIBRARY_PATH`, `KOBRA_*` or `UI_NICE_START` left over from perf sessions can make the trial differ from a boot started by Rinkhals.
- **Fix:** build a minimal environment: PATH with the shim, HOME, TERM unset, and only the documented `KOBRA_*` keys.

### 13. Minor: the README is not usable by a non-expert owner (CONFIRMED)
- **Where:** `README.md:3,18-32`.
- **Problems:**
  - It uses jargon: "lead", "panel FIFO/queue", "release that lock under the panel rules".
  - It has no copy-paste `ssh`/`scp`/`mkdir -p /useremain/tmp/kobra-deploy` block.
  - It gives no free-space figure.
  - It does not say what success looks like (`Healthy main.py PID …`, exit 0).
  - It has no emergency recipe for `AUTOMATIC ROLLBACK COULD NOT BE VERIFIED` (`sh rollback.sh`, else `cd …/90-kobra-ui && sh app.sh start`, else reboot).
  - It does not say that a killed tool leaves the old app stopped until `app.sh start` or a reboot.
  - It does not warn about Finding 1.
  - It does not say how to delete old backups and tars safely.
  - The staging list at `:18` omits `stock-screen.sh`, although `:32` tells you to run it.
- **Fix:** rewrite the README as numbered owner steps with exact commands and expected output.

### 14. Nit: `stock-screen.sh` with no argument prints the same "Dry run" plan
- **Where:** `stock-screen.sh:3-8`.
- **Problem:** an owner who runs `sh stock-screen.sh` may believe the switch happened. The plan's "Rinkhals Apps manager" option is not reachable while the custom UI owns the panel.
- **Fix:**
  - Require `--dry-run`, or rename the script `stock-screen-howto.sh`.
  - Point to the shell commands first.
  - Note that `rollback.sh` refuses while the app is disabled.

### 15. Nit: the `reboot` shim relies on PATH lookup
- **Where:** `transaction.py:230-235`.
- **Problem:** a BusyBox ash built with `FEATURE_SH_STANDALONE` runs the applet first and ignores the shim. Its message also goes to `/dev/null`, because `app.sh` redirects the supervisor there, so the token at `:334` can never match.
- **Impact:** low, because the first `app exited rc=` already triggers the rollback.

## Must-fix before the first real deploy
- Findings 1 and 2: rollback-target selection.
- Finding 3: retention, space preflight and partial-backup cleanup.
- Finding 4: stability window.
- Finding 5: touch and Home proof.
- Finding 6: verify Rinkhals precedence, or move the trees out of `apps/`.
- Finding 13: README emergency and success steps.

Findings 7–12 can follow.
