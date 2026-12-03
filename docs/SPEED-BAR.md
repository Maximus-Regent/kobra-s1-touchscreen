# Speed bar: hard targets for the integrated app (set by the lead)

The owner's ask: "optimize the fuck out of the software" and make it feel like a high-end device.
These targets apply to the INTEGRATED app on the real panel. Each one is a p95 unless it says otherwise, measured with K3SysUi present (paused) and the camera on.

| Metric | Today (best measured) | Target |
|---|---|---|
| Touch-down → first visible pixel change (press feedback) on the scanned-out page | median 18.6 ms, bimodal up to 170 ms | **p95 ≤ 25 ms**, no bimodality |
| Tab tap → destination fully on screen (no transition) | 139–589 ms release→FB (baseline) | **p95 ≤ 60 ms** |
| Tab tap → first frame of a slide/fade transition | 100–800 ms prep | **≤ 1 vblank + 5 ms** (≈ 18 ms) |
| Full-screen slide/fade | 30–76 FPS, drops under load | **76.22 Hz, 0 dropped vblanks** over 20 runs, camera on |
| Files page change (6 cards with thumbnails) | 274–467 ms | **p95 ≤ 80 ms** |
| First Files visit (cold thumbnails) | 220–380 ms | cards visible ≤ 80 ms, thumbs stream in ≤ 300 ms |
| Lost taps (taps during a 300 ms stall) | some lost | **0 lost**, order preserved |
| UI process CPU when idle on Home (turntable still) | ~1.5–3 % | **≤ 1 %** |
| UI CPU during a print (status screen live) | unmeasured | **≤ 6 %**, gklib never starved |
| UI RSS | ~50 MB | **≤ 45 MB** steady, no growth over 1 h of tapping |
| Cold start → interactive Home | unmeasured | **≤ 4 s** after the supervisor launches main.py |

## How to measure (mandatory)
- Use pixel time on the scanned-out page (`scratch/review/pipeline/rp.py` reads the displayed KMS page via debugfs), never LVGL-event time.
- Base vs candidate interleaved in the same lock hold, ≥24 samples per arm, report the median and p95 per run.
- Run-to-run noise on this printer is large. Quote only paired results.
- Use the host renderer (`scratch/design/host/`) and host profiling first. Panel holds are ≤ 8 min.

## Levers known so far
1. Scheduling: the UI at nice +10 gets ~10 % CPU against one runnable nice-0 daemon; Moonraker idles at ~16 %. See `perf/kernel/REPORT.md`.
2. Python overhead: GC pauses, per-tap allocations, JSON parsing, polling threads. These are possible causes of the bimodal latency.
3. Rendering: full redraws cost 21 ms tuned plus ~4.5 ms rotation. Avoid full redraws, keep tabs pre-built and pre-rendered, and flip instead of redrawing.
4. I/O: thumbnail decode, metadata reads and file listing must never run on the UI thread.
5. Memory: K3SysUi retirement (stockload) frees ~24 MB. CMA has 32 MB unused and doesn't count against MemAvailable.
