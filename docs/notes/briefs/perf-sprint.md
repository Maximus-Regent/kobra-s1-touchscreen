# Speed sprint: shared brief for every sprint track

You are one of ~11 parallel Codex tracks in the lead's speed sprint for the Kobra S1 touchscreen app (Python + LVGL 9.3 cffi on a Rockchip RV1106: 1× Cortex-A7 @1.1 GHz, 218 MB RAM, no GPU, 800×480 panel at 76.22 Hz, rotated 180°). The target table is `/home/z/kobra/scratch/SPEED-BAR.md`. Read it, plus `/home/z/kobra/scratch/perf/BRIEF-COMMON.md` (safety, panel FIFO, memory, the kernel-crash hazard, how to quote numbers). Every rule there applies.

Paths: `/home/z/kobra` (WSL) == `C:\Users\<user>\kobra-s1`. Run Linux tools with `wsl -d Ubuntu-24.04 --cd ~ -- bash <script.sh>` and write .sh files rather than nesting quotes. `ssh kobra` works only from WSL.

## Code base
- Baseline (what's deployed): `/home/z/kobra/project/app/` (main.py, moon.py, kobra-ui.sh, app.sh, …). Never edit it in place.
- Finished track patches to read for context (each one is `scratch/perf/<track>/PATCH.diff` + REPORT.md):
  - render: retained screens
  - motion: one motion language
  - pipeline: KMS display, thumb cache, turntable. Its fix round is in progress and will publish a public `kms_display` API.
  - lvglbuild: tuned LVGL .so
  - bench: measurement harness
  - fx60-*: full-screen transitions
  - kernel: scheduler/memory recommendations
  - stockload: Anycubic stock-OS load
- **Integration tree:** the `integ` track is building `/home/z/kobra/scratch/integ/app/` (render + motion now, pipeline when its fix lands). When `/home/z/kobra/scratch/integ/READY` exists, base your FINAL patch on `integ/app` (export it as `PATCH-INTEG.diff`). Until then, prototype on a private copy under your own track dir.
- Own only the files and areas your brief names. If you must touch something owned by another track, keep the hunk minimal and list it under "cross-track hunks" in your REPORT.

## Panel time is the bottleneck (~16 agents share one printer)
- Do ≥90 % of your work on the host:
  - the host LVGL renderer at `scratch/design/host/`;
  - cProfile / tracemalloc / perf stat / valgrind on the host build;
  - the `perf-lab` track's deterministic cost harness (`scratch/perf/perf-lab/`) once it exists.
- Use the panel only for a final paired validation:
  - join the FIFO under your track name;
  - ≤ 8 min per hold, at most 2 holds total unless the lead approves more;
  - batch everything you need into one hold.
- Test copies run from `/useremain/tmp/<track>/`, never `/tmp` (tmpfs = RAM), and use `/tmp/<track>/app.pid` and `app.log`.
- Keep MemAvailable > 60 MB. Restore exactly one deployed app, then `rm -rf /tmp/panel.lock`.
- If K3SysUi is missing from `ps`, do not take the lock; tell the lead. The exception is an announced lead-authorized session.
- Never read `/proc/rknpu/*`. Never walk vendor `/proc` or `/sys` trees.

## Safety (non-negotiable)
- Use only the fake Moonraker on :7199 for interactions.
- On the real :7125 there must be no prints, cancels, heating, moves, homing, load/unload, dryer, deletes, G-code or reboots.
- Don't deploy to `/useremain/home/rinkhals/apps/90-kobra-ui/` (the lead deploys).
- Don't kill or SIGCONT K3SysUi. Don't touch Wi-Fi or Rinkhals files. Make no persistent printer changes.
- No git commits. No secrets in files.
- gklib (Klipper host, nice −5) must never be starved.

## Deliverables (in `/home/z/kobra/scratch/perf/<track>/`)
- `PATCH.diff` (or `PATCH-INTEG.diff` once integ is READY). It must apply cleanly, with new files included.
- `REPORT.md`, which starts with a table: metric | before | after | how measured (paired? panel or host?). Then: what you changed, risks, cross-track hunks and integration notes for the lead.
- Honest numbers only. Mark anything host-only or unmeasured as such.

## 18:47 update: integ READY now includes the full KMS pipeline
- `scratch/integ/app` is the new base. `main.py` SHA-256 is e88c9a56…; see `integ/SHA256SUMS`. It passed 65/65 on the panel.
- Already staged a panel run on the 18:23 base? Keep it. A paired base/candidate delta on 18:23 is still valid. Don't re-queue.
- Your FINAL `PATCH-INTEG.diff` must apply cleanly to the 18:47 tree. Re-run your host checks on it and re-run the perf-lab PARTIAL numbers if your hot path touches display/flush code, which KMS changed. In REPORT.md, give the base each number was measured on.
- Integ stacks the patches in a private merge candidate. If two tracks collide, the lead sends the conflict back to its owner.

## 19:22 update: wasted holds (MANDATORY before enqueueing)
Several holds have died on harness bugs: fixed 1 s readiness sleeps, a shell read-offset bug, a guard misclassifying a thread, a gesture that opened a modal. Every hold costs everyone about 8 minutes. Before you enqueue:
- Replace every fixed sleep with readiness polling: :7199 HTTP 200, app pid file, first flush/scanout. Poll every ≤250 ms, give up after 20 s, and abort cleanly.
- Dry-run the whole dispatch and runner path on the host against a fake lock dir and a slow-starting fake proxy. The dispatch script must be immutable and launched as a separate file, not read from a growing log.
- Don't inject touches unless your metric needs them. When you do, only use gestures proven safe on the host replay. Drag-outs are safe on L1+, not on the 18:23 base.
- ALSO: dry-run from the EXACT archive you will stage. Extract it into a fresh empty host directory and launch every Python entry point from there with `python3 -I`, so a missing module (e.g. moonwire.py) fails on the host, not on the panel.
