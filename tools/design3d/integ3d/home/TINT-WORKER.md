# Native tint worker

Ship `hero_tint_worker` as an executable beside `hero3d.py` and `hero_tint.py`. Integ calls the existing retained Home API, which reads the existing cache layout and renders live filament layers when the executable is absent. The standalone Python generator provides the pixel reference.

The parent starts the nice-19 child at **68 MiB** `MemAvailable`, measured again after writing the frame plan and immediately before spawning. Below **66 MiB** during a run, the parent sends SIGTERM and reaps the exited child on a subsequent poll. A retry requires the 68 MiB start gate. The child's independent **63 MiB** guard runs before allocation, before each output, and before marking the cache complete. A stopped job keeps the atomic frame files for resumption. Printing, a tint change, and detach still stop the running job.

The child reads the parent's validated frame plan and reuses a base, layer, and compressed buffer. It draws the LVGL-equivalent normal patch and additive mask, then writes each frame atomically. The host replay uses the shipped Home hook and checks 288 live/cached frame pairs and eight frame-zero comparisons against the dithered masters. The lifecycle probe checks the start and cancel boundaries, late admission, reaping, and resumption at the child guard.

The benchmark records one 144-output run per colour and platform on pack `c52b0a1b`. RSS comes from `VmHWM` in `/proc/<pid>/status`.

| Colour | Host peak RSS | Host output fps | Cortex-A7 emulated output fps | Cache bytes |
| --- | ---: | ---: | ---: | ---: |
| `FFFFFF` | 2,320 KiB | 17.54 | 7.14 | 11,620,135 |
| `E53935` | 2,020 KiB | 23.54 | 8.15 | 11,641,402 |

The Python reference peaked at 16,568 KiB and 17,200 KiB. Cortex-A7 emulation matched both outputs and measured 10,892–10,900 KiB including QEMU. Printer memory remains for the integration capture to measure. [Full-job measurements](checks/tint-native/tint-native.json) · [Build script](build-tint-worker.sh) · [SHA-256 manifest](SHA256SUMS)
