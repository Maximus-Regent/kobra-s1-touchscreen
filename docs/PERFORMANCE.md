# Performance

All panel numbers below come from the printer itself: the RV1106's single Cortex-A7, the 800×480 panel at
76.22 Hz, the camera on, and Anycubic's UI paused but resident. Latency is measured from injected evdev input
to **scanned-out pixels** (the active CRTC framebuffer is read back), not to an LVGL callback. Optical latency
(finger to driver) isn't included.

> [!NOTE]
> Each comparison uses its own paired control run. The "this app" column is the closest measured precursor of
> the v0.9.0-rc1 build. The final paired hold on the fully assembled build is still open (see
> [RUNBOOK.md#open-items](RUNBOOK.md#open-items)).

## Against the Anycubic stock UI

The stock UI was measured after a fresh stock boot, with the custom app stopped.

| Metric | Anycubic stock UI | This app |
|---|---:|---:|
| Rail tab, release → content changed | 389.8 ms (one Home→Filament pilot) | 22.7 ms median / 186.9 ms p95 (combined rail run) |
| Rail tab, release → settled | 398.0 ms (same pilot) | 12.9 ms median / 41.1 ms p95 (cached cut → scanout complete) |
| Press feedback, down → changed pixel | none within the 120 ms hold | 17.4 ms median (20/24 visible, p95 censored) |
| Idle UI CPU, Home | 3.74 % over 32.9 s | 0.62 % warm / 0.63 % cold over 60 s |
| UI RSS | 49,952 KiB | 38,248 KiB peak |
| UI CPU while navigating | 23.3 % over the 1.46 s pilot | not comparable (different workload) |

The stock run is a single pilot, so it gives no median or tail. It's a side-by-side observation, not a speedup
estimate.

## Against the earlier custom app

These are paired runs: the same panel slot, interleaved arms, 24 samples per arm unless noted.

| Metric | Earlier custom app | This app |
|---|---:|---:|
| Rail tab, cached cut, release → scanout (median / p95) | 96.7 / 213.3 ms | 12.9 / 41.1 ms |
| Rail tab, combined (median / p95) | 70.1 / 300.9 ms | 22.7 / 186.9 ms |
| Home → Filament (median / p95) | 9.5 / 100.5 ms | 10.2 / 19.7 ms |
| Files → Filament (median / p95) | 9.8 / 30.3 ms | 8.3 / 18.8 ms |
| Filament slot tap → selection ring (median / p95) | 44.3 / 352.4 ms | 21.4 / 54.3 ms |
| Taps delivered across a 50 / 150 / 300 ms stall | 0/2, 0/4, 0/6 | 2/2, 4/4, 6/6 |
| Accidental file opens while dragging | 7 / 60 | 0 / 60 |
| Intended short flings recognised | 0 / 12 | 12 / 12 |
| Home idle UI CPU | 1.38 % | 0.62 % |
| Home idle Moonraker CPU | 8.33–8.57 % (polling) | 2.67 % (WebSocket) |
| Print-status UI / Moonraker CPU (synthetic print) | 2.13 % / 8.43 % | 1.23 % / 2.60 % |

The original v1 app measured 523.6 ms (median) release → settle for tabs and 24.3 FPS for hold motion. That was a
separate post-reboot run, listed here for context only.

## Transitions (FX60)

The NEON compositor renders into KMS pages at the panel cadence (76.22 Hz). These are 20 trials per arm with the
camera on. They predate the seven-slot rail slide and the native fade loop.

| Transition | Release → first flip (median / p95) | Cached endpoints → flip | Median FPS | Missed vblanks |
|---|---:|---:|---:|---:|
| Slide, pipelined (before) | 57.5 / 124.1 ms | n/a | 74.5 | 96 |
| **Slide, primed** | **29.4 / 63.7 ms** | 23.3 / 33.4 ms | **71.2** | 74 |
| Fade, pipelined (before) | 57.3 / 101.4 ms | n/a | 76.2 | 41 |
| **Fade, primed** | **30.4 / 57.4 ms** | 24.1 / 49.2 ms | **66.7** | 67 |

Priming halves the time to first motion. The goal of zero dropped vblanks at 76.22 Hz isn't met yet. Standalone
VOP pan and RGA experiments reached a 76.22 FPS median but dropped frames under load, so the NEON path ships.
`KOBRA_FADE=cut` swaps fades for cuts. `KOBRA_NATIVE_RAIL=0` uses the Python flip loop for both effects.

## Memory

| Metric | Value |
|---|---:|
| UI RSS, peak in a panel hold | 38,248 KiB |
| `MemAvailable` floor in the same hold | 69,952 KiB (candidate arm) / 63,548 KiB (whole hold) |
| UI RSS over a 1 h, 3,616-tap soak (host) | 39.4–40.4 MiB, no growth |
| Full-KMS functional suite | 65/65 assertions, peak RSS 31,544 KiB, zero tracebacks |

Adaptive RICH may use more when RAM is free. It sheds at 44 MiB and hard-sheds at 40 MiB `MemAvailable`. See
[ARCHITECTURE.md#memory](ARCHITECTURE.md#memory).

## Startup

| Metric | Before | After |
|---|---:|---:|
| Cold Python start → visible Home (panel, median / p95) | 6.38 / 7.44 s | 6.24 / 7.22 s |
| First Home flush after constructor (host) | 1.11 s | 0.91 s |

The boot player covers the gap with the designed Wi-Fi wait screen. In host replay, the first KMS frame and the
first Home frame matched the player's last frame on all 384,000 pixels. Physical handoff timing is still open.

## How to measure

- `KOBRA_PERF=1` enables the bounded perf CSV hook (`app/perfmon.py`, output `KOBRA_PERF_PATH`, default
  `/tmp/kobra-perf/perf.csv`).
- `KOBRA_INSTANT_NAV_TRACE=1` traces snapshot hits, misses and transitions. `KOBRA_PROFILE_STARTUP=1` traces startup.
- For a warm start, use the process start, first complete frame and input dispatch markers in the startup trace.
  Set `PYTHONPROFILEIMPORTTIME=1` in a separate run for per-module import costs.
- `KOBRA_PROFILE_WAKE=1` logs time from the evdev report when available (otherwise from UI dispatch) to the
  interactive frame and the full-brightness write. Use the known-safe `actual_brightness` attribute or an optical
  sample when verifying physical brightness.
- For interactive measurements, run the app against the fake Moonraker ([tools/fakemoon](../tools/fakemoon/))
  and inject touches with `ktouch.py`. Measure idle CPU over 60 s windows using only the app's own PIDs and TIDs.
  Keep `MemAvailable` above 60 MiB throughout.
- For a separate diagnostic arm, set `KOBRA_RAIL_SCHED_TRACE=1`. Each transition records DRM sequence and
  timestamps, CPU and wall time for frame composition, and the available UI scheduler counters. Match slots
  to DRM sequences to distinguish skipped animation positions from missed physical vblanks.
