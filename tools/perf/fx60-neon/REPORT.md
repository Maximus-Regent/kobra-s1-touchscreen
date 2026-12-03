# FX60 CPU compositor

The compositor uses the pipeline’s existing two KMS scanout pages. A native C worker composites into the retired page and submits a vblank-synchronized DRM page flip. The app animates the 696 × 480 content area and updates the rail selection on the first flip. The fallback keeps the 76.22 Hz panel cadence with 22 distinct slide positions and 17 fade steps at cubic ease-out. [Pipeline implementation](../pipeline/REPORT.md#atomic-display-updates)

## Implementation

- **Slide** uses two row spans with either libc memcpy or a Cortex-A7 NEON copy. The NEON copy aligns the destination to 64 bytes and prefetches the source. Its 22 vblanks take about 289 ms.
- **Fade** blends XRGB8888 channels in 64-byte groups with 8-bit weights and rounded NEON multiply-accumulate. The opacity endpoints copy the exact source bytes. The compositor compares rows once and skips identical content rows after initializing each page. Its 17 vblanks take about 223 ms.
- **Preparation** reuses the display pipeline’s rotated shadow as the outgoing snapshot and redirects one LVGL refresh into the incoming snapshot. The incoming screen is already the input target. A press signals the worker to finish and immediately returns to LVGL. The app hands the final image back to the display pipeline after the worker’s completion.
- **Ownership** stays with one DRM descriptor. LVGL preserves queued damage while the worker runs. After the final flip, the pipeline adopts the incoming snapshot as its shadow and repairs the inactive page from it during the next partial refresh. The worker runs at the app’s inherited CFS nice +10, and CFFI releases the GIL for the native loop.
- **Event loop** uses LVGL’s monotonic tick source and selects on evdev, the DRM descriptor when the UI owns a pending flip, and the completion pipe when the worker owns DRM. The UI thread reads touch through LVGL immediately on readiness.

The two KMS pages and two 1,536,000-byte snapshots use 5.86 MiB of pixel storage over the stock fbdev app, or 1.46 MiB over the existing KMS pipeline. The compositor needs the panel’s packed XRGB8888 pitch. The app starts these transitions only on eligible rail-tab changes while the printer reports standby or complete.

## Verification

The ARM binary loads through CFFI on the printer. Host and ARM row tests compare both slide directions, aligned and unaligned spans, and rounded fades against XRGB8888 references. A host simulation covers KMS page ownership, exact endpoint pixels, and cancellation after an in-flight flip. Both patches apply to clean copies of their named base.

### First panel slot, 60 Hz schedule

The 1,536,000-byte copy loops ran before animation. Rates measure payload bytes once per iteration. The aggregate read-plus-write rate is twice the payload rate. Copy CPU time excludes descheduling. These are effective board rates on the active display, with no claim about peak DDR. [Bandwidth trace](results/trial1/demo.jsonl)

| NEON copy path | Wall payload MB/s | CPU payload MB/s |
| --- | ---: | ---: |
| Cached RAM → cached RAM | 763–902 | 989–996 |
| Cached RAM → KMS | 303–873 | 938–979 |
| KMS → cached RAM | 2–45 | 52 |

All 18 standalone transitions returned the exact incoming image in the CRTC-selected framebuffer. The table uses three interleaved transitions per size and effect with NEON copy. FPS is the range of completed flip rates within each transition. Times use DRM events for scanout intervals and the native worker’s thread clock for composition and transition CPU. [Standalone per-frame trace](results/trial1/demo.jsonl)

| Effect and area | Flip count | FPS | Interval median / p95 / max ms | CPU per composed frame median ms | Worker CPU per transition median ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Slide 800 × 480 | 4–16 | 8.79–60.17 | 26.23 / 118.08 / 144.32 | 2.17 | 13.77 |
| Slide 696 × 480 | 8–16 | 29.64–60.18 | 13.12 / 52.50 / 65.59 | 2.06 | 35.67 |
| Fade 800 × 480 | 10–12 | 49.00–59.89 | 13.12 / 39.37 / 52.48 | 7.76 | 84.16 |
| Fade 696 × 480 | 3–12 | 5.26–52.40 | 13.13 / 91.84 / 301.76 | 6.34 | 50.70 |

The content fade identified 423 of 480 changed rows. The worker skipped 8 expired slots in the three content slides and 16 in the three content fades. Scheduler preemption dominated the largest gaps. For example, the longest content fade composition took 274.51 ms elapsed with fewer than 7 ms CPU. This slot stopped after the first immediate app arm when available memory reached 58,228 KiB. The normal app restored. [Health log](results/trial1/health.log) · [Restoration](results/trial1/restore.log)

### Native cadence and retained views

The paired app runner stages Render’s retained Home and Filament roots with the same tuned LVGL package in every arm. The fixture supplies the same idle temperatures, three populated slots, and empty file catalog to every arm. The camera and stock services use their existing priorities. The runner was queued to compare immediate, slide, fade with row skipping, and fade over every row in the same panel hold.

The printer rebooted during a different track’s panel slot. The queued runner lost SSH during key exchange. On reconnection, uptime was 49 seconds, another track owned the new lock, K3SysUi was running, and Moonraker still refused connections. FX60 stopped the panel attempt before claiming a new slot. The native-cadence FPS, fade row-skipping A/B, press-to-frame-one latency and in-app touch results remain unmeasured. The earlier demo numbers describe the 60 Hz build. [Interruption](results/trial2/interruption.log)

## Integration

Apply the baseline patch to a baseline copy or the retained-view add-on to a copy of `perf/render`. Build with the cached uClibc toolchain and copy `build/libfx60.so` beside `fx60.py`. Set `KOBRA_FX60=slide` or `fade` to opt in and `KOBRA_FX60_TRACE=1` to collect timestamps. [Baseline patch](PATCH.diff) · [Retained-view add-on](RENDER-ADDON.diff)

For an app that already includes the pipeline patch, extend its two display modules with the capture hook and shadow handoff, then pass its existing `DisplayPipeline` as `pipeline=` to `RailTransitions`. Keep the navigation, press and timer hooks together. Retained screens can shorten preparation by avoiding the rebuild before the one-off rotated refresh.

Select this worker if RGA setup fails while KMS remains available. A runtime RGA failure must release the presentation lease and leave a settled KMS pair before switching workers. The fallback requires enough memory for the two existing KMS pages and a CPU snapshot. If KMS itself cannot allocate its pages, the app uses the normal fbdev path and immediate navigation.

The DRM check establishes which completed buffers entered scanout. Optical panel artifacts require an optical measurement. Very short taps can still be merged by the stock evdev driver if they begin and end during synchronous LVGL preparation. The in-app test targets the stable rail. The architecture review informed this revision, and the revised patches passed local replay, native pixel checks and the flip simulation. A separate Sol review of the final code was outside this implementation-subagent turn.

## Reproduce

```powershell
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-neon/verify.sh
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-neon/stage-demo.sh
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-neon/stage-app.sh render
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-neon/run-panel.sh all trial
```
