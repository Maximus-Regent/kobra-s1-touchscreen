# Embedded-Graphics Architecture Advice: Tear-Free 60+ FPS Full-Screen Transitions on Anycubic Kobra S1 (RV1106)

**Scope**: Independent report-only technical analysis of the Kobra S1 display/transition pipeline (`pipeline`, `lvglbuild`, `motion`, `render`, `rga`, `fx60-kms`, `fx60-rga`, `fx60-neon`, `stockload`, `bench`). No project files edited; printer untouched.

---

## Executive Summary & Headline Recommendation

1. **Primary winning architecture: RGA2e Hardware Compositing + Double-Buffered KMS Page Flips (`fx60-rga` approach, refactored), running at native 76.22 Hz (13.12 ms/vblank) rather than 60-on-76 Hz**, integrated on top of **`render` (retained roots) + `lvglbuild` (NEON LVGL)**.
   - RGA2e is the **only** mechanism on this SoC that executes **both** stationary-rail content-area slides (`696×480`), full-screen slides (`800×480`), **and** true A→B cross-fades in hardware at **~1.7–3.8 ms DMA time and <0.3 ms CPU/frame (~2% of the single Cortex-A7 core)**.
   - On a single core where `gklib` (`nice -5`), `uvcvideo`, `mjpg_streamer`, and Moonraker can consume 40–60% of the CPU in bursts, keeping compositor CPU under **0.3 ms/frame** (vs. **3.0–4.2 ms/frame** for NEON fade) is the decisive factor for avoiding dropped vblanks and never starving Klipper or touch.
2. **Do NOT throttle to 60 Hz on a 76.22 Hz panel.** Your panel timing (`31.25 MHz / (820 × 500) = 76.220 Hz`, `13.120 ms` period) makes 60 Hz mathematically impossible without a `1-1-1-2` / `1-1-1-1-2` pulldown beat (a visible `26.24 ms` double-hold every ~4th frame). Both `fx60-neon` and `fx60-rga` currently build this judder into their schedulers. Target **native 76.22 Hz** (`22` vblanks = `289 ms` slide, `17` vblanks = `223 ms` fade), which is *smoother* than 60 Hz and completely judder-free.
3. **Keep NEON CPU compositing (`fx60-neon`, fixed) as the automatic runtime fallback** (if CMA pool is too small or RGA fails) — it can sustain 60–76 Hz slides (~1.8–2.1 ms CPU) and marginal-to-good fades (~3.0–3.8 ms CPU), with higher preemption jitter.
4. **Skip VOP `SRC_X` panning (`fx60-kms`) for the main product** unless RGA2e hits an unresolvable kernel blocker or CMA is plentiful *and* you only want full-screen (moving-rail) push/pop slides. With a single VOP plane (`VOP0-win1-0`), KMS cannot keep the 104-px rail anchored during a pan and cannot cross-fade two images at all; dynamically allocating a 3.07 MiB contiguous CMA pan buffer per tap also risks CMA stalls/`ENOMEM`.
5. **The biggest threat to "iPhone feel" is NOT the compositor loop — it is the 100–800 ms offscreen preparation stall before frame 1.** All three `fx60-*` tracks are currently built on `baseline` (full widget tree rebuilds: `62–788 ms`), not `render` (`1.0 ms` retained roots) + `lvglbuild` (`12.9 ms` unrotated full redraw). Combining `render` + `lvglbuild` + RGA drops tap-to-frame-1 to **~18–25 ms (~1.5 vblanks)**.

---

## 1. Quantitative Comparison of Approaches & Back-of-Envelope Budgets

### Verified Hardware Baseline
- **CPU**: 1× ARM Cortex-A7 r0p5 @ 1.104 GHz (NEON + VFPv4-D32), 218 MB total RAM (~65–85 MB `MemAvailable`), 16-bit internal SIP DDR3L (RV1106 class, typically ~3.6–4.2 GB/s theoretical peak; **measured Cortex-A7 streaming copy rate** from `pipeline/REPORT.md` and `rga/results/first/session.log`: `1.536 MB` read + `1.536 MB` WC write = `3.072 MB` in **2.20 ms** → **~1.40 GB/s aggregate** / ~700 MB/s one-way).
- **VOP (`ff990000.vop`, verified in `fx60-kms/evidence/inventory.log`)**:
  - **1 active CRTC (`crtc-0`), 1 DRM plane (`plane[55]: VOP0-win1-0`)**, `zpos` fixed `[0,0]`, **no rotation/reflection property**.
  - Formats: `XR24, AR24, XB24, AB24, RG24, BG24, RG16, BG16`; panel bus: **`RGB666_1X18`** (18-bit DPI).
  - Plane properties: `SRC_X/Y/W/H`, `CRTC_X/Y/W/H`, `alpha [0..65535]`, `pixel blend mode`, `INPUT_WIDTH/HEIGHT [0..1280]`, `OUTPUT_WIDTH/HEIGHT [0..1280]`.
  - Mode: `800×480p76`, `clk = 31,250 kHz`, `htotal = 820`, `vtotal = 500` → **`76.220 Hz` (`13.120 ms`/vblank)**.
  - Constant VOP scanout DDR read load: `800 × 480 × 4 B × 76.22 Hz` = **`117.1 MB/s`** (~3% of DDR peak).
- **RGA2e (`/dev/rga`, driver `rga3` v1.2.25, hw v3.3.87975, 396 MHz)**:
  - **CRITICAL CORRECTION TO BRIEF**: RV1106 RGA2e has **NO IOMMU and NO RGA-MMU** (`rga2e_1106_data.mmu = RGA_NONE_MMU` in `rga/.reference/luckfox/rga_hw_config.c:302–326`). All buffers MUST be physically contiguous (CMA via `/dev/rk_dma_heap/rk-dma-heap-cma` or RV1106 DRM dumb buffers).
  - 2 input channels (`src0`, `src1`) + 1 output (`dst`), hardware 90/180/270° rotation, hardware Porter-Duff alpha blending with per-pixel and/or global alpha, `min_size = 2×2`, `byte_stride_align = 4`.
  - Theoretical pixel pipeline rate at 396 MHz: ~1 px/cycle → `384,000 px / 396 MHz = 0.97 ms` floor; actual wall time is DDR-AXI burst bound (~1.2–1.8 GB/s effective DMA bandwidth; *unverified on this exact board until `rga`/`fx60-rga` completes its panel run*).
- **Frame sizes (32-bpp XRGB8888)**:
  - Full screen `800×480`: **`1,536,000 B` (`1.465 MiB`)**.
  - Content area `696×480` (excluding 104-px rail): **`1,336,320 B` (`1.274 MiB`, 87%)**.

### Per-Frame Cost Matrix (at 60 Hz vs. Native 76.22 Hz)

| Approach | Operation (Content `696×480` / Full `800×480`) | DDR Traffic / Frame (excl. 117 MB/s VOP) | DDR Bandwidth @ 60 Hz / 76.2 Hz | Est. Wall Time / Frame | Est. CPU Time / Frame (% of 1 core @ 76.2 Hz) | Stationary Rail? | True A→B Cross-Fade? | Extra RAM / CMA |
|---|---|---|---|---|---|---|---|---|
| **A. VOP Pan (`fx60-kms`)** | Full-screen slide (`SRC_X` pan on `1600×480`) | **0 MB** | **0 / 0 MB/s** | **~0.2 ms** (ioctl) | **~0.1–0.3 ms (~1–2%)** | **No** (1 plane pans rail too) | **No** (1 plane only blends vs. solid CRTC `BACKGROUND`) | +3.0 MiB CMA (wide FB) |
| **B. NEON CPU (`fx60-neon`)** | Slide (1R + 1 WC W, pre-rotated) | 2.67 / 3.07 MB | 160–184 / 204–234 MB/s | 1.8–2.2 ms (median) | **1.6–2.1 ms (~12–16%)** | **Yes** | — | +1.5 MiB cached RAM (incoming) + 3.0 MiB KMS |
| **B. NEON CPU (`fx60-neon`)** | Cross-fade (2R + 1 WC W + NEON MAC) | 4.01 / 4.61 MB | 241–276 / 306–351 MB/s | 3.0–4.2 ms (median; less w/ dirty-row skip) | **2.9–4.2 ms (~22–32%)** | **Yes** | **Yes** | Same as above |
| **C. RGA2e + KMS (`fx60-rga`, refactored)** | Slide (2 rects batched in 1 RGA job) | 2.67 / 3.07 MB | 160–184 / 204–234 MB/s | **~1.7–2.5 ms** (DMA)* | **~0.15–0.3 ms (~1–2%)** | **Yes** | — | 6.0–7.5 MiB total CMA (incl. 2 KMS pages) |
| **C. RGA2e + KMS (`fx60-rga`, refactored)** | Cross-fade (1-pass `src0 + src1 → dst`) | 4.01 / 4.61 MB | 241–276 / 306–351 MB/s | **~2.2–3.8 ms** (DMA)* | **~0.1–0.2 ms (~1%)** | **Yes** | **Yes** | Same as above |

*\*Flagged uncertainty: RGA2e DMA wall times are estimated from 396 MHz clock + typical RV1106 16-bit DDR3L DMA throughput (1.2–1.8 GB/s). Exact ms must be read from `fx60-rga/demo.py` and `rga/kms_panel.py` once they get a panel slot.*

### Why Memory Bandwidth Is NOT the Bottleneck — Single-Core Preemption Is
- Even a worst-case full-screen 76.2 Hz cross-fade uses `351 MB/s + 117 MB/s (VOP) + ~20 MB/s (camera/system) ≈ 488 MB/s` — **well under 15–25% of RV1106 DDR3L bandwidth**.
- The real killer on this printer is **CPU preemption tail latency on 1 core at `nice +10`**:
  - In `rga/results/first/session.log:6`, a **2.2 ms CPU** fused copy spiked to **8.18 ms wall** even with no Moonraker/UI active.
  - In `stockload/REPORT.md:13–24`, `gklib` (`nice -5`, ~8% idle, higher during prints) + `uvcvideo` (~5% high-prio kworker) + `mjpg_streamer` (~2%, `nice 0`) + Moonraker (~8%, `nice 0`, bursty on JSON/file scans) routinely preempt a `nice +10` UI process for **5–12 ms** at a time.
  - Under NEON fade (`3.5 ms` CPU needed per `13.12 ms` vblank), a single 10 ms preemption burst forces a missed vblank (`26.24 ms` stall). Under RGA2e (`0.2 ms` CPU needed per `13.12 ms` vblank), the hardware DMA finishes *concurrently* while `gklib`/`uvcvideo` own the CPU — the UI thread only needs 0.2 ms to submit the flip before vblank.

### Main Failure Modes by Approach
- **VOP Pan (`fx60-kms`)**:
  1. **Hardware rejection or DMA misalignment**: `inventory.log` reports `INPUT_WIDTH: [0, 1280]`. A `1600×480` FB may fail `vop_plane_atomic_check`, or odd `SRC_X` (`1, 2, 3`) may pass `TEST_ONLY` while VOP DMA silently aligns to 16/64 bytes and glitches visually (must verify visually/optically, not only via `TEST_ONLY`).
  2. **Cannot anchor the 104-px rail** (1 plane only) and **cannot cross-fade A→B**.
  3. **Per-transition 3.07 MiB CMA alloc/free** risks CMA fragmentation `ENOMEM` and page-migration stalls.
- **NEON CPU (`fx60-neon`)**:
  1. **Preemption-induced dropped vblanks** during cross-fade (especially while printing or during Moonraker 1 Hz / 30 s polls).
  2. **Thermal/CPU contention** with LVGL/touch/Moonraker on 1 core.
  3. **Synchronous cancel stalling touch** (see §3 and §5).
- **RGA2e (`fx60-rga`)**:
  1. **CMA pool exhaustion**: Every RGA buffer needs contiguous CMA. Must verify `CmaTotal` / `CmaFree` in `/proc/meminfo` (and `/proc/rk_dma_heap/alloc_bitmap`) while camera + K3SysUi + UI are all resident.
  2. **Cache coherency / format pitfalls** on 5.10 vendor kernel (detailed in §4).
  3. **Per-transition prep overhead** if redundant copies/rotations aren't removed (detailed in §5).

### Recommendation & Ace-in-the-Hole
- **Build the production compositor on RGA2e + 2-page KMS flips at native 76.22 Hz**, with **NEON + 2-page KMS** as automatic fallback if RGA init/CMA allocation fails.
- **Only consider VOP Pan** as an optional extra if `demo.py smoke` passes cleanly *and* you want a zero-DMA full-screen push/pop (e.g., Browse ↔ Print) — and only if you have 3 MiB CMA to pre-allocate permanently. Otherwise, RGA2e already solves *all* transitions uniformly for less CMA.
- **Bandwidth/CMA Ace-in-the-Hole (`RGB565` + RGA dither)**: `inventory.log:7` shows the physical DPI panel is **`RGB666_1X18`** (6-bit/channel) and VOP natively supports **`RG16` (`RGB565`)**. Keep `XRGB8888` by default to avoid banding on subtle dark-UI surfaces (per `PRODUCT-BAR.md`), but if CMA ever proves too tight (<8 MiB free), moving scanout/snapshots to `RGB565` (with RGA2e's hardware `RGA_DITHER`) halves every buffer and DDR transfer (`768 KB/page`, 4 buffers = `3.0 MiB` total).

---

## 2. Cheapest Correct Way to Handle 180° Rotation Across the Whole Pipeline

**Core principle**: Never rotate during LVGL widget rendering, never rotate per-frame on CPU inside a transition loop, and **never rotate twice**.

### Optimal Buffer & Rotation Layout (RGA2e Unified Pipeline — 4 Buffers, 6.0 MiB Total)
Today `pipeline` + `fx60-rga` hold **6 full-screen buffers (~9.0 MiB)**: LVGL draw buf (1.5 MiB) + `pipeline.shadow` (1.5 MiB) + 2× KMS pages (3.0 MiB) + 2× RGA CMA snapshots (3.0 MiB), and perform **up to 5 full-screen copies/rotations per tab switch** (`shadow→snap0` CPU copy, `lv_snapshot` render, `snap1→page` RGA rotate, `page→snap1` RGA capture, `snap1→shadow` CPU copy, *plus* `scr.invalidate()` full re-render!).

Replace that with **4 pre-allocated buffers (6.0 MiB total — or 4.5 MiB if RGA rotates on the fly)**:
1. **`lv_draw_buf` (1.5 MiB, `rk-dma-heap-cma`, cacheable, UNROTATED)**:
   - Configure LVGL in **`LV_DISPLAY_RENDER_MODE_DIRECT`** (1 full-screen 800×480 buffer, `stride = 3200`).
   - Why `DIRECT`? LVGL draws dirty rectangles directly at their logical `(x1, y1)` coordinates inside `lv_draw_buf`, so **`lv_draw_buf` ALWAYS holds a complete, up-to-date unrotated image of the current screen** — completely eliminating `pipeline.shadow` (saves 1.5 MiB RAM and removes the second CPU rotation on every normal LVGL flush!).
   - *Verify*: Confirm Rinkhals' LVGL 9.3.0-dev `set_buffers(..., DIRECT)` works with a single buffer (LVGL 9 supports 1-buffer `DIRECT` mode). If anything in Rinkhals' port assumes `PARTIAL`, keep `PARTIAL` and keep `snap_old` / `snap_new` in rotated orientation via single-pass RGA rotate from `lv_draw_buf` → `snap`.
2. **`kms_page[0]`, `kms_page[1]` (3.0 MiB, DRM dumb buffers, Write-Combined, ROTATED 180°)**:
   - Exported via PRIME and imported into RGA once at startup.
   - **Normal LVGL flush (non-transition)**:
     - Repair previous-frame damage on `kms_page[back]` by RGA-copying `prev_damage` from `kms_page[front]` → `kms_page[back]` (RGA reads CMA at full DMA speed, unlike CPU WC reads!).
     - Sync `lv_draw_buf` (`DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE`), then RGA-rotate current dirty rect `R` from `lv_draw_buf` → `kms_page[back]` with `IM_HAL_TRANSFORM_ROT_180`.
     - **Important small-rect cutoff**: Because `DMA_BUF_IOCTL_SYNC` on `rk-dma-heap-cma` flushes the **entire 1.54 MiB** buffer (~0.5–1.2 ms CPU, see §4), for tiny dirty rects (e.g., `< 32,000 px` like a blinking colon or pressed button) rotating via NEON CPU directly into `kms_page[back]` (~0.1–0.3 ms) is faster than flushing 1.54 MiB of L1/L2 cache for RGA! Use RGA for medium/large flushes (`>= 32,000 px`, e.g. >10% of screen) and all transitions.
3. **`snap_old` (1.5 MiB, `rk-dma-heap-cma`, ROTATED 180°)**:
   - **Transition start (A → B)**:
     1. **Capture outgoing screen A**: ONE RGA blit `kms_page[front]` → `snap_old` (already rotated 180°, **~1.8 ms DMA, <0.2 ms CPU**, zero CPU `memmove`!). *(Run with `IM_ASYNC` so it overlaps with Python building/updating screen B!)*
     2. **Render incoming screen B**: Switch to retained screen B (`render` track, ~1 ms), pause LVGL refresh timer, call `lv.refr_now(disp)` (capturing into `lv_draw_buf`, unrotated — **~12.9 ms CPU on tuned LVGL**; zero CPU rotation!). Call `DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE` ONCE (~0.6–1.0 ms).
     3. **Animate at 76.22 Hz (zero extra copies!)**:
        - **Slide (`696×480` content, rail anchored)**: In **ONE batched RGA job** (`imbeginJob`/`imendJob`), blit A's remaining slice from `snap_old` (0° rot) + blit B's entering slice from `lv_draw_buf` (**`IM_HAL_TRANSFORM_ROT_180` on the fly!**) directly into `kms_page[back]`. On frames 1 and 2, also blit the new rail (104×480) from `lv_draw_buf` (`ROT_180`) into `kms_page[back]`. **Zero pre-rotation pass for B; zero `capture` pass!**
        - **Cross-Fade (`696×480` or `800×480`)**: Test whether RGA2e allows `src0` (`lv_draw_buf`, `ROT_180`) + `src1` (`snap_old`, 0°) → `kms_page[back]` in one pass (`rga2_reg_info.c` wires `rotate_mode` only to `src0`, which matches!). **Flagged uncertainty**: Rockchip RGA2 has occasional hardware quirks combining 3-channel alpha blend (`bitblt_mode=1`) + rotation; verify with a pixel-exact probe first. If 3-channel rotate+blend glitches, do ONE single-pass pre-rotate `lv_draw_buf` → `snap_new` (or use `kms_page[back]` only if you have a 5th buffer — otherwise keep 1 extra 1.5 MiB `snap_new` CMA buffer if CMA permits). Still eliminates `fx60-rga`'s double `rotate + capture` pass!
     4. **Transition end**: `kms_page[front]` ALREADY displays the exact final frame B, and `lv_draw_buf` ALREADY contains unrotated B! Resume LVGL refresh timer **without** calling `self.scr.invalidate()` (0 ms teardown!).

### Optimal Rotation for NEON Fallback Path (`fx60-neon`)
- `fx60-neon`'s strategy — **pre-rotate both `old` and `next` snapshots ONCE into cached RAM, then run pure forward NEON copies/blends into WC `kms_page[back]`** — is already optimal for CPU compositing. Forward sequential loads + 64-byte aligned WC burst writes (`vst1q`×4) maximize Cortex-A7 prefetch and write-combining throughput (~1.4 GB/s). Do not try to fuse 180° rotation into the per-frame NEON loop.

### Coordinate Sanity Check (Verified Correct Across All 3 Tracks)
Under 180° rotation (`x_phys = 799 - x_log`, `y_phys = 479 - y_log`):
- Logical left rail `x_log ∈ [0..103]` → physical right `x_phys ∈ [696..799]` (offset `2784 B`, width `104 px`).
- Logical content `x_log ∈ [104..799]` → physical left `x_phys ∈ [0..695]` (offset `0 B`, width `696 px`).
- Logical iOS push (new screen B enters from logical right moving left) → physical B enters from `x_phys = 0` growing rightward to `shift`, while A shifts rightward from `0` to `shift`. All three tracks (`fx60-neon`, `fx60-rga`, `fx60-kms`) got this mapping right.

---

## 3. Keeping Touch Responsive & Never Losing Taps on a Single Core with Python/GIL

### Why Taps Get Lost on This Hardware
The kernel `fts_ts` driver queues all touch events in `/dev/input/event0`, so events are not dropped by the kernel. Taps get lost because LVGL's `lv_evdev` driver is **polled**: if the UI thread is blocked for >40–80 ms (a quick finger tap's `DOWN`→`UP` duration), the next `evdev_read` drains both `DOWN` and `UP` in one pass and only reports the final `RELEASED` state to LVGL — **LVGL never sees `PRESSED`**.

### Concrete Design Rules (Single Core + Python/GIL)

1. **Multiplex `drm_fd` AND LVGL's `evdev_fd` in ONE `select()`/`poll()` call on the main thread (no 1 ms busy-polling, no competing Python threads for RGA/KMS)**:
   - Find LVGL's `/dev/input/event0` fd once at startup (just like `fx60-kms/app_lab.py:18–23` already does via `/proc/self/fd`).
   - During a transition, **never `read()` from `evdev_fd` yourself** (let LVGL own the reads), simply **pass `[drm_fd, evdev_fd]` to `select()`** (or `poll()` in C) with timeout = time until next LVGL timer!
   - The instant a finger touches the glass, `select()` wakes in **<0.2 ms** → immediately call `lv.timer_handler()` (or `lv_indev_read(touch)`) so LVGL consumes the `DOWN` event at <1 ms latency, even during a 76 Hz animation!
   - This eliminates `fx60-rga/main.py:1925`'s `time.sleep(0.001)` (1,000 wakeups/sec!) and guarantees zero missed taps without spawning a thread or fighting the GIL.

2. **Keep LVGL's active screen set to the INCOMING screen with layout computed BEFORE frame 1**:
   - Call `self.scr.update_layout()` and `lv.screen_load(self.scr)` *before* starting the transition, pausing only `disp.get_refr_timer().pause()` (keep `touch.get_read_timer()` running at 8 ms, or better yet triggered immediately by `select(evdev_fd)`).
   - Now every tap landing mid-transition hit-tests directly against the incoming screen's real buttons (or another rail tab!).
   - Note: While `disp.get_refr_timer()` is paused, LVGL still queues dirty areas (e.g., button press highlight) — do **NOT** call `disp.enable_invalidation(False)` like `fx60-rga/main.py:868` does! If invalidation is disabled during the transition, a mid-transition button press highlight is silently dropped and never painted after cancel! Pausing `refr_timer` alone suppresses flushes while preserving dirty rects for the very first post-transition frame.

3. **Never block `_down()` waiting for a vblank or `thread.join()`**:
   - `fx60-neon/main.py:581–583` calls `self.motion.finish()` → `fx_cancel()` → `self.thread.join()` **inside LVGL's `_down()` callback**, which repaints the full screen (~2.2 ms) AND blocks up to **13.12 ms** waiting for the next vblank flip — freezing LVGL input processing mid-tap!
   - Instead: on `_down()`, set `cancel_requested = True` (and signal `eventfd` if using a C worker thread) and return immediately (<10 µs). On the next main-loop tick (after `lv.timer_handler()` finishes delivering `PRESSED`/`CLICKED`), snap-present the final frame (or pivot directly into the newly requested tab's transition!) on the next available flip.

4. **Use `IM_ASYNC` + release fence (or keep `IM_SYNC` strictly to a single ≤3 ms job)**:
   - Even with `IM_SYNC`, one 2–3 ms RGA job cannot cause a missed tap (human tap hold is ≥40–60 ms; `evdev` buffers it in kernel for 3 ms). Still, using `IM_ASYNC` with `release_fence_fd` polled in the **same `select([drm_fd, evdev_fd, fence_fd])`** loop means the UI thread **never blocks >0.2 ms**, even if RGA is momentarily busy.
   - **Never stack synchronous prep operations**: Eliminating `fx60-rga`'s 5 redundant copies and moving to `render`'s retained roots keeps the entire tap-to-frame-1 window under **~18–25 ms**, safely below a fast tap's 40–60 ms duration.

5. **Protect `gklib` without starving the UI**:
   - Keep `nice +10` as default when using RGA2e (since RGA2e needs only ~2% CPU, it easily meets 13.12 ms deadlines even at `nice +10`). Do not raise the UI to `nice <= 0` without print-time stress testing against `gklib` (`nice -5`).

---

## 4. Rockchip VOP / RGA Pitfalls on 5.10 Vendor Kernels (Checklist for Agents)

Every item below was verified against the vendor kernel sources cached in `scratch/perf/rga/.reference/` and `fx60-kms/evidence/inventory.log`.

1. **RGA2e on RV1106 has `RGA_NONE_MMU` — virtual addresses WILL FAIL**:
   - `rga_hw_config.c:854` (`rga2e_1106_data.mmu = RGA_NONE_MMU`). `rga_iommu_bind()` (`rga_iommu.c:395`) still prints `"IOMMU binding successfully"` misleadingly!
   - Passing userspace virtual pointers (`malloc`, `bytearray`, LVGL heap) fails with `-EOPNOTSUPP` (`rga_mm.c:797–800`).
   - **Action**: Use ONLY physically contiguous dma-bufs: `/dev/rk_dma_heap/rk-dma-heap-cma` and RV1106 DRM dumb buffers (contiguous because RV1106 VOP has no IOMMU → `rockchip_drm_gem.c:430` sets `ROCKCHIP_BO_CONTIG`).
   - **Action**: Check `grep Cma /proc/meminfo` and `/proc/rk_dma_heap/alloc_bitmap` (exposed by `rk-cma-heap.c:601`) before deciding buffer counts! Pre-allocate all CMA buffers once at startup.

2. **Asymmetric Cacheability & `DMA_BUF_IOCTL_SYNC` Coherency Trap**:
   - **DRM dumb buffers** (`rockchip_drm_gem.c:268,549`): mapped **Write-Combined (non-cacheable)** (`DMA_ATTR_WRITE_COMBINE`). No cache flush needed, only `dsb st` before flip; **never read from CPU** (10–20× slowdown, caused `pipeline`'s 91 ms flush).
   - **`rk-dma-heap-cma` buffers** (`rk-cma-heap.c:221`): mapped **CACHEABLE** (`remap_pfn_range(..., vma->vm_page_prot)`).
   - **Kernel driver trap (`rga_mm.c:654` vs `809`)**: `rga3` driver sets `RGA_MEM_FORCE_FLUSH_CACHE` ONLY for `RGA_VIRTUAL_ADDRESS`, **NOT** for `RGA_DMA_BUFFER`! Userspace **MUST** call `DMA_BUF_IOCTL_SYNC` around CPU access to CMA dma-bufs, or RGA will read stale DDR lines (horizontal cache-line corruption).
   - **Performance trap (`rk-cma-heap.c:153,183,201`)**: `DMA_BUF_IOCTL_SYNC` on `rk-dma-heap-cma` ALWAYS syncs the **entire buffer** (`pagecount * PAGE_SIZE` = 1.54 MiB), ignoring dirty rect size! Calling `DMA_BUF_SYNC_END | RW` + `DMA_BUF_SYNC_START | RW` on every small LVGL flush (`rga/fb_rga.cpp:246,257`) wastes ~0.5–1.5 ms CPU flushing 1.54 MiB for a 2 KB dirty rect.
   - **Action**:
     - Use `DMA_BUF_SYNC_WRITE` (not `RW`) for CPU-written → RGA-read buffers so `SYNC_START` does no redundant cache invalidate.
     - During transitions, sync snapshots **once** before frame 1 and **zero** times during the 17–22 animation frames.
     - Never call `DMA_BUF_IOCTL_SYNC` on DRM dumb buffers written by RGA and scanned out by VOP (neither touches CPU cache).

3. **RGA2e Alpha-Blend & Format Pitfalls**:
   - **`BGRX` vs `BGRA` trap (`rga2_reg_info.c:2159–2164,3089`)**: `RK_FORMAT_BGRA_8888` enables per-pixel alpha (`RGA_ALPHA_PER_PIXEL_GLOBAL`: `a_eff = pixel_a * global_alpha / 255`). If the source came from `XRGB8888` (undefined/zero padding byte), `over` disappears or corrupts! Set **BOTH** `over.format = RK_FORMAT_BGRX_8888` AND `under.format = RK_FORMAT_BGRX_8888` for opaque cross-fades.
   - **Handle caching**: Always `importbuffer_fd()` once at startup and `releasebuffer_handle()` at exit (already done correctly in `rga` and `fx60-rga`). Never pass raw fds per frame.
   - **Batching**: Use `imbeginJob()` / `improcessTask()` / `imendJob()` (`im2d_task.h:33–51`) to run both rectangles of a slide in **1 ioctl + 1 IRQ**.
   - **Verify `ROT_180` + 3-channel blend**: Probe pixel accuracy on-device before relying on `src0` rotation during 3-buffer `IM_ALPHA_BLEND_SRC_OVER`.
   - **Minimum rect**: `w >= 2, h >= 2`, `byte_stride_align = 4`. Any XRGB8888 pixel width ≥ 2 is valid (you only need to avoid `w == 1`, not force all shifts to be even).

4. **Rockchip DRM / VOP 5.10 Pitfalls**:
   - **One plane (`VOP0-win1-0`)**: Plane `alpha` (`[0..65535]`) blends only against CRTC `BACKGROUND` (useful for a zero-CPU dim/fade-to-black effect, useless for A→B cross-fade).
   - **`INPUT_WIDTH = 1280` & `SRC_X` alignment**: `inventory.log` caps `INPUT_WIDTH` at `1280`. If testing VOP pan (`1600×480`), verify both `TEST_ONLY` AND actual visual pixel output at `SRC_X = 1, 2, 3, 4` (VOP DMA burst alignment quirks can corrupt output even when `TEST_ONLY` succeeds).
   - **Single flip in flight**: Submitting a second flip/atomic commit before the previous flip event arrives returns `-EBUSY`. Always wait for the event first.
   - **Multi-event reads on `drm_fd`**: `os.read(drm_fd, 4096)` can return multiple concatenated `drm_event` records. Always parse in a `while pos + 8 <= len(data)` loop (never assume `len(data) == 32`!).
   - **ARM32 `WAIT_VBLANK` ioctl ABI**: `0xc010643a` (4× 32-bit words; `fx60-neon` and `fx60-kms` got this right).
   - **Clean CRTC restore + `/dev/fb0` sync**: On exit/crash/fallback, restore `original.buffer_id` and copy the final rotated frame back to `/dev/fb0` so `kdev.sh shot` and `K3SysUi` never see stale pixels.

---

## 5. Specific Issues, Bugs & Missing Pieces Found in Current Tracks

| Track | File & Line | Severity | Finding & Concrete Fix |
|---|---|---|---|
| **`fx60-kms`** | `fx60-kms/kms_display.py:1–8,363` | **Crash bug** | `Scanout.__init__` calls `Path('/proc/meminfo')`, but **`from pathlib import Path` is missing** → immediate `NameError` when app runs! Import `Path`. |
| **`fx60-kms`** | `fx60-kms/kms_motion.py:73,263` | **High** | Allocates & frees a **3.07 MiB contiguous CMA buffer on every single tab switch** (`create_page(WIDTH * 2)` / `release_page`). Pre-allocate once at startup (or drop pan mode). |
| **`fx60-kms`** | `fx60-kms/kms_motion.py:205,235,250` | **Medium** | Does 3 full-screen CPU copies (`bytearray(scanout.shadow)` ×2 + `scanout.copy` on resume) per slide/fade transition. |
| **`fx60-rga`** | `fx60-rga/fx_rga.cpp:141–145` | **Bug** | Sets `under.format = RK_FORMAT_BGRX_8888` but leaves `over.format = RK_FORMAT_BGRA_8888`. Set **`over.format = RK_FORMAT_BGRX_8888`** too so undefined X bytes cannot corrupt cross-fade and LVGL can render XRGB8888. |
| **`fx60-rga`** | `fx60-rga/fx_scanout.py:75` | **Bug** | Raises if `len(data) != 32` on `drm_fd` read. Multiple queued DRM events will crash it. Parse in a `while pos + 8 <= len(data)` loop (as `fx60-kms/kms_device.py:292` does). |
| **`fx60-rga`** | `fx60-rga/fx_transition.py:195` & `:13` | **Design bug** | Fade uses **linear** `progress = t` instead of Motion's cubic ease-out, and uses 300/200 ms instead of Motion's 280/220 ms. |
| **`fx60-rga`** | `fx60-rga/fx_transition.py:161–165,205` & `main.py:1925` | **High** | (1) Artificially throttles to 60 Hz on a 76.22 Hz panel (guarantees 26.2 ms pulldown judder every ~4th frame). Step every vblank (76.22 Hz). (2) `time.sleep(0.001)` busy-polls 1,000×/s; switch to `select([drm_fd, evdev_fd])`. |
| **`fx60-rga`** | `fx60-rga/main.py:863–896` & `fx_transition.py:77–120` | **High** | Performs **5 redundant full-screen copies/blits** (`shadow→snap0` CPU copy, `snap1→page` rotate, `page→snap1` capture, `snap1→shadow` CPU copy) **AND calls `self.scr.invalidate()` at `main.py:896`** (forcing a full second LVGL re-render right after transition!). Also `enable_invalidation(False)` at `:868` drops mid-transition press-feedback dirty rects. Remove `capture`, remove CPU `memmove`s, remove `scr.invalidate()`, and keep invalidation enabled while only pausing `refr_timer`. |
| **`fx60-rga`** | `fx60-rga/fx_transition.py:138–139` | **Medium** | Submits slide's 2 rectangles as 2 separate synchronous `IM_SYNC` RGA ioctls. Batch into 1 job with `imbeginJob`/`imendJob`. |
| **`fx60-rga`** | `fx60-rga/build.sh:25–41` & `fx_transition.py:92–110` | **Medium** | Builds a separate `fx_snapshot.so` tied to stock LVGL ABI + `RTLD_GLOBAL`. Fragile when integrating `lvglbuild` tuned `.so`; unnecessary if you capture via LVGL's own `lv.refr_now()` into a CMA draw buffer. |
| **`fx60-neon`** | `fx60-neon/main.py:1808,1812` | **Bug** | Still calls redundant **`lv.tick_inc()`** (double-counting LVGL's built-in `CLOCK_MONOTONIC` fbdev clock — see `pipeline/REPORT.md:10`) and keeps 10–50 ms baseline sleep instead of `pipeline`'s deadline loop. |
| **`fx60-neon`** | `fx60-neon/main.py:581–583` & `fx60.c:303–318` | **High** | `_down()` calls `self.motion.finish()` → `thread.join()` synchronously inside LVGL's input callback, blocking touch handling for up to **15–20 ms** (repaint + vblank wait). Make cancel non-blocking. |
| **`fx60-neon`** | `fx60-neon/fx60.c:273–275,288–292` | **Medium** | (1) 60-on-76 Hz throttling creates `26.24 ms` pulldown judder every ~4th frame. (2) Duplicate-value skip (`FX_DUPLICATE`) stalls the ease-out tail instead of reserving distinct steps like `fx60-kms`/`fx60-rga`. |
| **`rga`** | `rga/fb_rga.cpp:246–257` | **High** | Calls `DMA_BUF_SYNC_END|RW` and `DMA_BUF_SYNC_START|RW` (syncing all 1.54 MiB every time!) on every tiny partial LVGL flush. Switch to `DMA_BUF_SYNC_WRITE` (`END` only) and add a dirty-pixel threshold (e.g., use NEON CPU for `<32,000 px`, RGA for larger rects). |
| **All `fx60-*`** | `main.py` | **High** | All three transition tracks are layered on `baseline` (62–788 ms `App.render()` rebuilds) + stock LVGL (32 ms full redraw), AND disable transitions during printing (`pstate() not in ('standby', 'complete')`). Integrate with **`render` (1 ms retained roots) + `lvglbuild` (12.9 ms unrotated redraw)**, and allow RGA transitions during printing once `gklib` CPU impact is verified (<2% CPU). |

---

## Recommended Immediate Action Plan for the Lead

1. **First panel check (5 min)**: Run `grep Cma /proc/meminfo` and check `/proc/rk_dma_heap/alloc_bitmap` while K3SysUi + camera + UI are running to establish the exact hard CMA ceiling.
2. **Patch & benchmark `fx60-rga` first** (highest probability of sustaining **76.22 Hz** tear-free for *both* slide and fade with <2% CPU):
   - Fix `over.format = RK_FORMAT_BGRX_8888`, multi-event DRM read loop, native 76.22 Hz pacing, cubic ease-out for fade (280/220 ms), `select([drm_fd, evdev_fd])`, batched 2-rect slide job, and eliminate the redundant copies + `scr.invalidate()`.
   - Measure actual RGA2e DMA ms for `copy`, `rotate_180`, 2-rect `slide`, and `blend` (and probe `ROT_180` + 3-channel `blend`).
3. **Keep `fx60-neon` (with `tick_inc` fix + non-blocking cancel + 76.22 Hz pacing) as fallback** in case CMA headroom is <6–8 MiB.
4. **Fix the `Path` import in `fx60-kms/kms_display.py`** before its queued panel slot runs, so `demo.py smoke` can give you ground-truth data on RV1106 VOP's `1600×480` + `SRC_X=1` capability — but treat VOP pan as a secondary bonus rather than the core architecture.
5. **Integrate the winning compositor onto `render` + `lvglbuild` + `pipeline`**, so tap-to-frame-1 drops from ~150–800 ms to **~20 ms** and the whole interaction actually feels like an iPhone.
