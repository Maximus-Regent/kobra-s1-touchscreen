# Kernel & Display Vblank Advice — Anycubic Kobra S1 (RV1106)

**Scope**: Report-only analysis of missed vblanks (`50.8–72.8 FPS`, `1–7` misses / 22 frames, `38.7 ms` prep→flip) on RV1106 (1× Cortex-A7 1.1 GHz, 218 MB RAM, Linux 5.10.160 UP, `CONFIG_PREEMPT_VOLUNTARY`, `HZ=300`, `VOP0-win1-0` 800×480@76.22 Hz = `13.12 ms`/vblank). Targets: **76.22 Hz / 0 dropped vblanks** (camera on), **touch → first pixel p95 ≤ 25 ms**, **`gklib` (`nice -5`) never starved**.

> **Hard Safety**: Never read `/proc/rknpu/*` (kernel Oops) or walk vendor `/proc`/`/sys` trees. Read only named standard files (`/proc/interrupts`, `/proc/softirqs`, `/proc/stat`, `/proc/<pid>/{stat,status}`, `/proc/meminfo`). Never lower `gklib`, never touch Wi-Fi, camera service config, or Rinkhals files.

---

## 1. Root Causes of Missed Vblanks (Ranked by Impact)

Forensic analysis of `scratch/perf/fx60-rga/results/slide-blend/printer/session.log` (Runs 1–5, 800×480 slide, camera on) isolates the dominant cause directly from nanosecond traces:

### #1. CFS Scheduling & Wakeup Preemption at `nice +10` on UP Non-PREEMPT (PROVEN PRIMARY CAUSE)
- **Evidence**: `retest-session.sh:134` ran `demo.py` and `fx_worker.py` at **`nice +10`** (CFS weight `110`, vs `1,024` for `nice 0` daemons → **9.7% CPU share**; `3,121` for `gklib` `-5`; `88,761` for `kworker/u3:*-uvcvideo` `-20`). On **every** missed vblank, RGA and CPU times stayed tiny while scheduling wall gaps exploded:
  - Run 4 `f14` (worst run, 50.81 FPS, 7 misses): `rga=1.48 ms`, total CPU `1.57 ms`, yet IPC/sched wall = **`25.00 ms`**, `compose_done → queued` = **`25.23 ms`** (`queued_ns` recorded `16.30 ms` *after* the flip already presented!), and `presented → event_seen` = **`38.14 ms`**.
  - Run 1 `f9→f11`: `presented → event_seen` = **`25.35 ms`**, then `compose_done → queued` = **`6.86 ms`** (for `0.26 ms` CPU).
  - Even the two `rga_ns` spikes (Run 1 `f17`: `9.12 ms`; Run 2 `f7`: `5.85 ms`) had `worker_cpu=0.31–0.44 ms`: `rga_ns` includes `nice +10` worker wakeup latency across **two sequential `IM_SYNC` ioctls** (`fx_rga.cpp:120-128`, `FX_RGA_BATCH` absent).
- **Amplifiers**: (a) Each 13.12 ms frame performs **5–6 blocking sleep→wake hops across two `nice +10` processes** (`select(drm_fd)` → socket send → `IM_SYNC` #1 → `IM_SYNC` #2 → socket recv → `drmModePageFlip`). (b) Spikes show **1.000 s periodicity** (`2668.76s`, `2669.76s`, `2670.76s` and `2668.36s`, `2669.37s`) matching `nice 0` 1 Hz bursts (Moonraker polls + `retest-session.sh`'s 1 Hz `monitor()` shell forks; `memory.log` even skipped second `2669`).
- **Cheapest measurement (≤2 min)**: Interleave 10 runs of `demo.py` at `nice +10` vs `nice 0` in one slot; snapshot `/proc/<pid>/status` (`nonvoluntary_ctxt_switches`) and `/proc/<pid>/stat` (`utime/stime`) before/after each arm alongside DRM event timestamps (`presented_ns`, `event_wake_ns`, `queued_ns`). **Confirms #1** if `nice 0` collapses `pres→seen` and `ipc/sched` p95 from `>10 ms` to `<2 ms`.

### #2. Serial Double-Buffered Flip Loop, IPC Overhead & `kms_display.py` Pre-Flip Copies (HIGH IMPACT)
- **Evidence**:
  - **Zero pipelining**: With 2 KMS pages (`fx_scanout.py:32`, `kms_display.py:231`), frame `N+1` cannot start composing until vblank `N` releases the old front page. All 5–6 hops must finish inside one `13.12 ms` window.
  - **IPC + Python overhead**: `1.23–1.70 ms` CPU/frame (`compose_cpu 0.50 + worker_cpu 0.30 + queue_cpu 0.24 + event_cpu 0.19 ms`) plus ~`0.45 ms` SEQPACKET IPC round-trip and extra context switches.
  - **38.7 ms prep→first flip**: `demo_prepare` takes `25.8–33.4 ms` (2× redundant RGA `rotate`+`capture` in `orient_incoming`, plus a seed `queue_page(0)`+vblank wait), then `Transition` waits another `13.12 ms` to `anchor_seq + 1`.
  - **Integrated `kms_display.py` bug/bottleneck**: `_queue()` (`kms_display.py:293-294`) synchronously copies damaged rects to Write-Combined `/dev/fb0` **before** `drmModePageFlip` (+~2.2 ms full-screen CPU stall before flipping!). `write()` (`:309`) also blocks synchronously in `begin_frame() -> wait_idle()` inside LVGL's flush callback; `fbdev_180.py:134` sets `_redraw=True` on `resume_flushes()`, triggering a redundant whole-screen LVGL redraw after transitions; `Display.wait()` (`:177`) runs a redundant `select()` after `main.py` already saw `drm_fd` readable.
- **Cheapest measurement (≤2 min)**: Log `(compose_done - compose_start)` minus `rga_ns` (IPC/sched), `(queued - compose_done)` (pre-flip copy/ioctl), and `(first_presented - request)` before/after triple-buffering and `_fb0` deferral.

### #3. Softirq (`NET_RX` / `TASKLET` / `HI`) & `uvcvideo` (`nice -20`) / `ksoftirqd/0` (`SCHED_RR 89`) Bursts (MEDIUM — RESIDUAL TAIL AFTER #1–#2)
- **Evidence (clarifying camera vs `NET_RX`)**:
  - **Camera path**: USB UVC (`13d3:784b`) hits `IRQ 57` (`xhci-hcd:usb1`, ~442/s) → `TASKLET`/`HI` softirqs (`570–687/s`, `250–266/s`) → **`kworker/u3:*-uvcvideo` at `nice -20` (5.0–7.4% CPU)** → `mjpg_streamer` (`nice 0`, 1.6–2.3%).
  - **`NET_RX` path**: Wi-Fi SDIO (`IRQ 48`, 645–806/s, `RTW_RECV_THREAD` `SCHED_FIFO 1`) + loopback HTTP (`lo`) drive `NET_RX` (`60–74/s`). `netdev_budget_usecs=6666` (`2/HZ` at `HZ=300`) allows a single `net_rx_action()` slice to hold softirq context up to **6.67 ms** (51% of a vblank). Overflow wakes `ksoftirqd/0`, which runs at **`SCHED_RR 89`** (above `card0-crtc0` `FIFO 50`, `gklib`, and UI). `stockload` observed whole-core softirq jumping from `0.52%` to `9.27%` during a burst window.
  - **Speculation**: Once `nice +10` starvation is fixed, `uvcvideo` (`nice -20`) + `NET_RX`/`ksoftirqd/0` bursts are the most likely remaining source of occasional 2–6 ms jitter.
- **Cheapest measurement (≤2 min)**: Snapshot `/proc/softirqs`, `/proc/interrupts`, `/proc/stat` (softirq ticks), and `/proc/7/stat` (`ksoftirqd/0` ticks) + `/proc/<uvc_kworker>/stat` right before and after a 20-run slide batch (at `nice 0`). Correlate missed vblanks with deltas in `NET_RX`, `TASKLET`, `HI`, `IRQ 48`, `IRQ 57`, and `ksoftirqd/0` CPU ticks.

### #4. RGA2e Hardware Job Time (RULED OUT AS PRIMARY)
- **Evidence**: Clean-boot and `slide-blend` median 800×480 two-rect slide `rga_ns` = **`1.30–1.50 ms`** (min `1.16 ms`), leaving `>11.5 ms` of the `13.12 ms` vblank. Spikes (`5.85–9.12 ms`) track `nice +10` worker preemption between/after the two `IM_SYNC` ioctls, not RGA silicon stalls.
- **Cheapest measurement (≤1 min)**: In the `nice 0` arm of #1, compare `rga_ns` p95/max and `worker_done - worker_start` vs `nice +10`; if `rga_ns` max drops to `<2.5 ms` at `nice 0`, RGA hardware variance is ruled out.

### #5. DDR Bandwidth Contention with Camera / ISP (RULED OUT AS PRIMARY)
- **Evidence**: `slide-blend/printer/interrupts-{before,after}.log` confirms **`rkisp_hw` (IRQs 38–40), `rkcifhw` (IRQ 41), and `rkvenc*` (IRQs 42–44) are all `0 → 0`** (ISP/VPU are completely inactive). The camera is a USB 2.0 MJPEG webcam (~1–5 MB/s over xHCI). Meanwhile RGA sustains **`2.4–2.6 GB/s`** (`3.07 MB / 1.2–1.3 ms`) with VOP scanout at `117 MB/s`. Camera traffic is `<1%` of DDR bandwidth.
- **Cheapest measurement (≤30 s)**: Verify `IRQ 38..44` remain `0` in `/proc/interrupts`, and check 10 consecutive single-blit RGA copies at `nice 0` — if p99 stays `<2.0 ms` with camera on, DDR contention is conclusively ruled out.

---

## 2. Prioritized Fixes (User Space First, Then Safe Runtime Kernel Tunables)

### Part A — User-Space Fixes (Highest Impact, Zero Kernel Risk)

#### 1. Raise UI & Compositor CFS Priority (`nice +10 → nice 0`; `moon.py` threads stay `+10`) — Do NOT Use `SCHED_FIFO`
- **Why not `SCHED_FIFO` for the flip thread?** `gklib` runs at **`SCHED_OTHER nice -5`**, not RT. Any `SCHED_FIFO` thread (even priority `1`) strictly preempts `gklib` and `uvcvideo`. In Python, GIL contention, GC pauses, or DRM lock waits on an RT thread can starve `gklib` (up to `sched_rt_runtime_us = 950 ms/s`) and trigger a Klipper MCU timeout (`rto = 25 ms`) mid-print. Even a pure-C `mlock`ed flip-only `SCHED_FIFO 1` thread violates the "never above `gklib`" invariant and is **unnecessary** once triple buffering shrinks the post-vblank critical path to `0.25 ms` (leaving `>12 ms` slack).
- **Measure**: Paired 20-run A/B (`nice +10` vs `nice 0`, plus optional idle-only `nice -2`) logging missed vblanks, touch→pixel p95, `gklib` `nonvoluntary_ctxt_switches` (`/proc/<gklib_pid>/status`), and Moonraker `mcu.last_stats` (`srtt`, `rto`, `bytes_retransmit`, `stalled_bytes`).
- **Fix**:
  1. In `kobra-ui.sh:11`, change `UI_NICE=10` → `UI_NICE=0` (weight `1024`: 50% share vs `moonraker`/`mjpg_streamer`, while `gklib` `-5` retains a **3.05:1** advantage).
  2. In `moon.py` worker thread entrypoints, call `os.setpriority(os.PRIO_PROCESS, 0, 10)` (on Linux, `PRIO_PROCESS` with `pid=0` sets the calling **thread's** niceness), keeping background HTTP/ZIP/metadata threads at `+10`.
  3. **Optional (only if `nice 0` + triple-buffering still drops frames)**: dynamically set main thread to `nice -2` (weight `1586`, still 2:1 below `gklib`) *only* while `print_stats.state in ('standby', 'complete', 'cancelled')`, dropping to `nice 0` whenever printing or state is unknown.
- **Revert**: `renice 10 <ui_pid>` and restore `UI_NICE=10` in `kobra-ui.sh`; remove thread `setpriority` calls.

#### 2. Triple Buffering (3 KMS Pages) + Pre-Queue Next RGA Job During Scanout
- **Why**: Linux DRM allows only **1 flip in flight** per CRTC (`drmModePageFlip` returns `-EBUSY` if pending), so you cannot queue two flips ahead. **However**, with **3 KMS dumb pages** (`A, B, C`; cost `+1.465 MiB` from the **32.5 MiB idle CMA pool**, **`0 KiB` from `MemAvailable`**):
  - While Page `A` scans out and Page `B` is queued for vblank `N`, **immediately render frame `N+1` via RGA into Page `C`** during the `[vblank N-1 .. vblank N]` interval.
  - The instant vblank `N` arrives (`drm_fd` readable), Page `C` is **already finished**: call `drmModePageFlip(C)` immediately (`~0.25 ms` CPU, **zero RGA wait**), then kick RGA for frame `N+2` into the now-free Page `A`.
  - Shrinks post-vblank critical path from `~3–10 ms` to **`~0.25 ms`**, absorbing up to **`~12.5 ms`** of CFS/softirq/UVC jitter with zero dropped vblanks and zero extra latency on frame 1.
- **Measure**: Check `CmaReleased` and `MemAvailable` in `/proc/meminfo` with 3 pages allocated; run 20-slide paired A/B (2-page serial vs 3-page pre-rendered) measuring missed vblanks and `presented_ns[N] → queued_ns[N+1]`.
- **Fix**: Allocate 3 pages in `Scanout` (`kms_display.py:231` / `fx_scanout.py:32`), export all 3 PRIME fds to RGA, track `(front, pending, free)` ring indices, start RGA for `index+1` into `free` right after `queue_page(pending)`, and remove `submit_at()`'s `400 µs` artificial delay (`fx_transition.py:224`). On mid-transition touch cancel, discard the pre-rendered page and render the final frame into `free` for the next vblank.
- **Revert**: Switch page count constant `3 → 2` and restore serial `collect → compose → queue_page`.

#### 3. Collapse Two-Process IPC & Sequential `IM_SYNC` Hops (`fx_worker.py` → In-Process `IM_ASYNC` or Single C Thread)
- **Why**: Every frame currently pays 2 Unix socket context switches + 2 sequential `IM_SYNC` sleep→wake cycles across 2 processes. Removing the separate Python worker (or running a single C `improcess(..., IM_ASYNC)` call with `release_fence_fd` multiplexed in the main `select([evdev_fd, drm_fd, fence_fd])` loop) eliminates 3–4 scheduling wakeups per frame and cuts loop CPU from `1.70 ms` to **`<0.5 ms`**. *(If keeping a watchdog-isolated worker for crash safety during bring-up, at minimum ensure it runs at `nice 0`, uses a C loop without Python startup/per-frame overhead, and batches or overlaps jobs via triple buffering.)*
- **Measure**: Compare `compose_cpu + worker_cpu` and `(compose_done - compose_start) - rga_ns` before/after in-process `IM_ASYNC` (or `nice 0` batched C worker).
- **Fix**: Import PRIME fds in-process (or single persistent C helper), submit RGA job asynchronously, wait on `release_fence_fd` alongside `drm_fd` and `evdev_fd`. Keep a 120 ms timeout fallback to NEON/software if a fence ever stalls.
- **Revert**: Re-enable `fx_worker.py` subprocess transport behind feature flag.

#### 4. Fix `kms_display.py` Pre-Flip `/dev/fb0` Copy, Redundant Redraw, and `38.7 ms` Prep Stall
- **Measure**: Instrument `_queue()` copy time, `resume_flushes()` post-transition redraw time, and `touch_down → first_presented_ns` p95 via `rp.py`.
- **Fix**:
  1. **`kms_display.py:293-294`**: Remove `for rectangle in damage: self._copy(self._fb0, *rectangle)` from `_queue()`. `/dev/fb0` is not scanned out while KMS owns CRTC-0; copying full-screen frames to WC `/dev/fb0` before every flip wastes `~2.2 ms` on the critical path. Keep the final `/dev/fb0` copy in `close()` (`:336`) (and optionally mirror lazily after `>500 ms` idle if needed for `kdev.sh shot`).
  2. **`kms_display.py:177` & `main.py:2748`**: Add a non-blocking `drain_events()` path when `select()` already reported `drm_fd` readable, avoiding the redundant nested `select()`.
  3. **`fbdev_180.py:134`**: Add `resume_flushes(redraw=False)` when a transition ended with the final incoming screen already on `front` (eliminates full-screen post-transition LVGL redraw).
  4. **Cut `38.7 ms` prep→flip to `≤ 18 ms`**: Eliminate `orient_incoming`'s double `rotate + capture` (`fx_transition.py:179`) by rendering retained screens (`render` track, `~1 ms` + tuned LVGL partial/direct redraw) into a pre-allocated CMA buffer and rotating on-the-fly (or 1-pass), and launch frame 1 on the immediate next vblank without a dummy seed flip.
- **Revert**: Restore the `_copy(self._fb0)` loop in `_queue()`, `resume_flushes()` unconditional `_redraw=True`, and `orient_incoming`.

---

### Part B — Safe Runtime Kernel Tunables (Shell Writes Only in `kobra-ui.sh`)

> **Unavailable / Moot on This Kernel (Confirmed via `inspect_dump.txt`)**:
> - `sched_min_granularity_ns`, `sched_latency_ns`, `sched_wakeup_granularity_ns`, `sched_features` **do not exist** (`CONFIG_SCHED_DEBUG` is compiled out).
> - IRQ affinity (`/proc/irq/*/smp_affinity`) is **moot on UP** (1 core, `!SMP`).
> - `cgroups`, `uclamp`, `zram`, `schedstat`, `PSI` are compiled out.

All tunables below are runtime-only, non-persistent, require no module reloads or reboots, and touch neither Wi-Fi, camera config, Rinkhals files, nor `gklib`:

#### 5. Cap Single-Slice `NET_RX` Softirq Burst (`netdev_budget_usecs` + `netdev_budget`)
- **Measure**: Delta of `NET_RX` in `/proc/softirqs`, `ksoftirqd/0` ticks in `/proc/7/stat`, and missed vblanks during a 20-run slide batch with active LAN/Moonraker traffic (paired default vs tuned).
- **Fix** (in `kobra-ui.sh` before launch):
  ```sh
  echo 2000 > /proc/sys/net/core/netdev_budget_usecs 2>/dev/null || true
  echo 64   > /proc/sys/net/core/netdev_budget 2>/dev/null || true
  ```
- **Expected effect**: Lowers worst-case single `net_rx_action()` softirq hold from **`6.67 ms`** (`6666 µs`) to **`2.0 ms`** (matching mainline Linux). **Speculation** until A/B measured: because overflow wakes `ksoftirqd/0` at **`SCHED_RR 89`**, this caps single atomic slices inside `irq_exit()` and lets hard IRQs/timer/UART softirqs interleave, but will *not* stop sustained high-rate Wi-Fi floods from preempting UI.
- **Klipper risk**: Very low / net positive (`gklib` uses UART `IRQ 33`, not `NET_RX`; shorter `NET_RX` slices reduce UART latency; 64 pkts / 2 ms easily sustains 72 Mbps Wi-Fi + `lo` HTTP).
- **Revert**: `echo 6666 > /proc/sys/net/core/netdev_budget_usecs; echo 300 > /proc/sys/net/core/netdev_budget`.

#### 6. Disable Proactive Memory Compaction (`vm.compaction_proactiveness = 0`)
- **Measure**: Context switches of `kcompactd0` (`/proc/<pid>/status`) and frame-time p99 over 60 s paired A/B.
- **Fix**: `echo 0 > /proc/sys/vm/compaction_proactiveness 2>/dev/null || true`
- **Expected effect**: Eliminates periodic `kcompactd0` (~2.1 ctxt/s) page-migration stalls on UP; DRM/RGA allocate from dedicated CMA pools and on-demand compaction still works.
- **Klipper risk**: Zero (reduces kernel stall jitter).
- **Revert**: `echo 20 > /proc/sys/vm/compaction_proactiveness`.

#### 7. Shorten DRM Idle Vblank Shutoff (`drm.vblankoffdelay = 200`)
- **Measure**: `IRQ 37` (`ff990000.vop`) count in `/proc/interrupts` over 10 s after a flip stops, plus touch→first-pixel p95 after `>500 ms` idle.
- **Fix**: `echo 200 > /sys/module/drm/parameters/vblankoffdelay 2>/dev/null || true`
- **Expected effect**: Cuts ~365 idle VOP interrupts after each animation stops (helps `≤ 1%` idle CPU target) while keeping vblank continuously on during 76.22 Hz motion (`13.12 ms < 200 ms`).
- **Klipper risk**: Zero (fewer IRQs).
- **Revert**: `echo 5000 > /sys/module/drm/parameters/vblankoffdelay`.

#### 8. Tighten UI Process Timer Slack (`timerslack_ns = 1000`) & Optional eMMC `none` Scheduler
- **Measure**: `select()` timeout jitter; cold Files thumbnail load time for eMMC `none` vs `mq-deadline`.
- **Fix** (UI subshell in `kobra-ui.sh`, plus optional eMMC):
  ```sh
  (echo 1000 > /proc/self/timerslack_ns 2>/dev/null || true; exec nice -n 0 python main.py) >> $OUT 2>&1
  # Optional (Files/mmap I/O only; negligible impact on in-RAM RGA transitions):
  echo none > /sys/block/mmcblk0/queue/scheduler 2>/dev/null || true
  echo 0    > /sys/block/mmcblk0/queue/iostats 2>/dev/null || true
  ```
- **Expected effect**: Removes up to `50 µs` timer coalescing on UI sleeps; `none` removes queue-sorting overhead on the 2-deep (`nr_requests=2`) eMMC queue.
- **Klipper risk**: Zero for `timerslack_ns` (UI-only); very low for `mmcblk0` (verify G-code reads aren't delayed during heavy flash writes).
- **Revert**: `echo 50000 > /proc/<ui_pid>/timerslack_ns`; `echo mq-deadline > /sys/block/mmcblk0/queue/scheduler; echo 1 > /sys/block/mmcblk0/queue/iostats`.

#### 9. Optional A/B-Gated VM Watermark & Dirty Writeback Caps (Tail-Latency Insurance Only)
- **Measure**: Watch `kswapd0` CPU ticks (`/proc/<pid>/stat`), `MemAvailable`, and `Dirty` (`/proc/meminfo`) under a 60 s tap + thumbnail workload.
- **Fix** (only if A/B confirms `kswapd0` stays `<0.2%` CPU and `MemAvailable > 60 MiB`):
  ```sh
  echo 100     > /proc/sys/vm/watermark_scale_factor 2>/dev/null || true
  echo 2097152 > /proc/sys/vm/dirty_background_bytes 2>/dev/null || true
  echo 8388608 > /proc/sys/vm/dirty_bytes 2>/dev/null || true
  ```
- **Expected effect**: Widens `low − min` from `460 KiB` to `~2.1 MiB` (reduces synchronous direct-reclaim stalls on 1.5 MiB allocations) and caps dirty flash bursts (`Dirty` was observed at `4.4 MiB`). **Speculation** on vblank impact (secondary to #1–#2).
- **Klipper risk**: Very low if `kswapd0` doesn't churn; protects eMMC from multi-second writeback stalls during prints.
- **Revert**: `echo 0 > /proc/sys/vm/dirty_background_bytes; echo 0 > /proc/sys/vm/dirty_bytes; echo 10 > /proc/sys/vm/dirty_background_ratio; echo 20 > /proc/sys/vm/dirty_ratio; echo 10 > /proc/sys/vm/watermark_scale_factor`.

---

## 3. Audit of `scratch/perf/kernel/REPORT.md` Recommendations

| Item in `kernel/REPORT.md` | Verdict | Rationale |
|---|---|---|
| **A1** (`oom_score_adj = +250`) | **Apply (Already Done)** | Already implemented in `scratch/integ/app/main.py:2768`. Ensure any child RGA worker inherits/sets `+250` too. |
| **A2** (`nice +10 → nice 0`, `moon.py` threads `+10`) | **APPLY FIRST** | Highest-impact single fix; directly resolves the #1 root cause proven in `slide-blend`. `integ/app/kobra-ui.sh:11` still has `UI_NICE=10`! |
| **A3** (`vm.compaction_proactiveness = 0`) | **Safe & Apply** | Zero-risk removal of background `kcompactd0` UP jitter. |
| **A4** (`mmcblk0` `none` + `iostats=0`) | **Safe, Low Priority** | Helps Files/mmap slightly; negligible effect on vblank drops. Keep only if A/B clean. |
| **A5** (`drm.vblankoffdelay = 200`) | **Safe & Apply** | Saves ~365 idle VOP IRQs per transition; helps `≤ 1%` idle CPU bar. Verify first-flip latency after idle. |
| **A6** (`timerslack_ns = 1000`) | **Safe, Negligible** | Harmless one-liner in UI subshell; `<0.05 ms` impact. |
| **B1** (`nice -2` / `-3`) | **Idle-Only / A/B-Gated** | Safe only if dynamically dropped to `nice 0` during prints (or after active-print `gklib` MCU validation). Likely unnecessary once #1–#2 land. |
| **B2** (`watermark_scale_factor`, `dirty_*_bytes`, `vfs_cache_pressure`) | **A/B-Gated, Secondary** | Good tail-latency insurance against direct reclaim / writeback spikes; skip `vfs_cache_pressure` unless Files tab benefits in A/B. |
| **B3** (`read_ahead_kb`, `fault_around_bytes`) | **Skip for Vblanks** | Irrelevant to in-RAM RGA transitions; Files/turntable trade-off only. |
| **B4** (`oom_score_adj` on `gklib`/`K3SysUi`) | **Don't Apply** | Modifies external stock processes; A1 (`+250` on UI) already protects them indirectly. |
| **B5** (Camera / Wi-Fi tweaks) | **Don't Touch** | Violates safety scope (never touch Wi-Fi or camera service config from app scripts). |
| **B6** (CMA boot arg) | **Out of Scope** | Requires non-runtime boot-arg change; idle 32.5 MiB CMA is actually an asset for 3-page triple buffering. |
| **C** (All Don'ts: no `/proc/rknpu/*`, no `SCHED_FIFO`, no swap/KSM/`drop_caches`/`overcommit=2`, no touching `gklib`/`ksoftirqd`) | **Fully Endorsed** | All verified accurate against this kernel's `inspect_dump.txt`. |

---

## 4. Recommended Single ≤8-Minute Validation Plan (Panel Hold)

1. **Arm A vs B (3 min, paired interleaved, 10 runs each)**: `demo.py` slide 800×480 (camera on, remove 1 Hz shell `monitor()` subshell forks or renice `monitor()` to `+19` so the harness doesn't inject artificial `nice 0` 1 Hz bursts!) comparing **`nice +10` (2-page)** vs **`nice 0` (2-page)** vs **`nice 0` (3-page pre-rendered)**, recording `/proc/interrupts`, `/proc/softirqs`, `/proc/7/stat`, `/proc/<gklib_pid>/status`, and `mcu.last_stats`.
2. **Arm C (2 min)**: Add `netdev_budget_usecs=2000`, `netdev_budget=64`, `compaction_proactiveness=0`, `vblankoffdelay=200` on top of the winning user-space arm; verify **0 dropped vblanks over 20 runs** and zero `gklib` regression.
3. **Arm D (2 min)**: Measure integrated `kms_display.py` touch-down → first pixel p95 (`rp.py`) with `UI_NICE=0` and deferred `/dev/fb0` sync to confirm **p95 ≤ 25 ms** with no bimodality.
