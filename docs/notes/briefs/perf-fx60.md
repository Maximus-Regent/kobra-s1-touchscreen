# fx60 — full-screen slide and fade transitions at 60 FPS (owner request, 2026-12-02 evening)

Owner: "I think we can get full-screen slide or fade animations to 60 fps with enough optimization."
Three Codex agents attack it in parallel with different techniques; the lead picks the winner (or combines).

## Hardware facts (verified by the lead)
- Rockchip RV1106, 1× Cortex-A7 @ 1.104 GHz (NEON, VFPv4), 218 MB RAM, no 3D GPU. Our UI process gets
  roughly half the core at idle (Anycubic's stack runs at higher priority; never starve gklib/Klipper).
- Display: rockchip-drm (`/dev/dri/card0`, `renderD128`), VOP @ ff990000, panel 800×480 DPI, pixel clock 31.25 MHz,
  820×500 totals ≈ 76 Hz refresh. fbdev `/dev/fb0` is one XRGB8888 page (3,200-byte stride, 1,536,000 bytes).
  The panel is mounted upside down: the app renders with software 180° rotation. Pipeline track found the only DRM
  plane has no rotation/reflection property (read perf/pipeline/REPORT.md for what else it found).
- RGA2e 2D accelerator: `/dev/rga` (driver module `rga3`, v1.2.25, IOMMU), core clock 396 MHz, unused so far.
  `/dev/rk_dma_heap` exists for DMA buffers. The `rga` track (perf/rga/) is building RGA access for the flush path —
  read its folder and reuse, don't duplicate.
- LVGL 9 via Rinkhals' cffi binding; tuned LVGL build available (perf/lvglbuild/, full redraw 32→21 ms).
  Toolchain for ARM uclibc builds: see perf/lvglbuild/REPORT.md + build.sh (cache may be at /home/z/lvglbuild-work/).

## The target
A full-screen (or full content-area, 696×480 right of the 104-px rail) transition between two UI screens:
(1) horizontal slide (iOS push/pop, ~300 ms, ease-out) and (2) cross-fade (~200 ms), at a sustained 60 FPS as
actually scanned out (no tearing, no dropped frames) — or as close as the hardware allows, with honest numbers.
Touch must stay responsive: a tap during or right after a transition is never lost; the transition can be
interrupted/finished early. Memory: two full-screen 32-bpp snapshots = 3 MB — fine; don't exceed ~8 MB extra.
Use the motion track's MOTION TOKENS (perf/motion/REPORT.md) for easing/durations.

## Measuring 60 FPS honestly
The bench framebuffer sampler at 120 Hz cannot prove 60 FPS. Timestamp every presented frame (time the
copy/blit/flip completed, plus DRM vblank sequence/timestamps if you use KMS: drmWaitVBlank / page-flip events),
report per-transition: frames presented, frame-interval median/p95/max, dropped vblanks, CPU time per frame,
and a tearing check (e.g. sample a column/row region at high rate during the slide, or use vblank-synced flips).
Back-to-back A/B in one panel slot (see "Quoting numbers" in BRIEF-COMMON.md). Also report the cost of
preparing the incoming screen (rendering it offscreen) — the transition can't start before it exists.

## Rules
Everything in /home/z/kobra/scratch/perf/BRIEF-COMMON.md applies (WSL usage, panel lock + FIFO queue, memory rules,
test copies use /tmp/<track>/app.pid + app.log, safety). Work only in /home/z/kobra/scratch/perf/<your-track>/.
Prototype first as a standalone demo on the panel (two static screenshots of real app screens are fine as
content: `bash /home/z/kobra/scratch/kdev.sh shot NAME` or scratch/design/after-proto/r3-*.png), then show it
inside a copy of the app (switching two rail tabs) with the fake Moonraker. Deliver: code + build scripts,
PATCH.diff vs /home/z/kobra/scratch/perf/baseline/ (or vs the render track's version if you build on retained
screens — say which), REPORT.md with the numbers and evidence (video-like frame timestamp logs), risks.
Kernel-driver work (DRM/RGA): only while the printer is idle (print_stats.state standby/complete); small tests
first; if dmesg shows errors or anything hangs, stop, restore, report — never reboot yourself, tell the lead.
