# Rockchip RGA on the Kobra S1

Keep the pipeline's software rotation for KMS. The RGA path saved 0.91 ms of CPU per full-screen flush. Median flush latency rose 1.74 ms and median refresh-to-page-flip latency rose 6.98 ms. A third RGA run timed out. The results do not justify an app patch or an enable switch.

## KMS comparison on the printer

Two complete full-screen pairs ran in one slot in software–RGA–RGA–software order, at nice +10, with eight untimed refreshes and 36 sampled refreshes per run. Each arm contributed 72 samples. The final software run had no completed RGA mate and is excluded from the figures. [Raw panel trace](results/comparison/session.log)

| Full-screen time | Software KMS median / p95 | RGA KMS median / p95 | Software then RGA median range across runs |
| --- | ---: | ---: | --- |
| Flush CPU | 7.02 / 7.31 ms | 6.12 / 6.37 ms | 7.02–7.04 / 6.10–6.12 ms |
| Flush elapsed | 8.96 / 133.39 ms | 10.70 / 69.37 ms | 8.59–9.27 / 10.56–11.46 ms |
| Refresh CPU | 9.63 / 9.99 ms | 8.72 / 9.11 ms | 9.63–9.65 / 8.72–8.74 ms |
| Refresh to page flip | 18.36 / 170.14 ms | 25.34 / 98.73 ms | 12.78–25.40 / 25.34–25.39 ms |

Full-screen flush CPU fell 13% and median flush elapsed time rose 19%. The RGA flush median was slower in both pairs. System idle was 5.4% and 0.0% for software and 0.0% for both RGA runs. The variable software wall times and large outliers limit conclusions about latency tails.

The inactive-page 17 × 13 smoke blit matched all 384,000 32-bit words. Both complete RGA runs logged all 36 measured KMS flip events. Eight distinct RGB checkpoints per run matched the software path and the selected CRTC framebuffer, with both pages covered. Consecutive redraws changed the colors in the mapped source, which exercised the cache handoff. The inactive-page writes and flip events establish software-side presentation ordering. Optical tearing was not measured.

The watchdog killed the third RGA process at 22 seconds. The interrupt count rose from 1 to 93 across the slot, accounting for the probe, 90 jobs in the two complete RGA runs and one job in the interrupted run. The log delta shows RGA handle release at process exit. It identifies no kernel oops or driver-reported error, and the stall location is unresolved. The runner stopped before the 240 × 72 and 31 × 19 timing trials. Sampled `MemAvailable` was at least 72,068 KiB in completed arms. The runner verified exactly one deployed `python main.py` at PID 1066 and released the lock. [Interrupt snapshot](results/comparison/irq-after.txt) · [Kernel log](results/comparison/dmesg-after.txt) · [Restore trace](results/comparison/session.log)

## First panel slot

A single hardware job rotated a 17 × 13 rectangle from padded 80-byte rows at logical (23, 37). All 384,000 framebuffer words matched the software expectation, including unchanged pixels outside the mirrored rectangle. The RGA interrupt count went from 0 to 1. The first LVGL benchmark then hit a Python CFFI pointer-type rejection before submitting an RGA refresh. The runner stopped, verified exactly one deployed `python main.py` from the deployed directory, and released the lock. The callback now casts the binding's `uint8_t *` to the helper's `const unsigned char *` explicitly. [First panel trace](results/first/session.log)

## Hardware and memory path

The printer exposes RGA driver 1.2.25 and an RGA2e core with hardware version 3.3.87975. The matching RV1106 entry in Rockchip's driver source declares `RGA_NONE_MMU`. The boot message from `rga_iommu_bind` also appears when a core without an MMU is selected as the default mapper. The normal LVGL heap allocation therefore cannot be assumed to be suitable for DMA. [RV1106 hardware configuration](https://github.com/LuckfoxTECH/luckfox-pico/blob/main/sysdrv/source/kernel/drivers/video/rockchip/rga3/rga_hw_config.c) · [Default mapper selection](https://github.com/LuckfoxTECH/luckfox-pico/blob/main/sysdrv/source/kernel/drivers/video/rockchip/rga3/rga_iommu.c)

The helper allocates a 1,536,000-byte contiguous draw buffer via `/dev/rk_dma_heap/rk-dma-heap-cma` and maps it for CPU rendering. It exports both pipeline KMS framebuffers via the 5.10 GETFB ABI and PRIME. It checks the 800 × 480 layout and 3,200-byte pitch. Where GETFB2 is available, the helper also verifies the XRGB8888 fourcc, GEM offset, and modifier. The source and both destinations are imported once. Each blit closes CPU access to the draw buffer with `DMA_BUF_IOCTL_SYNC END`, submits a synchronous 180° job, and opens CPU access again with `START`. [Rockchip heap UAPI](https://github.com/LuckfoxTECH/luckfox-pico/blob/00aee4108ab9ee72f21d0b1ab83fb0afd5cac134/sysdrv/source/kernel/include/uapi/linux/rk-dma-heap.h) · [Linux DRM UAPI](https://docs.kernel.org/gpu/drm-uapi.html)

Both KMS arms rotate each new region into the CPU shadow, which repairs damage carried over from the previous frame. The control also rotates into the inactive KMS page with `lv_draw_sw_rotate`. The candidate makes that second write with RGA. Both submit the same page flip after the final flush once all writes have completed. A completed page flip is required before reusing the other page. The original single-page fbdev experiment can establish memory correctness only. The KMS path changes scanout at vblank, and optical checks are outside this benchmark. [Pipeline scanout source](../pipeline/kms_display.py)

## Build and run

```powershell
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/rga/fetch-reference.sh
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/rga/build.sh
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/rga/run-panel.sh trial
```

Use the WSL invocation from PowerShell with the full script paths. The build uses Clang and LLD 18 and the installed Rinkhals headers and libraries cached by `lvglbuild` in `/home/z/lvglbuild-work/sysroot`. The helper links the vendor's Apache-2.0 ARM hard-float uClibc archive from librga commit `2b32edcb97b601b25683e2941d888c8515da6d55`. The only exported functions are `kobra_rga_open`, `kobra_rga_pixels`, `kobra_rga_rotate`, and `kobra_rga_close`. [Rockchip librga release tree](https://github.com/airockchip/librga/tree/2b32edcb97b601b25683e2941d888c8515da6d55)

The runner stages files on flash, waits its turn in the panel FIFO, confirms the printer is idle via a Moonraker GET, and saves the driver's interrupt count and relevant kernel log lines. The synthetic workload has no Moonraker client and does not inject touch. A single 17 × 13 padded-source blit must match every 32-bit word in an inactive KMS page before the runner continues. The comparison interleaves software and RGA for full-screen, alternating 240 × 72, and fixed 31 × 19 damage. Flush measurements run from LVGL's flush start event to its flush finish event, with main-thread CPU time and elapsed wall time. Refresh CPU includes LVGL rendering and its worker. Each test waits for its flip so a refresh start can be paired with the actual KMS event timestamp. RGB checkpoints verify both mapped scanout pages against the active CRTC and the software path.

The test helper is loaded through CFFI by `panel.py`. The KMS caller passes its DRM file descriptor and its two framebuffer IDs to `kobra_rga_open`, renders LVGL into the pointer returned by `kobra_rga_pixels`, and passes the idle page index and logical damage rectangle to `kobra_rga_rotate`. Each job synchronizes the full 1.46 MiB contiguous source, even for a tiny region. The experiment leaves open how much of the elapsed cost came from that synchronization, the synchronous job and scheduling. The extra contiguous allocation also competes with other hardware clients.

## Other operations

The RV1106 RGA2e supports scaling, format conversion, fills and blending. Thumbnail decode and the turntable's flash-backed ARGB frames need a physically contiguous staging buffer before RGA can read them. A bounded DMA-buffer pool with decode directly into it could avoid this copy for a large opaque frame. A large translucent turntable image could use hardware blending only if the compositor provides compatible buffers and clipping. Neither path was benchmarked. The RV1106 media block lists JPEG encode and VEPU, and the device audit found no decoder, so no MPP decode was attempted. [Rockchip RGA guide](https://github.com/airockchip/librga/blob/main/docs/Rockchip_Developer_Guide_RGA_EN.md) · [RV1106 brief datasheet](https://www.rock-chips.com/uploads/pdf/2022.8.26/191/RV1106%20Brief%20Datasheet.pdf)
