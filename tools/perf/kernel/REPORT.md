# Kobra S1 Kernel & Embedded-System Performance Report

> [!CAUTION]
> **KERNEL BUG WARNING — DO NOT READ `/proc/rknpu/volt` OR BLIND-WALK VENDOR `/proc` / `/sys` TREES**
>
> On this firmware (`Linux 5.10.160`, `rknpu` v0.8.5), reading `/proc/rknpu/volt` triggers an immediate kernel **Oops** (`Internal error: Oops`, NULL pointer dereference in `rknpu_volt_show -> regulator_get_voltage`, `Comm: python`), tainting the kernel (`D`) and destabilizing subsequent hardware jobs (a later RGA job hung). This occurred twice during inspection (`inspect_deep.py` and `inspect_part2.py`, uptimes ~7655 s and ~7811 s), requiring a maintenance reboot. Both scripts have been disabled with a top-of-file abort guard.
>
> **Rules for all future tooling on this printer:**
> - **Never** glob, recursively walk, or `cat` directories under `/proc/rk*`, `/proc/rknpu`, `/sys/kernel/debug`, `/sys/class/*`, or `/proc/device-tree`.
> - Read only explicitly named, standard Linux procfs/sysfs files (e.g., `/proc/meminfo`, `/proc/<pid>/stat`, `/proc/vmstat`, `/proc/interrupts`).

---

## Scope and Method

This report is based on complete read-only kernel introspection captured before the lead halted live printer experiments (`inspect_dump.txt`, `inspect_deep.txt`, `inspect_part2.txt`, `inspect_part3.txt`, `inspect_extra.sh`, `check_vermagic.sh`), cross-referenced with already-measured paired panel data from the `pipeline` ([pipeline/REPORT.md](../pipeline/REPORT.md)), `stockload` ([stockload/REPORT.md](../stockload/REPORT.md), [profile.md](../stockload/results/profile.md)), `rga` ([rga/REPORT.md](../rga/REPORT.md)), and `bench` ([bench/BASELINE.md](../bench/BASELINE.md)) tracks.

Because live kernel-tweak runs were stopped after the `/proc/rknpu/volt` oops, **this track executed zero live kernel-parameter A/B runs on the panel**. Every recommendation below explicitly separates:
- **Verified facts** from direct inspection of this kernel,
- **Measured effects** already captured by partner tracks (`pipeline` nice +10 vs 0, `stockload` 64 s idle profile), and
- **Analytical recommendations** that still require clean back-to-back A/B verification in a post-reboot panel slot before deployment.

---

## 1. Kernel & System Inspection Findings

### 1.1 Kernel Build, Preemption, Tick Rate, and Clocks

| Property | Observed Value | Evidence / Implication |
|---|---|---|
| Kernel version | `Linux 5.10.160 #1 Mon Jan 26 11:47:23 CST 2026 armv7l` | GCC 8.3.0 (`arm-rockchip830-linux-uclibcgnueabihf`), Thumb-2 kernel |
| Module `vermagic` | `5.10.160 mod_unload ARMv7 thumb2 p2v8` | Confirms **UP (`!SMP`)**, **Thumb-2**, and **`CONFIG_PREEMPT` OFF** |
| Preemption model | **Non-preemptible / Voluntary (`CONFIG_PREEMPT` OFF)** | No `PREEMPT` in `/proc/version` or `vermagic`; `preempt_schedule` and `preempt_schedule_notrace` absent from `/proc/kallsyms`; `_cond_resched` present (matches Rockchip RV1106 5.10 defconfig `CONFIG_PREEMPT_VOLUNTARY=y`) |
| Tick rate (`HZ`) | **300 Hz** (`CLK_TCK = 100` userland) | Directly measured from `/proc/timer_list` `jiffies` delta (`+301` in `1.0044 s` = `299.7 Hz`); `sched_rr_timeslice_ms = 90` |
| Timers | `NO_HZ_IDLE` (`nohz_mode = 2`), `HIGH_RES_TIMERS` (1 ns res) | `arch_sys_counter` @ 24 MHz (41 ns resolution); `tick_sched_timer` + `hrtimer_wakeup` active |
| CPU clock (`armclk`) | **1,104 MHz** (`pll_apll`), fixed | `cpufreq` core symbols present, but **no cpufreq driver/policy exposed** under `/sys/devices/system/cpu/cpufreq/` |
| Thermal | `thermal_zone0` (`soc-thermal`): `mode = disabled`, `temp` returns `EINVAL` | Passive trips 75/85 °C, critical 115 °C; sensor/zone disabled |
| Hardware clocks | DDR `462 MHz` (924 MT/s), RGA2e `396 MHz` (gated idle), VOP `aclk 297 MHz` / `dclk 31.25 MHz` (`76.22 Hz` refresh), eMMC `198 MHz` (HS200), SDIO Wi-Fi `49.5 MHz` | From `clk_summary` |
| Kernel cmdline | `root=/dev/mmcblk0p9 rootfstype=squashfs rk_dma_heap_cma=18M coherent_pool=0 console=` | Empty `console=` (no serial console printk stall overhead) |

### 1.2 Features Compiled Out / Unavailable in This Kernel

These common Linux tuning mechanisms **do not exist** in this vendor kernel and cannot be used at runtime:

| Feature | Status | Proof |
|---|---|---|
| `/proc/config.gz` | Absent | `CONFIG_IKCONFIG_PROC` off |
| Cgroups (`cpu.shares`, `cpu.cfs_quota_us`, `memcg`, `blkio`) | **Disabled** | `/proc/cgroups` empty; no `cgroup`/`cgroup2` in `/proc/filesystems`; `/sys/fs/cgroup` absent; `cgroup_init` absent in `/proc/kallsyms` |
| Utilization clamping (`uclamp`) | **Disabled** | No `uclamp` symbols in `/proc/kallsyms` |
| CFS sysctls (`sched_latency_ns`, `sched_min_granularity_ns`, `sched_wakeup_granularity_ns`, `sched_features`) | **Not exposed** | `CONFIG_SCHED_DEBUG` off; `/proc/sys/kernel/sched_*` exposes only `sched_child_runs_first=0`, `sched_rr_timeslice_ms=90`, `sched_rt_period_us=1000000`, `sched_rt_runtime_us=950000`, `sched_deadline_period_{min,max}_us` |
| `zram` / `zsmalloc` | **Disabled** | No `/sys/block/zram*`, no `zram.ko` under `/oem/usr/ko/`, no `zram_`/`zsmalloc`/`zs_malloc` symbols in `/proc/kallsyms` |
| PSI, `schedstat`, `/proc/<pid>/sched`, `/proc/slabinfo`, `/proc/<pid>/stack` | **Disabled** | Files absent or empty (`CONFIG_PSI`, `CONFIG_SCHEDSTATS`, `CONFIG_SLUB_DEBUG` off) |
| BusyBox tools missing | `ionice`, `ethtool`, `v4l2-ctl`, `mkswap` absent | Present: `nice`, `renice`, `chrt`, `taskset`, `sysctl`, `iw`, `swapon` |

### 1.3 Scheduler Hierarchy, RT Threads, and Negative-Nice Kernel Workers

Inspecting every thread's policy, RT priority, nice value, and CPU share (`inspect_dump.txt`, cross-checked with `stockload/results/profile.md`) exposes the exact priority stack on this single Cortex-A7 core:

| Priority Tier | Policy / Pri / Nice | CFS Weight | Threads | Idle CPU% | Impact on UI & `gklib` |
|---|---|---:|---|---:|---|
| 1 (Highest) | `SCHED_FIFO` rt=90 | RT | `queue_work0`, `queue_work1`, `vcodec_thread_0` | 0.00% | Idle unless stock VPU/ISP runs |
| 2 | **`SCHED_RR` rt=89** | RT | **`ksoftirqd/0`** | 0.16–0.25% (spikes under burst) | **Preempts `gklib` and UI** whenever softirq overflows into `ksoftirqd` |
| 3 | `SCHED_FIFO` rt=50 | RT | `irq/58-fts_ts`, `card0-crtc0`, `irq/36-rga2`, `watchdogd`, `irq/42..44`, `irq/56` | ~0.00% | Touch IRQ, DRM CRTC flip worker, RGA2 IRQ — fast, short handlers |
| 4 | **`SCHED_FIFO` rt=1** | RT | **`RTW_RECV_THREAD`** (RTL8723DS Wi-Fi RX) | 0.75–1.50% | **Preempts `gklib` and UI** on every Wi-Fi RX burst |
| 5 | **`SCHED_OTHER` nice −20** | **88,761** | **`kworker/u3:*-uvcvideo`** (`WQ_HIGHPRI`) + idle rescuer wqs (`mmc_complete`, `fts_wq`, `kblockd`, `writeback`, etc.) | **5.0–7.4%** (170–207 ctxt/s) | **Beats `gklib` 28.4:1 and UI 807:1 in CFS!** Single largest high-priority preemption source at idle |
| 6 | `SCHED_OTHER` nice −10 | 9,548 | `krfcommd` | 0.00% | Idle Bluetooth RFCOMM |
| 7 | **`SCHED_OTHER` nice −5** | **3,121** | **`gklib`** (12 threads — Klipper host) | **7.9–12.2%** (904–1079 vol, 43–55 nonvol ctxt/s) | **PROTECTED FLOOR.** MCU stats healthy: `srtt=1 ms`, `rttvar=0`, `rto=25 ms`, `bytes_retransmit=0`, `stalled_bytes=0` |
| 8 | `SCHED_OTHER` nice 0 | **1,024** | `moonraker` (3.3–8.4%), `mjpg_streamer` (1.6–2.3%), `gkapi` (0.4–0.6%), `rinkhals-web` (0.4–0.5%), `kworker/0:*`, `RTW_XMIT`/`RTWHALXT` | ~10–16% | Competes with UI during every redraw |
| 9 (Lowest active) | **`SCHED_OTHER` nice +10** | **110** | **`python main.py` (our UI)** | 1.6% idle / 5–45% active | **Starved 9.3:1 against a single runnable `nice 0` daemon (`110 / (1024+110) = 9.7%` CPU share)!** |

> [!IMPORTANT]
> **Critical scheduling constraint:** Because `gklib` runs at **`SCHED_OTHER nice -5`** (not RT), **any** `SCHED_FIFO` or `SCHED_RR` thread (even at the lowest RT priority `1`) executes strictly **above** `gklib` in Linux. Therefore, a UI or touch thread **cannot** use `SCHED_FIFO`/`SCHED_RR` without violating the safety requirement never to raise anything above `gklib`. The safe ceiling strictly below `gklib` is CFS **`nice -4..0`**.

### 1.4 The 11 Permanent D-State Tasks (High Load Average Explained)

The permanent load average of `~13–14` on an idle printer is **not** I/O saturation or CPU starvation — it is caused by **11 vendor driver kernel threads permanently sleeping in uninterruptible states (`TASK_UNINTERRUPTIBLE` / `TASK_KILLABLE`)**:

- **6 threads from `rockit.ko` (Rockchip media framework):**
  - `vlog` (270), `vsys` (271), `vrga` (272), `vpss` (273), `vrgn` (274): blocked in `down()` (`0.0%` CPU) — classic vendor driver pattern using `down()` instead of `down_interruptible()`.
  - `vmcu` (275): blocked in `msleep()` (`0.08–0.1%` CPU, ~56–67 wakes/s).
- **5 threads from `RTL8723DS.ko` (Realtek Wi-Fi):**
  - `RTW_XMIT_THREAD` (1604), `RTW_RECV_THREAD` (1605, `SCHED_FIFO 1`), `RTW_CMD_THREAD` (1606), `RTWHALXT` (1607, 1608): all blocked in `down_killable()` (`TASK_KILLABLE` includes `TASK_UNINTERRUPTIBLE`, so Linux counts them in load average).

Total: `5 + 1 + 5 = 11.0` permanent phantom load average.

### 1.5 IRQ and Softirq Rates

Comparison of our 8.0 s capture (`inspect_dump.txt`) and `stockload`'s 64.4 s clean deployed profile (`stockload/results/profile.md`):

| Source | Kernel Track (8 s) | Stockload (64 s) | Device / Role |
|---|---:|---:|---|
| `IRQ 48` (`dw-mci`) | 645.2 /s | 805.5 /s | `ffaa0000.mmc` (**mmc1 = SDIO RTL8723DS Wi-Fi**; elevated during active SSH/LAN) |
| `IRQ 17` (`arch_timer`) | 586.3 /s | 575.8 /s | System tick (300 Hz) + hrtimers |
| `IRQ 57` (`xhci-hcd:usb1`) | 441.8 /s | 441.6 /s | USB host: **Integrated Camera** (`13d3:784b`, 1280×720 MJPEG) + **ACE** (`28e9:018a`, 12 Mbps) |
| `IRQ 33` (`ttyS3`) | 135.4 /s | 135.3 /s | **Klipper MCU serial UART** (`gklib` ↔ STM32F103) |
| `IRQ 47` (`dw-mci`) | 6.6 /s | 35.5 /s | `ffa90000.mmc` (`mmc0` = eMMC flash) |
| `IRQ 34` (`ttyS5`) | 5.6 /s | 5.6 /s | Secondary serial peripheral |
| `IRQ 37` (`ff990000.vop`) | 0.0 /s | 0.0 /s | Display VOP vblank (0/s on fbdev; **76.2/s** during KMS flips, stays on for `drm.vblankoffdelay = 5000 ms` after idle!) |
| **Softirq `TASKLET`** | 569.7 /s | 686.9 /s | USB xHCI + SDIO/MMC + UART tasklets |
| **Softirq `HI`** | 265.5 /s | 250.0 /s | High-priority tasklets (Wi-Fi / xHCI) |
| **Softirq `RCU`** | 173.1 /s | 116.6 /s | RCU callbacks |
| **Softirq `TIMER`** | 75.0 /s | 69.0 /s | Timer wheel |
| **Softirq `NET_RX`** | 60.2 /s | 74.0 /s | Network RX (`netdev_budget=300`, `netdev_budget_usecs=6666` = 6.67 ms max burst!) |
| **Softirq `BLOCK`** | 2.1 /s | 3.2 /s | eMMC block completion |

### 1.6 Memory, CMA, tmpfs, VM Sysctls, and OOM Behavior

- **Physical RAM vs `MemTotal` vs CMA (major finding):**
  - Physical DRAM: `262,144 KiB` (256 MiB).
  - `MemTotal`: `217,880 KiB` (212.8 MiB, `zone Normal managed = 54,470 pages`).
  - **CMA (`34,816 KiB` = 34 MiB) is carved out outside `MemTotal`:**
    - `linux,cma`: `16,384 KiB` total, **`2,240 KiB` used** (framebuffer + DMA).
    - `rk-dma-heap-cma` (`rk_dma_heap_cma=18M`): `18,432 KiB` total, **`12 KiB` used** (`vmpi`).
    - **`32,564 KiB` (`CmaReleased`) sits unused** in Rockchip's CMA pools (`zone Normal cma = 0`). Crucially for the KMS and RGA tracks, DRM dumb buffers and `rk-dma-heap-cma` allocations draw from this 32.5 MiB idle pool rather than depleting `MemAvailable` (only CPU-side shadow buffers eat `MemAvailable`).
- **tmpfs mounts:** `/tmp`, `/run`, `/dev/shm`, plus Rinkhals overlay mounts (`/lib`, `/usr`, `/bin`, `/sbin`, `/opt`, `/etc`) each have `size=107440k` (~104.9 MiB) backed by RAM; total live `Shmem` is only `5,792 KiB` (~5.7 MiB).
- **VM watermarks & reclaim settings (`/proc/zoneinfo` + `/proc/sys/vm/*`):**
  - `min_free_kbytes = 1853` (`min = 463` pages = `1,852 KiB`), `watermark_scale_factor = 10` (0.1%) → `low = 578` pages (`2,312 KiB`), `high = 693` pages (`2,772 KiB`).
  - **Gap between `low` and `min` is only `115` pages (`460 KiB`)!** Any sudden `1.5–2 MiB` allocation (e.g., full-screen image buffer or Moonraker JSON spike) can plunge straight from `low` past `min` into **synchronous direct reclaim** on the UI thread instead of letting `kswapd0` reclaim asynchronously.
  - `compaction_proactiveness = 20`: wakes `kcompactd0` (~2.1 ctxt/s at idle in `stockload/profile.md`) to migrate pages for high-order buddy blocks even though DRM/RGA/ISP use dedicated CMA pools.
  - `dirty_background_ratio = 10`, `dirty_ratio = 20`, `dirty_writeback_centisecs = 500` (5 s), `dirty_expire_centisecs = 3000` (30 s): observed `Dirty: 4,468 KiB` during normal activity, which can create writeback bursts on the 2-deep eMMC queue.
  - `vfs_cache_pressure = 100`, `workingset_refault_file = 22,740` (~7.5/s during active inspection) — file-backed page cache (fonts, thumbnails, binaries) is actively evicted and refaulted.
  - `overcommit_memory = 1` (always overcommit) with `Committed_AS = 210,868 KiB` vs `CommitLimit = 108,940 KiB`.
  - `KSM`: compiled in, currently disabled (`/sys/kernel/mm/ksm/run = 0`, `pages_shared = 0`).
  - `timerslack_ns`: default `50000` ns (50 µs) for all processes; verified writable on `/proc/self/timerslack_ns` (`50000 -> 1000`).
- **OOM scores explain the 15:00 EST `K3SysUi` OOM kill:**

| Process | PID | RSS (MiB) | `oom_score_adj` | `oom_score` | Risk |
|---|---:|---:|---:|---:|---|
| `K3SysUi` (paused stock UI) | 923 | 34.2 | 0 | **774** | **#1 OOM victim today** (kills stock fallback!) |
| `moonraker.py` | 1520 | 33.0 | 0 | **770** | #2 victim |
| `python main.py` (our UI) | 1066 | 26.2 | 0 | **748** | #3 victim |
| `gklib` (Klipper host) | 899 | 11.9 | 0 | **704** | #4 victim (kills active print!) |
| `gkapi` | 922 | 9.7 | 0 | **696** | Breaks MQTT job control |
| `mjpg_streamer` | 1522 | 8.3 | 0 | **692** | Camera stream |

### 1.7 Flash I/O, DRM/VOP, RGA, Camera, and Wi-Fi Driver Parameters

- **Flash (`mmcblk0`, 7.28 GiB eMMC HS200):** `scheduler = [mq-deadline] none`, `read_ahead_kb = 128`, `nr_requests = 2`, `rotational = 0`, `rq_affinity = 1`, `nomerges = 0`, `iostats = 1`; `/sys/kernel/debug/fault_around_bytes = 65536`. `/useremain` (`mmcblk0p17`) is mounted `ext4` **without journal**; `/userdata`, `/ac_lib`, `/ac_app` use `ext4` ordered mode.
- **DRM/VOP (`ff990000.vop`):** Single plane `VOP0-win1-0` (`XR24`, 800×480, pitch 3200, `DPI-1` `RGB666_1X18`, `800x480p76`, `rotation=1` — no hardware rotation). Writable param `/sys/module/drm/parameters/vblankoffdelay = 5000` ms; `timestamp_precision_usec = 20`.
- **RGA (`rga3.ko` v1.2.25):** `rga2` core 4, `hw_version 3.3.87975`, `NONE_MMU`, `396 MHz`, `irq 36` (`SCHED_FIFO 50`).
- **USB Camera (`uvcvideo`):** `nodrop=0`, `timeout=5000`, `quirks=4294967295`. Unbound workqueue `kworker/u3:*-uvcvideo` runs at `nice -20` (`WQ_HIGHPRI`) and is not exposed under `/sys/devices/virtual/workqueue/` (only `writeback` is exposed).
- **Wi-Fi (`RTL8723DS`):** `iw dev wlan0 get power_save` → **`Power save: on`** (`rtw_power_mgnt=2`, `rtw_lps_level=1`, `rtw_smart_ps=2`, `rtw_en_napi=1`, `rtw_en_gro=1`).

---

## 2. Recommended Runtime Tweaks

> All commands below are **purely runtime and reversible** (no kernel/boot/Rinkhals/Anycubic/Wi-Fi/`gklib` modifications). Because live panel runs were stopped by the lead after the `/proc/rknpu/volt` oops, items not already paired-measured by `pipeline` should be validated in a single post-reboot paired A/B slot (checking UI frame times, touch latency, `MemAvailable >= 60 MiB`, `gklib` CPU & voluntary/involuntary context switches, and Moonraker `mcu.last_stats` `srtt`/`rto`/`bytes_retransmit`/`stalled_bytes`).

### (A) Safe to Apply at App Start (Suitable for `kobra-ui.sh`)

#### A1. Make our restartable UI the first OOM victim (`oom_score_adj = +250`)
- **Why:** Today `K3SysUi` (`oom_score 774`) and `moonraker` (`770`) sit ahead of `main.py` (`748`), which is why the 15:00 EST memory spike killed `K3SysUi`. Setting `+250` on our own UI process raises its `oom_score` to `~998`, guaranteeing our supervisor-restarted UI dies first before `K3SysUi`, `moonraker`, or `gklib`.
- **Measured/expected effect:** Zero CPU/RAM overhead; strictly improves print & appliance resilience.
- **Apply in `kobra-ui.sh`** (inside a subshell right before `exec` of `main.py`, so `kobra-ui.sh` itself stays at `0`):
  ```sh
  (echo 250 > /proc/self/oom_score_adj 2>/dev/null || true; exec nice -n 0 python main.py) >> $OUT 2>&1
  ```
- **Revert:** Remove `echo 250 > /proc/self/oom_score_adj` (or `echo 0 > /proc/<ui_pid>/oom_score_adj` live).

#### A2. Raise UI CFS priority from `nice +10` to `nice 0` (strictly below `gklib` at `nice -5`)
- **Why:** At `nice +10` (CFS weight `110`), `main.py` receives only **9.7%** of CPU when contending with a single runnable `nice 0` daemon (`moonraker` or `mjpg_streamer`, weight `1024`). At **`nice 0`** (weight `1024`), the UI gets an equal **50%** share against `moonraker` (a **5.1×** improvement under contention) while `gklib` (`nice -5`, weight `3121`) still holds a **3.05:1** (`75.3%` vs `24.7%`) scheduling advantage and wakeup preemption preference.
- **Measured evidence (`pipeline/REPORT.md`, paired post-reboot run):** Moving `main.py` from `nice +10` to `nice 0` cut small-frame p95 refresh time from **`13.24–40.00 ms`** to **`9.75–19.66 ms`** and raised small redraw rate from `49.18–53.88/s` to **`56.04–60.75/s`**, while idle `gklib` CPU remained unchanged (`7.86–7.97%` at `nice 0` vs `7.92–8.98%` at `nice +10`).
- **Extra safety refinement (optional in `main.py`):** Launch at `nice 0` (so the main LVGL/touch thread runs at `nice 0`), and have `moon.py` worker threads call `os.setpriority(os.PRIO_PROCESS, 0, 10)` on startup so background HTTP/ZIP/metadata threads stay at `nice +10`.
- **Apply in `kobra-ui.sh`:** Change `nice -n 10 python main.py` → `nice -n 0 python main.py`.
- **Revert:** `renice 10 <ui_pid>` (and restore `nice -n 10` in `kobra-ui.sh`).

#### A3. Disable proactive background memory compaction (`vm.compaction_proactiveness = 0`)
- **Why:** Default `20` periodically wakes `kcompactd0` (~2.1 ctxt/s at idle) on this single-core CPU to defragment high-order buddy blocks, causing micro-stalls even though DRM/RGA/ISP allocate contiguous memory from dedicated CMA pools (`linux,cma` + `rk-dma-heap-cma`). On-demand compaction remains fully functional if a high-order allocation ever occurs.
- **Expected effect:** Eliminates background `kcompactd0` latency jitter with zero RAM cost and zero risk to `gklib`.
- **Apply in `kobra-ui.sh`:**
  ```sh
  echo 0 > /proc/sys/vm/compaction_proactiveness 2>/dev/null || true
  ```
- **Revert:** `echo 20 > /proc/sys/vm/compaction_proactiveness`.

#### A4. Switch eMMC I/O scheduler to `none` and disable block `iostats`
- **Why:** `mmcblk0` is non-rotational eMMC (`rotational=0`) with a 2-slot queue (`nr_requests=2`). `mq-deadline` adds per-I/O sorting/timer/lock overhead on the single core with essentially nothing to reorder in a 2-deep queue; `iostats=1` adds per-request timestamp/counter work.
- **Expected effect:** Slightly lower kernel CPU and I/O dispatch overhead during Files thumbnail loading and mmap turntable reads. (Verify back-to-back A/B on cold flash reads.)
- **Apply in `kobra-ui.sh`:**
  ```sh
  echo none > /sys/block/mmcblk0/queue/scheduler 2>/dev/null || true
  echo 0 > /sys/block/mmcblk0/queue/iostats 2>/dev/null || true
  ```
- **Revert:**
  ```sh
  echo mq-deadline > /sys/block/mmcblk0/queue/scheduler
  echo 1 > /sys/block/mmcblk0/queue/iostats
  ```

#### A5. Shorten DRM idle vblank shutoff (`drm.vblankoffdelay = 200` ms)
- **Why:** Currently `5000` ms. Once KMS page-flipping is active, every single tap or status update leaves `IRQ 37` (`ff990000.vop`) firing at **76.2 Hz for 5 full seconds** (~381 interrupts) after animation stops. Lowering to `200` ms shuts off VOP vblank IRQs ~15 frames after the last flip, saving ~365 IRQs per idle transition while keeping vblank enabled continuously during active 60 Hz motion.
- **Apply in `kobra-ui.sh`:**
  ```sh
  echo 200 > /sys/module/drm/parameters/vblankoffdelay 2>/dev/null || true
  ```
- **Revert:** `echo 5000 > /sys/module/drm/parameters/vblankoffdelay`.

#### A6. Tighten UI process timer slack (`timerslack_ns = 1000`, optional / low impact)
- **Why:** Default `timerslack_ns` is `50000` ns (50 µs = 0.3% of a 16.6 ms frame). Verified writable via `/proc/self/timerslack_ns`. Safe and zero-risk, though expected frame-time impact is negligible (<0.1 ms) because 50 µs is tiny relative to LVGL render times.
- **Apply in `kobra-ui.sh`:**
  ```sh
  echo 1000 > /proc/self/timerslack_ns 2>/dev/null || true
  ```
- **Revert:** `echo 50000 > /proc/<ui_pid>/timerslack_ns`.

---

### (B) Needs Owner Choice (System-Wide Trade-Offs or Print-Time Verification Needed)

1. **Higher UI CFS priority (`nice -2` or `nice -3`, weight `1586–1991`, vs `gklib` `-5` weight `3121`):**
   - Gives the UI a **1.55–1.94:1** CFS advantage *over* `moonraker` (`nice 0`) while remaining strictly below `gklib` (`nice -5`).
   - **Trade-off / requirement:** Before using negative `nice` during an active print, run a paired A/B test under print load (or dry-run print) verifying zero increase in `gklib` involuntary switches and zero MCU `retransmit`/`stalled_bytes`/`srtt` regression. Alternatively, apply `nice -2` only while `print_stats.state` is idle (`standby`/`complete`/`cancelled`) and drop to `nice 0` (or `+10`) when printing/unknown.
2. **VM watermark, cache-pressure, and writeback tuning:**
   - Candidate set:
     - `vm.watermark_scale_factor = 100` (default `10`; widens `low−min` from `460 KiB` to `~2.1 MiB` so `kswapd0` reclaims asynchronously before a 1.5 MiB UI allocation stalls in direct reclaim; leaves `min_free_kbytes = 1853` untouched so usable RAM is not permanently reduced).
     - `vm.vfs_cache_pressure = 50` (default `100`; retains dentry/inode caches for G-code thumbnails/fonts longer).
     - `vm.dirty_background_bytes = 2097152` (2 MiB) and `vm.dirty_bytes = 8388608` (8 MiB) (replaces default ratios `10%`/`20%` to prevent multi-MiB dirty bursts stalling eMMC).
   - **Revert:** `echo 0 > /proc/sys/vm/dirty_background_bytes; echo 0 > /proc/sys/vm/dirty_bytes; echo 10 > /proc/sys/vm/dirty_background_ratio; echo 20 > /proc/sys/vm/dirty_ratio; echo 10 > /proc/sys/vm/watermark_scale_factor; echo 100 > /proc/sys/vm/vfs_cache_pressure`.
   - **Why owner choice:** Modifies global VM reclaim policy; needs a paired post-reboot check confirming `MemAvailable` remains comfortably above the 60 MiB floor and `kswapd0` doesn't churn CPU.
3. **Flash `read_ahead_kb` and `fault_around_bytes` tuning:**
   - Default `read_ahead_kb = 128`, `fault_around_bytes = 65536`.
   - Trade-off: larger values (`256` / `262144`) accelerate sequential 512 KiB mmap turntable sweeps; smaller values (`32` / `16384`) avoid pulling unused pages into RAM on small random PNG/font reads. Choose after paired A/B measurement on the integrated turntable + Files workload.
4. **Explicit OOM protection for stock critical daemons (`gklib` and `K3SysUi`):**
   - `echo -500 > /proc/$(pidof_gklib)/oom_score_adj` and `echo -200 > /proc/$(pidof_k3)/oom_score_adj` would make it nearly impossible for OOM to kill Klipper or `K3SysUi`.
   - **Why owner choice:** Modifies `/proc` state of stock processes outside our app; strictly requires owner approval (A1 already protects them indirectly by putting `main.py` at `+250`).
5. **Camera (`kworker/u3:*-uvcvideo`, 5.0–7.4% CPU at `nice -20`) & Wi-Fi (`RTL8723DS`):**
   - **Camera:** `kworker/u3:*-uvcvideo` is the single largest high-priority preemption source on the printer (`nice -20`, weight `88,761`). Lowering camera resolution (`640×480`) or disabling unused capture via Rinkhals settings (documented by `stockload` in [RINKHALS-CONFIG.md](../stockload/RINKHALS-CONFIG.md)) is far cleaner and safer than renicing kernel worker threads (whose unbound `WQ_HIGHPRI` pool spawns replacement workers at `-20` anyway).
   - **Wi-Fi (`RTL8723DS`):** `power_save` is currently `on`, `IRQ 48` runs at 645–806/s under SSH/LAN traffic, and `RTW_RECV_THREAD` runs at `SCHED_FIFO 1` (0.75–1.5% CPU). Do **not** alter Wi-Fi automatically from `kobra-ui.sh` (risk of losing LAN connectivity); leave as owner choice only.
6. **Reclaiming idle 34 MiB CMA (long-term / non-runtime):**
   - `32.5 MiB` of physical RAM sits unused across `linux,cma` (16 MiB) and `rk_dma_heap_cma=18M` (18 MiB). Reducing `rk_dma_heap_cma` requires a boot-argument change (out of scope for runtime tweaks and requires verifying peak CMA needs of stock camera/VPU/RGA/KMS).

---

### (C) Don't (Unsafe, Unavailable, or Counterproductive)

| Idea | Verdict | Why |
|---|---|---|
| Reading `/proc/rknpu/volt` or globbing `/proc/rk*` / `/sys/kernel/debug` | **NEVER** | Triggers a kernel **Oops** (`rknpu_volt_show -> regulator_get_voltage`), taints kernel `D`, and destabilizes RGA/subsystems. |
| `SCHED_FIFO` or `SCHED_RR` for UI or touch thread (even `rt_prio = 1`) | **DON'T** | `gklib` is `SCHED_OTHER nice -5`. Any RT priority (1..99) strictly preempts `gklib`, violating print safety and risking Klipper MCU timeouts. |
| Cgroups (`cpu.shares`, `uclamp`, `memcg`) | **UNAVAILABLE** | `CONFIG_CGROUPS` and `CONFIG_UCLAMP_TASK` are compiled out of this kernel. |
| CFS sysctls (`sched_latency_ns`, `sched_min_granularity_ns`, `sched_wakeup_granularity_ns`) | **UNAVAILABLE** | `CONFIG_SCHED_DEBUG` is compiled out; those sysctls do not exist. |
| `zram` compressed swap | **UNAVAILABLE** | `CONFIG_ZRAM` and `zsmalloc` are not compiled in and no `zram.ko` exists. |
| Swapfile on eMMC flash (`/sbin/swapon`) | **DON'T** | Although `CONFIG_SWAP=y`, swapping to a 2-deep eMMC queue causes multi-millisecond synchronous I/O stalls on the single core and wears eMMC flash. |
| `vm.overcommit_memory = 2` | **DON'T** | `Committed_AS` (`210.9 MiB`) already exceeds `CommitLimit` (`108.9 MiB`); setting `2` will immediately break `fork()` and `malloc()`. |
| Enabling KSM (`/sys/kernel/mm/ksm/run = 1`) | **DON'T** | KSM only scans memory marked `madvise(MADV_MERGEABLE)`; none of the printer's processes use it, so `ksmd` would wake every 20 ms for zero RAM saved. |
| Global `echo 3 > /proc/sys/vm/drop_caches` | **DON'T** | Evicts active Python libs, Inter TTF fonts, and thumbnails, causing refault storms (`workingset_refault_file`) and latency spikes. |
| Trying to kill/unload `rockit` or `RTL8723DS` to lower loadavg `~13` | **DON'T** | The 11 D-state tasks are a harmless load-average accounting artifact (`down()`/`down_killable()`/`msleep()`); `rockit` uses ~0% CPU and `RTL8723DS` is active Wi-Fi. |
| Lowering `ksoftirqd/0` (`SCHED_RR 89`) or touching `gklib` (`nice -5`) | **DON'T** | Risks stalling USB/UART/MMC softirq completion or starving Klipper host timing during prints. |

---

## 3. Artifacts in `scratch/perf/kernel/`

- Raw inspection captures (read-only): [inspect_dump.txt](inspect_dump.txt), [inspect_deep.txt](inspect_deep.txt), [inspect_part2.txt](inspect_part2.txt), [inspect_part3.txt](inspect_part3.txt)
- Safe read-only scripts: [status.sh](status.sh), [inspect_kernel.py](inspect_kernel.py), [inspect_part3.py](inspect_part3.py), [inspect_extra.sh](inspect_extra.sh), [check_vermagic.sh](check_vermagic.sh)
- **Disabled scripts (caused the `/proc/rknpu/volt` oops):** [inspect_deep.py](inspect_deep.py), [inspect_part2.py](inspect_part2.py) (both now immediately exit with an error explaining the oops)
- Unexecuted A/B harness prepared before the stop (kept for optional future post-reboot use by the lead): [kernel_exp.py](kernel_exp.py), [kernel-panel.sh](kernel-panel.sh), [run_experiments.sh](run_experiments.sh), [analyze_results.py](analyze_results.py)
