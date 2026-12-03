# Kobra S1 Phases 0–1: Backup, Access and the Open Print Stack — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take the Kobra S1 Combo from stock firmware to open Klipper + Moonraker + ACEPRO + Spoolman, with an interim HelixScreen and no GoKlipper/gkapi/gkcam/cloud/K3SysUi running. Before any change, a verified backup and a rehearsed restore must exist.

**Architecture:**
- **Rinkhals** goes on once, from a USB stick. It is an overlay on the user partition; the stock system partitions, bootloader and MCU firmware are never written.
- **Everything after that is deployed over the LAN** from this repo by small scripts. Each script refuses to run while a print is active, keeps the last-good config, and rolls back automatically if Klipper doesn't come up.
- **Three independent safety nets:**
  - our deploy rollback;
  - vanilla-klipper's own `fallback-watch.sh`, which restores GoKlipper if Klippy isn't up in time;
  - reinstalling the stock `.swu` from USB, rehearsed in Task 3.

**Tech Stack:**
- Rinkhals (pinned `_test` build ≥ 20261119), vanilla-klipper 1.4.3, Kobra-S1/klipper-kobra-s1, Kobra-S1/ACEPRO, Moonraker.
- Spoolman in an LXC on Proxmox.
- OrcaSlicer, with a Python 3 stdlib post-processor.
- Bash + curl + ssh for device tools. Mac Python is blocked from the LAN by macOS Local Network permission, while curl and ssh are allowed.

**Spec:** `operations/2026-11-30-kobra-s1-open-printer/DESIGN.md` (rev 2, approved 2026-12-01).

All paths below are relative to `operations/2026-11-30-kobra-s1-open-printer/` unless they start with `/`.

## Global Constraints

- Printer `192.0.2.147`; Moonraker `:7125`; Rinkhals portal `:8090`.
- **Pin every version; never auto-update.** Rinkhals: one exact build ≥ 20261119 that contains the 11407 warm-reboot fix. Klipper fork commit `8d09e0c` or later, and ACEPRO commit `4f61299` or later, chosen at install and recorded.
- **Never write** the MCU firmware, the ACE firmware, the bootloader or the stock system partitions.
- **Never deploy while `print_stats.state` is `printing` or `paused`.**
- Units with a GC6609 extruder driver need `uart_address: 0`.
- Secrets go in the macOS Keychain only. No passwords or tokens in repo files or in command output.
- Phase 1 pass bar (verbatim):
  - 5 multi-color prints (≥ 2 over 2 h, **1 over 8 h**)
  - 1 forced runout end-to-end
  - 1 endless-spool switch
  - 1 cancel mid-tool-change
  - 1 pause/resume
  - 1 power cycle mid-print (recover or fail safe)
  - 1 G-code upload during a print
  - **zero MCU shutdowns**
  - CPU/RSS of every process logged idle + mid-print
- Runout behavior:
  - endless spool in `exact` mode;
  - otherwise pause; nozzle at print temperature for 10 min, then 140 °C; both heaters off at 60 min;
  - auto-resume 5 s after a spool is detected.
- Owner decision: if ACEPRO misbehaves, **stay open and debug; never fall back to Anycubic firmware** (print single-color meanwhile).

## Review Focus

1. **A deploy started mid-print.** It must refuse with exit 2 and touch nothing. Tested in Task 4.
2. **A config Klipper rejects, or Wi-Fi dropping mid-deploy.** The previous config must be live again within 60 s, and the upload must never leave a half-written config dir. Tested in Task 4.
3. **Runout while nobody is home for over an hour.** Heaters go off at 60 min, but **steppers stay enabled** so the print can resume without re-homing Z into the part. The design said "re-home and reheat"; holding position is the safer refinement. Tested in Task 7.
4. **G-code without M73, without tool changes, or swapping every layer.** The post-processor still writes a valid header (`mode none` / `every_layer`) and never corrupts the file. Tested in Task 5.
5. **A file whose material differs from the loaded slot, started from Orca rather than the screen.** It must pause **before heating**. Tested in Task 7.

---

## File Structure

```
operations/2026-11-30-kobra-s1-open-printer/
  VERSIONS.md                 pinned versions + sha256 of every image we install (Tasks 1, 6, 8)
  RUNBOOK.md                  recovery paths + device facts learned on the way (all tasks append)
  PASSBAR.md                  Phase 1 pass-bar log, one row per test (Task 11)
  .gitignore                  firmware/ dumps/ perf/
  tools/kobra.env             KOBRA_HOST, KOBRA_SSH, MOONRAKER, REMOTE_CFG_DIR
  tools/kobra-preflight       refuse unless reachable + idle
  tools/kobra-deploy          staged, backed-up, auto-rollback config deploy
  tools/kobra-perf.sh         runs ON the printer: /proc sampler → CSV
  tests/tools/run.sh          bash test runner with PATH-injected fakes
  tests/tools/fakes/{curl,ssh}
  tests/tools/test_preflight.sh, test_deploy.sh
  orca/kobra_swap_table.py    Orca post-processor (stdlib only)
  orca/profile-changes.md     exact Orca settings changed
  tests/orca/test_swap_table.py + fixtures/*.gcode
  printer-config/kobra_runout.cfg        runout policy macros
  printer-config/kobra_print_start.cfg   slot-mapping check before heating
  printer-config/moonraker-kobra.conf    [spoolman], [power] light, update_manager off
```

---

### Task 1: Record versions and fetch pinned images (no printer changes)

**Files:** Create `VERSIONS.md`, `RUNBOOK.md`, `.gitignore`.

**Interfaces:** Produces `VERSIONS.md`, with one table row per artifact: `name | version | source URL | sha256 | stored at`.

- [ ] **Step 1:** The owner reads the firmware version on the printer (Settings → About) and it is recorded in `VERSIONS.md`.
- [ ] **Step 2:** Download the stock `.swu` for that exact version, plus the newest Rinkhals `_test` build ≥ 20261119 whose release notes name the 11407 fix. Store them in `firmware/` (gitignored) and **also on the NAS**. Record sha256 (`shasum -a 256`).
- [ ] **Step 3:** In `RUNBOOK.md`, write the recovery ladder, cheapest first:
  - (a) `kobra-deploy` rollback;
  - (b) vanilla-klipper `fallback-watch.sh` → GoKlipper;
  - (c) disable Rinkhals at boot, using the mechanism documented for the pinned build (read it from the Rinkhals docs and write the exact steps);
  - (d) reinstall the stock `.swu` from USB;
  - (e) restore the eMMC dump (Task 3).
- [ ] **Step 4: Verify.** `shasum -a 256 -c` against the recorded sums passes for both images.
- [ ] **Step 5:** Commit `VERSIONS.md RUNBOOK.md .gitignore`.

### Task 2: Install Rinkhals from USB, lock down SSH

**Files:** Modify `RUNBOOK.md`, `VERSIONS.md`. Create `~/.ssh/config` entry `Host kobra`.

**Interfaces:** Produces the SSH alias `kobra` (key auth, user root), used by every later task.

- [ ] **Step 1:** Format the owner's stick FAT32/MBR, then copy the pinned build to `aGVscF9zb3Nf/update.swu`. Verify the sha256 on the stick.
- [ ] **Step 2:** With the printer idle, insert the stick and follow the on-screen update. Expected: the stock UI returns with Rinkhals present, and the portal at `http://192.0.2.147:8090` loads.
- [ ] **Step 3:** `ssh root@192.0.2.147` with the default credentials. Install a new ed25519 key, set a new root password (Keychain service `Kobra S1 - root`, generated by `security add-generic-password`, never echoed), and disable password login if the build's sshd supports it.
- [ ] **Step 4: Verify.**
  - `ssh kobra uname -a` works with the key.
  - Default-password login fails.
  - The stock GoKlipper still prints one small single-color calibration cube. This is the baseline that proves Rinkhals alone changed nothing.
- [ ] **Step 5:** Record the Rinkhals version (`cat` its version file; record its path) and the GoKlipper version in `VERSIONS.md`. Commit.

### Task 3: Full backup, and a rehearsed restore

**Files:** Modify `RUNBOOK.md`, `VERSIONS.md`. Create `dumps/` (gitignored, copied to the NAS).

- [ ] **Step 1:** List partitions: `ssh kobra 'cat /proc/partitions; ls -l /dev/block/by-name 2>/dev/null; df -h'`. Record them in `RUNBOOK.md`.
- [ ] **Step 2:** Stream each partition off-device, **reading only**: `ssh kobra "dd if=/dev/<part> bs=1M" | tee dumps/<part>.img | shasum -a 256`. In a second pass, `ssh kobra "sha256sum /dev/<part>"`. The two sums must match per partition. Prefer this read-only path over the unproven `recovery-tools` dump SWU; use the SWU only if `dd` can't read a partition.
- [ ] **Step 3:** Copy `dumps/` to the NAS and re-verify the sums there.
- [ ] **Step 4: Restore rehearsal.** Reinstall the stock `.swu` from USB.
  - Expected: stock firmware boots and prints the calibration cube.
  - Then reinstall the pinned Rinkhals (Task 2 Step 2) and confirm `ssh kobra` still works. If not, re-add the key; record whether the reinstall wiped it.
- [ ] **Step 5:** Test the Rinkhals skip mechanism from Task 1 Step 3(c) once. Expected: the printer boots plain stock. Remove the skip and confirm Rinkhals comes back.
- [ ] **Step 6:** Record in `RUNBOOK.md` what each restore step actually did and how long it took. Commit. **Phase 0 pass bar is met here.** Do not start Task 6 before it is.

### Task 4: Device tools: preflight, deploy with rollback, perf sampler

**Files:** Create `tools/kobra.env`, `tools/kobra-preflight`, `tools/kobra-deploy`, `tools/kobra-perf.sh`, `tests/tools/run.sh`, `tests/tools/fakes/curl`, `tests/tools/fakes/ssh`, `tests/tools/test_preflight.sh`, `tests/tools/test_deploy.sh`.

**Interfaces (produced):**
- `kobra-preflight` exits `0` when Moonraker answers and `print_stats.state` ∈ {`standby`,`complete`,`cancelled`,`error`}. It exits `2` when the state is `printing`/`paused`, and `3` when the printer is unreachable (curl timeout 5 s). It prints one reason line to stderr.
- `kobra-deploy <local_dir>`:
  1. runs preflight; any non-zero exit aborts and is propagated;
  2. `rsync`/`scp` to `$REMOTE_CFG_DIR.next` on the device;
  3. `mv $REMOTE_CFG_DIR → $REMOTE_CFG_DIR.bak-<UTC yyyymmddTHHMMSS>`, then `mv .next → $REMOTE_CFG_DIR`, in one ssh command;
  4. `POST /printer/firmware_restart`;
  5. polls `GET /printer/info` until `result.state == "ready"`, for up to 60 s.
  - On timeout: swap the backup back, restart, poll again, and exit `4` printing `ROLLED BACK: <state_message>`.
  - Keep the newest 5 backups.
  - `--dry-run` prints the plan and changes nothing.
- `kobra-perf.sh <interval_s> <out.csv>` runs on the printer under busybox `sh`. It appends `epoch,pid,comm,utime_delta,rss_kb` for every PID from `/proc/*/stat` and `/proc/*/status`.
- `tools/kobra.env`: `KOBRA_SSH=kobra`, `MOONRAKER=http://192.0.2.147:7125`, `REMOTE_CFG_DIR=` (filled in Task 6 Step 2).

- [ ] **Step 1: Write failing tests.** The `run.sh` harness prepends `tests/tools/fakes` to `PATH`. The fakes replay canned responses from `$FAKE_DIR` and log their argv to `$FAKE_DIR/calls`. Test cases:
  - `test_preflight_idle_ok`: state `standby` → exit 0.
  - `test_preflight_printing_refuses`: `printing` → exit 2, stderr contains `printing`.
  - `test_preflight_paused_refuses`: `paused` → exit 2.
  - `test_preflight_unreachable`: the fake curl exits 28 → exit 3.
  - `test_deploy_refuses_mid_print`: `printing` → exit 2, and `calls` contains **no** ssh line.
  - `test_deploy_happy_path`: info returns `ready` → exit 0; `calls` shows upload to `.next`, the atomic mv, and the restart, in that order.
  - `test_deploy_rolls_back`: info returns `error` until the backup is restored → exit 4; stdout contains `ROLLED BACK`; the last mv restores `.bak-`.
  - `test_deploy_upload_failure_leaves_live_config`: the fake ssh fails during upload → exit non-zero, and no `mv` of the live dir appears in `calls`.
  - `test_deploy_dry_run_changes_nothing`.
- [ ] **Step 2:** `bash tests/tools/run.sh`. Expected: all FAIL (tools missing).
- [ ] **Step 3:** Implement the three tools to the interfaces above (`set -euo pipefail`). Parse JSON with `jq` (the Mac has it); the on-device `kobra-perf.sh` needs no JSON.
- [ ] **Step 4:** `bash tests/tools/run.sh`. Expected: all PASS.
- [ ] **Step 5:** Against the real printer (Rinkhals + stock GoKlipper, idle): `tools/kobra-preflight` → exit 0. Copy `kobra-perf.sh` to the printer, run it for 60 s idle and read the CSV back. Expected: rows for every running process.
- [ ] **Step 6:** Commit.

### Task 5: Orca swap-table post-processor and profile changes

**Files:** Create `orca/kobra_swap_table.py`, `orca/profile-changes.md`, `tests/orca/test_swap_table.py`, and fixtures `tests/orca/fixtures/{single_color.gcode, sparse_swaps.gcode, every_layer.gcode, no_m73.gcode}`. Each fixture is a trimmed real Orca KS1 export of under 200 lines.

**Interfaces (produced; the Phase 2 screen app reads this):**
- The **first two lines** of the processed file, so the app only reads the first 4 KB despite large thumbnail blocks:
  - `; KOBRA_SWAP_MODE: none|sparse|every_layer`
  - `; KOBRA_SWAPS: <t_s>:<tool>:<layer>[,<t_s>:<tool>:<layer>...]` (empty after the colon when there are none; capped at 200 entries)
- `build_table(lines: list[str]) -> tuple[str, list[tuple[int,int,int]]]` returns `(mode, swaps)`.
  - Layer = count of `;LAYER_CHANGE` lines seen so far.
  - A swap = a line matching `^T(\d+)\s*$` whose tool differs from the current one. The first `T` before layer 1 sets the initial tool and is not a swap.
  - `t_s` = estimated total time minus the latest `M73 ... R<min>` × 60. Total time comes from Orca's `; estimated printing time (normal mode) = ...` comment.
  - Mode: `every_layer` if swaps occur on > 30 % of layers, `sparse` if any, else `none`.
- `main(argv: list[str]) -> int` rewrites `argv[1]` in place via a temp file + `os.replace` and returns 0. On any parse error it **leaves the file untouched**, prints the error and returns 0, so a slicer export never fails because of us.

- [ ] **Step 1: Write failing tests** (`python3 -m unittest`):
  - `test_single_color_mode_none`: mode `none`, swaps `[]`.
  - `test_sparse_swaps_times`: for the cable-clip-style fixture, swaps == the exact `(t_s, tool, layer)` tuples hand-computed from the fixture's M73 lines.
  - `test_every_layer_mode`.
  - `test_no_m73_uses_layer_only`: `t_s` is `-1` for every swap, and mode is still correct.
  - `test_header_is_first_two_lines` and `test_rest_of_file_byte_identical`.
  - `test_reprocessing_is_idempotent`: running twice yields one header, not two.
  - `test_parse_error_leaves_file_untouched`.
  - `test_cap_200_entries`.
- [ ] **Step 2:** Run `python3 -m unittest discover tests/orca`. Expected: FAIL.
- [ ] **Step 3:** Implement `orca/kobra_swap_table.py` (stdlib only).
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Edit the Orca KS1 printer profile (a user preset copied from the system one) and record each exact field in `orca/profile-changes.md`:
  - `disable_m73` off;
  - thumbnails `230x110/PNG, 380x180/PNG`;
  - post-processing script `/usr/bin/python3 "<abs path>/orca/kobra_swap_table.py"`;
  - machine start G-code calls `PRINT_START` with the params Task 7 defines.
  
  Slice the cable-clip test model and check that the first two lines of the output are the header.
- [ ] **Step 6:** Commit.

### Task 6: Install vanilla-klipper + ACEPRO (pinned), first open print

**Files:** Modify `VERSIONS.md`, `RUNBOOK.md`, `tools/kobra.env` (set `REMOTE_CFG_DIR`). Create `printer-config/` with the device's current config copied down as the baseline.

- [ ] **Step 1:** Preflight passes. Install the vanilla-klipper 1.4.3 Rinkhals app the way the pinned Rinkhals documents. Before first start, edit its `app.json`/install script so the Klipper fork and ACEPRO are checked out at **explicit commits** (the latest `dev` heads on install day, ≥ `8d09e0c` / ≥ `4f61299`). Record both SHAs in `VERSIONS.md`, and disable any pull-on-start.
- [ ] **Step 2:** Find the live config dir. Set `REMOTE_CFG_DIR`, then `scp -r` it to `printer-config/` and commit it as the baseline.
- [ ] **Step 3: GC6609 check.** Read the extruder driver section in the shipped config and the Klippy log. If the unit has a GC6609, set `uart_address: 0` and deploy with `tools/kobra-deploy printer-config`. Expected: Klipper `ready`, and `DUMP_TMC STEPPER=extruder` returns registers.
- [ ] **Step 4: Prove fallback-watch.** Deploy a deliberately broken `printer.cfg` with `--no-rollback`, a test-only flag that skips our rollback.
  - Expected: GoKlipper comes back by itself. Record how long that took in `RUNBOOK.md`.
  - Then restore with a normal deploy. Expected: `ready`.
- [ ] **Step 5: Bring-up checks, each recorded pass/fail in `RUNBOOK.md`:**
  - `G28`
  - probe accuracy (`PROBE_ACCURACY`, range < 0.02 mm)
  - `BED_MESH_CALIBRATE` 5×5
  - input shaper measure
  - runout sensor states
  - chamber light toggle
  - all fans
  - ACE: read slots, RFID colors, `T0`→`T1` swap by hand, dryer on/off
- [ ] **Step 6:** Print the calibration cube single-color, then the two-color cable-clip. Measure manual pressure advance (auto flow/PA is lost under vanilla) and save it in the config.
- [ ] **Step 7:** Commit `printer-config/`, `VERSIONS.md`, `RUNBOOK.md`.

### Task 7: Runout policy and pre-heat mapping check (Klipper macros)

**Files:** Create `printer-config/kobra_runout.cfg`, `printer-config/kobra_print_start.cfg`. Modify `printer-config/printer.cfg` (two `[include]` lines) and the Orca start G-code noted in `orca/profile-changes.md`.

**Interfaces (produced; the Phase 2 app reads them via `gcode_macro` variables):**
- `[gcode_macro _KOBRA_STATE]` variables:
  - `pause_reason`: `""|"runout"|"mapping"|"user"`
  - `runout_slot`: int, or -1
  - `saved_nozzle`: float
  - `standby_at`, `off_at`: epoch s
  - `heaters_off`: bool
  - `resume_at`: epoch s, or 0
- `KOBRA_RUNOUT SLOT=<n>`, the hook ACEPRO calls when endless spool finds no exact match:
  1. `PAUSE`;
  2. `SET_IDLE_TIMEOUT TIMEOUT=86400`, so steppers stay enabled and position is held;
  3. save the nozzle target;
  4. `UPDATE_DELAYED_GCODE ID=_KOBRA_STANDBY DURATION=600` (→ `M104 S140`) and `ID=_KOBRA_HEATERS_OFF DURATION=3600` (→ `M104 S0`, `M140 S0`, `heaters_off=True`).
- `KOBRA_RESUME`: cancel both delayed G-codes, `M190`/`M109` back to the saved targets, restore the idle timeout to its configured value, then `RESUME`. It is the only resume path the screen uses.
- `KOBRA_CHECK_MAPPING TYPES=<csv> COLORS=<csv hex> USED=<csv 0/1>` is called first in `PRINT_START`, before any heating. For each used tool it compares against the ACE slot state:
  - **pause** with `pause_reason=mapping` if the slot is empty, the material differs (case-insensitive exact), or the RGB distance is > 100;
  - otherwise continue.
- `KOBRA_SPOOL_INSERTED SLOT=<n>`: the hook ACEPRO fires when a slot detects new filament. If `pause_reason=="runout"` and `SLOT==runout_slot`, it feeds the slot, sets `resume_at=now+5` and schedules `UPDATE_DELAYED_GCODE ID=_KOBRA_AUTORESUME DURATION=5` (→ `KOBRA_RESUME`). Otherwise it does nothing.
- `KOBRA_WAIT`: cancels `_KOBRA_AUTORESUME` (the screen's "Wait" button).
- "Use another slot" (remapping a file color mid-print) is **not** in this plan. It goes in the Phase 2 plan, built on ACEPRO's tool mapping.
- Endless spool: ACEPRO's endless-spool option set to exact-match mode. Use the key and value from ACEPRO's README at the pinned SHA, and record the key in `RUNBOOK.md`.

- [ ] **Step 1:** From ACEPRO at the pinned SHA, read the runout hook name, the filament-inserted event (if ACEPRO has none, poll the slot status from a 1 s `delayed_gcode` loop that runs only while `pause_reason=="runout"`), the slot status object fields (material, color, empty) and the endless-spool option. Record them in `RUNBOOK.md`. They are the only names this task may assume.
- [ ] **Step 2:** Write the two `.cfg` files to the interfaces above. Shorten the delays to 20 s/40 s via a `_KOBRA_TEST` variable for Step 4 only.
- [ ] **Step 3:** `tools/kobra-deploy printer-config`. Expected: `ready` (the rollback covers a syntax error).
- [ ] **Step 4: Verify without printing** (bed and nozzle heated to 60/180 by hand, no file loaded):
  - `KOBRA_RUNOUT SLOT=2`. Expected: at 20 s the nozzle target is 140; at 40 s both targets are 0 and `heaters_off=True`; `idle_timeout` hasn't fired and steppers are still enabled (`M114` unchanged after 2 min).
  - `KOBRA_RESUME`. Expected: targets restored before `RESUME` runs.
  - Repeat `KOBRA_RUNOUT SLOT=2`, then `KOBRA_SPOOL_INSERTED SLOT=2`. Expected: resume starts about 5 s later.
  - Repeat again with `KOBRA_WAIT` within 5 s. Expected: still paused.
  - `KOBRA_SPOOL_INSERTED SLOT=1` (the wrong slot). Expected: nothing happens.
  - `KOBRA_CHECK_MAPPING` with a PETG type against a PLA slot → `pause_reason=mapping`, and no heater target was ever set.
  - The same call with matching values → returns without pausing.
  - Set the real delays back (600/3600).
- [ ] **Step 5:** Commit.

### Task 8: Remove Anycubic services, firewall, interim HelixScreen

**Files:** Modify `RUNBOOK.md`, `VERSIONS.md`. Create `printer-config/moonraker-kobra.conf` (light `[power]` device, `update_manager` disabled, `[spoolman]` filled in Task 9).

- [ ] **Step 1:** Record `ps w` and `netstat -tlnp` (or `ss`) before the change.
- [ ] **Step 2:** Disable gkapi, gkcam, the cloud client and VNC using the Rinkhals-supported mechanism (app toggles or its documented disable files). **Never delete stock files**: disabling must be reversible, and the method goes in `RUNBOOK.md`.
- [ ] **Step 3:** Install the stock HelixScreen Rinkhals app at a pinned version (recorded in `VERSIONS.md`). Expected: HelixScreen on the panel, and K3SysUi no longer in `ps`.
- [ ] **Step 4:** Add firewall rules for the LAN only, using whatever Rinkhals' kernel offers (iptables): accept 22, 7125, 80 and 8090 from `192.0.2.0/24`, drop them from everywhere else. Persist via a Rinkhals startup hook.
- [ ] **Step 5: Verify.**
  - `ps` shows none of GoKlipper/gkapi/gkcam/cloud/K3SysUi/VNC.
  - The ports list matches the expectation.
  - SSH and Moonraker still work from the Mac.
  - A reboot keeps all of the above.
  - `tools/kobra-preflight` → 0.
- [ ] **Step 6:** Commit.

### Task 9: Spoolman on Proxmox, Moonraker and Home Assistant wiring

**Files:** Modify `printer-config/moonraker-kobra.conf`, `RUNBOOK.md`.

- [ ] **Step 1:** Create a Debian LXC on `mainpve` (1 core, 512 MB, 4 GB disk, static IP recorded in `RUNBOOK.md`) and install Spoolman pinned to its latest release tag (recorded in `VERSIONS.md`), running as a systemd service on port 7912.
- [ ] **Step 2:** Add the four loaded spools to Spoolman (vendor, material, color, weights).
- [ ] **Step 3:** Set `[spoolman] server: http://<lxc-ip>:7912` and deploy. Expected: `GET /server/spoolman/status` shows connected; `SET_ACTIVE_SPOOL ID=<n>` works.
- [ ] **Step 4:** In Home Assistant, using the `codex` account per AGENTS.md: add the Moonraker integration (HACS) pointed at the printer. Expected: print state, progress, temperatures and the light switch appear as entities.
- [ ] **Step 5:** Commit.

### Task 10: KlipperPLR trial (time-boxed to one session)

**Files:** Modify `RUNBOOK.md`.

- [ ] **Step 1:** Check whether the `KlipperPLR` fork applies to the pinned Klipper SHA. If it doesn't merge cleanly, record **no-go** and stop. The power-loss screen then stays out of Phase 2.
- [ ] **Step 2:** If it applies: deploy, print the cube, cut power at layer 10, and boot.
  - Expected: either a correct resume, or a clean refusal with heaters off. Both count as "fail safe".
  - Record the result as go or no-go.

### Task 11: Phase 1 pass bar

**Files:** Create `PASSBAR.md` (table: `test | file | start | end | result | MCU shutdowns | notes`). Logs go in `perf/` (gitignored, summarized in `PASSBAR.md`).

- [ ] **Step 1:** Run `kobra-perf.sh 10` on the printer for 10 min idle, then for the whole of each print below. Copy each CSV down afterwards.
- [ ] **Step 2:** Run the pass bar from Global Constraints. Each item gets a row:
  - 5 multi-color prints, ≥ 2 over 2 h and 1 over 8 h;
  - a forced runout (cut filament at the ACE), checking the full Task 7 flow;
  - an endless-spool switch (two identical orange spools);
  - cancel during a tool change;
  - pause/resume;
  - a power cycle mid-print;
  - an upload of a 50 MB G-code from Orca during a print.
- [ ] **Step 3:** After every print, `grep -c "MCU 'mcu' shutdown\|Lost communication" klippy.log`. Expected: `0`. If it is non-zero, stop the pass bar and debug before continuing (owner decision: stay open).
- [ ] **Step 4:** Summarize CPU/RSS per process, idle vs printing, in `PASSBAR.md`. These are the Phase 2 baseline for the screen app's budget (≤ 20 MB, < 5 % CPU).
- [ ] **Step 5:** Commit. **Phase 1 is done only when every row passes.**

---

**Next plans, written once this one passes:**
- **Phase 2:** our LVGL screen app. Simulator first, consuming the `KOBRA_SWAPS` header and the `_KOBRA_STATE` variables defined here.
- **Phase 3:** boot independence + dead-man. Requires the out-of-band access, which the owner checks before that plan starts.
