# HANDOFF — Kobra S1 screen app: you are now the lead (moved from the owner's Mac)

You take over as **lead engineer / orchestrator** for the custom touchscreen app on the owner's Anycubic Kobra S1
Combo 3D printer. The owner closed their Mac; all work now runs on this machine (the Windows workstation). You have no other
context than this file and the files it points to — read them.

## 0. Machine
- Windows 11 laptop on the printer's LAN (192.0.2.156), never sleeps on AC. **Work inside WSL Ubuntu-24.04**
  (user `z`, passwordless sudo, Python 3.12 + Pillow, Docker Desktop available).
  From a Windows/PowerShell shell: `wsl -d Ubuntu-24.04 --cd ~ -- bash -lc '<cmd>'`; multi-line → write a .sh and
  run `wsl -d Ubuntu-24.04 --cd ~ -- bash <file>`.
- Files: WSL `/home/z/kobra/` == `C:\Users\<user>\kobra-s1\`:
  - `project/` — the project (was `operations/2026-11-30-kobra-s1-open-printer/` in the owner's repo):
    `app/` (main.py, moon.py, kobra-ui.sh, app.sh, app.json, fonts/), `DESIGN.md`, `RUNBOOK.md`, `VERSIONS.md`,
    `mockups/`, `plans/`, `model3d/`. (`firmware/` backups stayed on the Mac.)
  - `scratch/` — tools and working state: `kdev.sh` (`shot NAME` → PNG in `scratch/shots-app/`; `deploy` copies
    `project/app` to the printer and restarts it), `kfake.sh` (fake-printer harness), `ktouch.py`, `fakemoon.py`,
    `rk/` (Rinkhals sources: binding, lv_conf.h, Moonraker plugin kobra.py / mmu_ace.py, docs), `review/`
    (Fable's round-1 and round-2 review reports), `bak-v2/` (pre-round-2 code), `perf/` (performance push, below),
    `model3d-original-brief.md`.
  - `memory/kobra-s1-touchscreen-ui.md` — accumulated gotchas. Read it.
- Printer: `ssh kobra` (root@192.0.2.147, key auth, **from WSL only**). BusyBox (no pkill/pidof; integer sleep).
  Stock firmware 2.7.2.7 + Rinkhals; Moonraker :7125; panel 800x480 rotated 180°, touch `/dev/input/event0`.
  Deployed app: `/useremain/home/rinkhals/apps/90-kobra-ui/` (supervisor `kobra-ui.sh` pauses Anycubic's
  `K3SysUi`; `sh app.sh start|stop`). Logs `/tmp/kobra-ui.log`, `/tmp/kobra-ui.out`.

## 1. The owner
- Wants a polished, Bambu-Lab-like screen they can actually print with; now: **"feel like an iPhone", as close to
  60 FPS as possible**. Asked for **several Codex agents (GPT 6.2 Sol) doing the work with a few Opus reviewers
  watching them**, and said **"I need to burn my ChatGPT usage by end of day, go crazy"** — use Codex
  generously (gpt-6.2-sol, reasoningEffort xhigh, serviceTier priority).
- Wants the **3D printer model** (photoreal turntable) shown on the Home screen — Opus does design work, Codex
  sub-agents for grunt work.
- Style: iterate autonomously, few questions; **test on the real panel before claiming anything works**; impatient
  with untested/broken things; plain-language summaries. Pattern they like: reviewers (Fable/Opus) *report*,
  implementers fix, then verify.
- Never commit/push to git. No secrets in files/reports. Use they/them for the owner.

## 2. Current state (2026-12-02 ~14:20 EST)
- App v2 + all Fable round-2 fixes is **deployed and running**; `project/app/` == deployed == `scratch/perf/baseline/`.
  Verified on the panel: slot-sharing warning for multi-colour files, load/unload verification + separate `M104 S0`,
  dryer verification, persistent error card, info banner over the top bar, Tune stays open across state changes,
  2-line pause reason, `.3mf_temp` file name derivation, Files grid 2-line names, darker disabled buttons.
  Not yet verified on the panel: tap-during-redraw fix (`update_layout` before `screen_load`), wake on attention,
  stuck-startup buttons after 90 s, pending-start timeout message, Home hero during a pending start.
- **Never verified: a real print** (start/pause/resume/stop/complete/second start with Anycubic's UI frozen).
  Needs the owner at the printer — don't start one; leave it in your final report as the open item.
- Performance push: 5 Codex tracks were started on the Mac and stopped after ~15 min when the work moved; their
  partial work is in `scratch/perf/<track>/`. The bench track had built first tools (`perf/bench/README.md`);
  pipeline had probed the hardware (see its brief). Briefs to relaunch them are ready in `scratch/perf/briefs/`
  (`bench.md pipeline.md render.md motion.md lvglbuild.md`), all pointing at `scratch/perf/BRIEF-COMMON.md`
  (WSL notes, shared-panel lock protocol, fake-Moonraker harness, safety rules). Printer `/tmp` was cleaned, lock
  released, normal app running.
- 3D model: an Opus lead had built `project/model3d/` (procedural Blender scene, hero renders, 72-frame device
  turntable `device/kobra_combo/` 304×404 PNGs ×2 light variants + spool tint masks, `manifest.json`, Home mockup
  `mockup/home-v8.html`; see `model3d/README.md`). It was cancelled mid-run while possibly polishing; its original
  brief is `scratch/model3d-original-brief.md`. Mac-specific bits to port if you rebuild: `build_all.sh`
  (`B=/opt/homebrew/bin/blender`), `blender/compare.py` (macOS Chrome path), Cycles device in `blender/kobra/rig.py`
  (Metal → OptiX/CUDA; this laptop has an RTX 3060 Laptop GPU 6 GB). Blender 5.3 is installed at `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` (the model was made with 5.2 on the Mac; check it opens/builds cleanly), Chrome at `C:\Program Files\Google\Chrome\Application\chrome.exe`. Install anything else you need (winget on Windows, apt in WSL).

## 3. Your plan
1. **Relaunch the five Codex tracks now, in parallel**, on this machine with `delegate_task` (provider codex,
   model gpt-6.2-sol, options reasoningEffort=xhigh, serviceTier=priority, this machine's project), task text =
   the contents of `scratch/perf/briefs/<track>.md`. Tell bench to announce tools early.
2. **3D model track**: launch an Opus lead (claude-opus-5-5, effort high) to verify/finish `model3d/` against its
   original brief (realism check vs `model3d/refs/` photos, the device turntable deliverable and manifest), porting
   the build to this machine only if re-rendering is needed; it may use Codex sub-agents for grunt work. The Home
   screen integration (turntable with swipe-to-rotate + slow auto-rotate, spool tint by real slot colours, light
   on/off variant) must respect the perf budget — coordinate with the motion/pipeline findings (PNG decode cost,
   image cache, small dirty area).
3. **Opus reviewers watching**: as each Codex track finishes, launch an Opus reviewer (claude-opus-5-5, effort high,
   report-only) that reads the track's PATCH.diff/REPORT.md, re-measures key claims on the panel (lock protocol!)
   and reports issues ranked; then send the findings to a new Codex fix round for that track. Repeat until clean.
4. **Integrate** all accepted patches (+ the 3D Home hero) into `project/app/`. Resolve conflicts carefully (render
   + motion + pipeline all touch main.py). Test on the panel with the fake harness (`kfake.sh`) through every
   screen and state (home, filament, files incl. paging/scroll, start + slot picker, controls both tabs, settings,
   print/paused/done/error/offline/startup), measure with the bench tools, check RSS/CPU (printer has ~90 MB free),
   zero tracebacks in `/tmp/kobra-ui.log`.
5. **Deploy**: back up the deployed dir first
   (`ssh kobra 'cp -a /useremain/home/rinkhals/apps/90-kobra-ui /useremain/home/rinkhals/apps/90-kobra-ui.bak-$(date +%Y%m%d%H%M)'`),
   then `bash scratch/kdev.sh deploy` (normal mode), confirm it comes up, run a final **Opus "feel test" review**
   on the deployed build (report-only), fix, redeploy. If anything regresses badly, restore the backup.
6. Update `project/RUNBOOK.md` (v2/v3 changes, perf architecture, how to run the bench, touch-dedupe gotcha below)
   and `memory/kobra-s1-touchscreen-ui.md`. Then report to the owner in plain language: what got smoother (with
   measured numbers), what's on screen now, what wasn't possible on this hardware, and that the supervised real
   print is still pending. Mention that the code now lives on the Windows workstation at `C:\Users\<user>\kobra-s1\project`
   and must be synced back to the Mac repo (`operations/2026-11-30-kobra-s1-open-printer/`) later.

## 4. Safety (real machine)
- Agents test interactions only against the fake Moonraker on :7199 (forwards reads, swallows POSTs). Against the
  real :7125: no prints, cancels, heating, moves, homing, load/unload, dryer, deletes, G-code or reboots — light
  toggle only (toggle back). Only you deploy to `/useremain/home/rinkhals/apps/90-kobra-ui/`, after verification.
- Don't touch Wi-Fi, K3SysUi (never kill/CONT it), or Rinkhals files. Watch printer RAM.
- If the printer becomes unreachable or the screen stays broken: restore the backup / `app.sh start`, and report.

## 5. Gotchas that cost time before
- K3SysUi launches wpa_supplicant/udhcpc: pausing it before Wi-Fi is up kills Wi-Fi (supervisor waits for it).
  K3SysUi can't repaint after SIGCONT; going back to the stock screen = `.skip-once` + reboot.
- `lv.obj` children are CLICKABLE by default (box() removes it); LVGL event codes PRESSED=1, PRESS_LOST=3,
  LONG_PRESSED=8, CLICKED=10, RELEASED=11.
- Kernel evdev drops ABS values equal to the previous one and LVGL's evdev starts at (0,0): the first touch after
  app start at the same pixel read as a corner tap. Fixed by `reset_touch_axes()` (writes an X/Y=-1 frame). Keep it.
- Rinkhals `MMU_*` handlers swallow the rest of a multi-line script (shlex split) — send `M104 S0` etc. separately;
  they also report success on failure — verify via `mmu.gate` / dryer status.
- Moonraker doesn't list `.gcode.3mf`; the app scans the gcodes dir itself. Files received while the clock read
  1970 sort by the `MMDD-HHMM-` name prefix.
- `ktouch.py` must write whole frames per write(); copy it to `/tmp/` again after any printer reboot.

## 6. Added by the owner: graphics must be "senior designer level good"
High priority. Covers the 3D printer model and renders on the Home screen and every UI visual.
- **Dedicated design track.** An Opus design lead owns visual quality; Codex agents do the production work.
  - **3D turntable:** photoreal and accurate to the real machine (compare against `model3d/refs/`).
    - Product-photography lighting and materials.
    - Clean anti-aliased edges on pure black, no banding or halos, correct spool tint compositing.
    - Sharp at 1:1 on the panel.
    - Re-render on the RTX 3060 with Blender 5.3 if needed.
  - **UI visuals:** typography hierarchy, spacing rhythm, alignment, icon consistency, colour and contrast, all
    interaction states, thumbnails, dialogs, toasts and error cards, empty states. Target: flagship-product
    consistency (Bambu Lab X1/H2 screen, iOS). DESIGN.md rules still apply.
- **Judge on real panel screenshots, not mockups.**
- **Gate before the final deploy:** an independent Opus reviewer, acting as a senior product designer
  (report-only), critiques every screen and the hero frames. Fix and repeat until it signs off.
- **Keep the smoothness budget.**
- **The final report** includes before/after screenshots.

## 7. Overall bar from the owner: "a super high-end, polished UI"
This is the acceptance criterion for the whole project.
- **One coherent product.** One motion language (easing, durations, press response) and one visual system
  (spacing, radii, type and colour tokens). The 3D hero should feel native to the UI.
- **Every state deliberate.** No flashes, no layout jumps, no truncation in normal use, no half-drawn frames.
  Waking from dim and the first frame after boot should look clean.
- **Quality over quantity.** Cut whatever can't be made premium.
- **Final sign-off.** Two report-only reviews, repeated until both say the UI is there:
  - the senior-designer Opus review;
  - a Claude Fable end-to-end polish and usability walkthrough on the panel, using the fake harness.

## 8. Owner: images must be very high resolution and look like real objects, with sharp textures
- **Real materials.** Model real surface detail: brushed or anodised aluminium, matte-textured shell plastic,
  smoked glass with true reflections, the textured PEI plate, wound filament strands with sheen, screws, vents,
  the ACE lid and tray, and the PTFE tubes. Use 2–4K or procedural textures with bump or normal maps; no flat CG
  plastic.
- **Sharp on the panel.** Render at 2–4× the final size with enough samples and denoising that doesn't smear
  detail. Downscale with Lanczos, apply light sharpening, and deliver lossless output. Verify pin-sharpness at 1:1
  on the panel (about 217 PPI) via panel screenshots. Make the hero as large as the layout allows.
- **Thumbnails and icons.** Use the largest embedded thumbnail, downscaled, never upscaled. Icons must be crisp.
- **Memory.** About 90 MB of RAM is free and all frames decoded would be about 70 MB. Plan frame count, size and
  a decode/LRU/raw-cache strategy with the pipeline and motion tracks, and measure RSS.
- **Evidence.** The final report includes 1:1 panel crops of the hero and of a thumbnail.
