# Wave 3 — "make it even better" (common brief for every track)

Read this whole file first. Your track-specific task is in the message that sent you here.

## The product
A custom touchscreen OS ("Kobra screen", Python + LVGL 9 + native NEON/KMS helpers) for the owner's Anycubic
Kobra S1 Combo 3D printer. It was installed on the printer today (2026-12-03) and the owner's verdict was
"this shit smooth af". Now they want it pushed further: **higher-resolution objects (3D hero, ACE, thumbnails,
icons, faces), better responsiveness, and many small but impactful improvements.** The bar stays: a super
high-end, polished UI that feels like an iPhone / Bambu Lab H2 screen. Quality over quantity: one crisp change beats
three rough ones. Don't regress smoothness, memory, or safety.

## Source of truth: the private GitHub repo
- Repo `Maximus-Regent/kobra-s1-touchscreen` (private). Your task runs in **its own git worktree** of it, on a fresh
  checkout of `main`. Work only there. The main clone is `C:\Users\<user>\kobra-s1-repo` — don't edit it.
- Read first: `README.md`, `CONTRIBUTING.md` (branch names, CHANGELOG, PR template, squash-merge), `docs/ARCHITECTURE.md`,
  `docs/PERFORMANCE.md`, `docs/DESIGN.md`, `docs/RUNBOOK.md` (esp. "Testing on the hardware"), `tools/README.md`.
- Deliver as ONE pull request (one logical change) against `main`, from a branch named per CONTRIBUTING.
  - Fill in the PR template, and update `CHANGELOG.md` under `## [Unreleased]`.
  - Run `scripts/verify.sh`; if you changed `app/`, run `scripts/verify.sh --update` and commit the manifest.
  - Native code: rebuild with the `native/` scripts and update `native/SHA256SUMS`.
  - Binary assets go through Git LFS (`.gitattributes`).
  - Before you open the PR, rebase on the latest `origin/main`. Other tracks are merging in parallel; `app/main.py`
    is shared by many of them. Keep your diff to it small and surgical. No drive-by reformatting, renames or
    reordering.
  - Open the PR ready for review, not draft, with `gh pr create`. **Do NOT merge it.** A separate reviewer agent
    reviews and merges. If the lead sends you review findings later, fix them on the same branch.
- Never push to `main`. Never force-push anyone else's branch. No secrets in files, PRs or reports.

## Machine
- Windows 11 laptop (the Windows workstation) on the printer's LAN, with WSL Ubuntu-24.04 (user `z`, passwordless sudo, Python 3.12 +
  Pillow, clang-18). From PowerShell: `wsl -d Ubuntu-24.04 --cd ~ -- bash -lc '<cmd>'`; multi-line → write a `.sh`
  and run `wsl -d Ubuntu-24.04 --cd ~ -- bash <file>`. Windows paths are visible in WSL under `/mnt/c/...`.
- GPU: RTX 3060 Laptop 6 GB. Blender 5.3: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`.
  Chrome: `C:\Program Files\Google\Chrome\Application\chrome.exe`.
- Old working area (read-only reference, lots of history, tools and evidence): WSL `/home/z/kobra/` ==
  `C:\Users\<user>\kobra-s1\` (`scratch/`, `project/`). Don't edit anything there except your own
  folder `scratch/wave3/<your-track>/` (notes, evidence, screenshots, large scratch files).

## Test first on the host renderer (no panel needed)
A headless x86-64 build of the printer's exact LVGL renders the app pixel-identically to the panel:
- Read `/home/z/kobra/scratch/design/host/README.md`. Already built: `/home/z/design-host/liblvgl-host.so`,
  binding at `/home/z/design-host/pylv` (`KOBRA_HOST_LVGL=/home/z/design-host/pylv`), venv `/home/z/venv-design`.
- Host tests: `tools/tests/` (drive the real `App` with in-process fakes). Add a host test for what you change
  where it's sensible.
- Do layout, visual, functional and most timing work here. Attach host screenshots to your PR (commit them under
  `docs/media/` only if they're README-worthy; otherwise link or describe them).

## The real panel (shared, ONE screen, ~16 agents) — only if your track truly needs hardware
- **Gate:** if `C:\Users\<user>\kobra-s1\scratch\wave3\PANEL-CLOSED` exists, do NOT touch the printer at
  all (not even ssh). Work on the host and check again later. The lead removes that file when the panel opens.
- Printer: `ssh kobra` **from WSL only** (root@192.0.2.147). BusyBox: no pkill/pidof/rmdir; `timeout -t N`; integer sleep.
- Follow the lock + FIFO queue protocol, memory rules, kernel-crash hazards, "don't impersonate the deployed app"
  and polling budget in `/home/z/kobra/scratch/perf/BRIEF-COMMON.md` (sections "The panel is shared: lock it"
  onwards; its older "where you work" section is superseded by this file). Key points:
  - Lock `/tmp/panel.lock` (mkdir), queue `/tmp/panel.next`. Poll at most once per 45 s, with ONE ssh per check.
    Hold the panel ≤ 8 min, with everything prepared before you take it.
  - Run your copy from `/useremain/tmp/<track>/` against the fake Moonraker on :7199. Never use the real :7125
    for anything but reads. Your copy must use its own pid/log paths.
  - Always restore the deployed app afterwards (`sh app.sh start` in `/useremain/home/rinkhals/apps/90-kobra-ui/`),
    verify exactly one deployed `python main.py` owns the touchscreen, then release the lock.
  - Keep `MemAvailable` > 60 MB. Never read `/proc/rknpu/*` or walk `/proc/rk*`, `/sys`, debugfs.
- The stock UI (K3SysUi) has been **retired** by today's install; don't try to resume, kill or start it.
- **Never deploy** to `/useremain/home/rinkhals/apps/90-kobra-ui/` and never touch install/retirement markers,
  reboot holds, Wi-Fi or Rinkhals files. Never reboot the printer. The lead deploys after merges.
- Never start a print, heat, move, home, load/unload, run the dryer, delete files, or send G-code to the real printer.

## Budgets that every change must respect (measure, then quote numbers in the PR)
- Single Cortex-A7 core, ~90–100 MB `MemAvailable`, panel 800×480 at 76.22 Hz, rotated 180°.
- UI RSS ≈ 38 MB peak today. Any new cache must have a shed path in `memory_budget.py`'s adaptive policy.
- Home idle UI CPU ≈ 0.6 %. Keep it there.
- Rail tab release → settled ≈ 100 ms; press feedback ≈ 17 ms median. Don't regress them.
- Quote before/after only from back-to-back runs under identical conditions, and give the spread. Noise is large.

## Design system
`docs/DESIGN.md` and `docs/design/` define the tokens (spacing, radii, type scale, colours) and the motion
language (`app/ui_motion.py`). Use them. Text ≥ 18 px, touch targets ≥ 64 px, filled = tappable. Every state is
deliberate: no flashes, layout jumps or truncation.

## When you finish
Your final message must contain: PR URL, head SHA, a 5–10 line summary of the change with measured before/after
numbers, what you verified where (host or panel), anything you could not do, and risks. Also write it to
`scratch/wave3/<your-track>/REPORT.md`.
