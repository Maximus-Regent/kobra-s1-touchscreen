# Performance

Panel measurements use the RV1106's single Cortex-A7 and the 800×480 display at 76.22 Hz.
Display latency is measured from injected evdev input to scanout, using the active CRTC framebuffer.
Optical latency from the finger to the driver is outside this measurement.

## Wave 3 panel results

This table is a snapshot of the Wave 3 panel sweep at `7d53c2b` (B) against the pre-Wave-3 deployment
`baf6c19` (A). Both used the same isolated Moonraker fixture per workload. The primary and warmed rail tests
used three interleaved runs per arm. Values are median [min–max] unless shown as counts. The separate candidate
arms below cover changes that landed after the main comparison.

| Panel metric | A · pre-Wave-3 | B · `7d53c2b` | Budget and verdict |
|---|---:|---:|---|
| Home idle UI CPU | 4.03 [3.68–4.05]% | 0.55 [0.50–0.67]% | ≈0.6% median · pass |
| Simulated Print UI CPU | 3.42 [3.39–3.42]% | 2.19 [2.19–2.23]% | Improved |
| Rail press to visible feedback | 9.8 [8.6–49.2] ms | 14.0 [8.1–30.9] ms | ≈17 ms median · pass, 4.2 ms slower |
| Rail release to settled, completed native slides | 97.8 [90.3–161.1] ms | 101.6 [89.4–160.4] ms | ≈100 ms median · slight regression |
| Flip interval, completed native slides | 13.120 [13.091–13.147] ms | 13.120 [13.085–13.156] ms | One vblank · pass on all completed slides |
| Files changed frames during drag | 22.18 [3.71–25.96] fps | 11.11 [0–18.58] fps | Regression. Follow-up: [#43](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/43), panel recheck pending |
| Files tracking displacement error | 52.75 [43–105] px | 20.0 [15–120] px | Improved, including input delay |
| Home hero touch to matched pose scanout | 58.9 [22.8–163.5] ms | 90.0 [20.6–187.3] ms | Regression. Addressed by [#53](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/53) (merged), panel recheck pending |
| First Files page, thumbnail request to scanout | Unmeasured | 604.2 [596.3–649.5] ms | 80 ms target missed |
| Launch to input dispatch | 8.66 [8.64–8.67] s | 9.60 [9.43–9.74] s | Regression. Follow-up: [#42](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/42), panel recheck pending |
| Startup RSS high-water mark at dispatch | 35.76 [35.68–35.76] MiB | 36.29 [36.28–36.33] MiB | ≈38 MiB at dispatch · pass |
| Settled Home RSS | 44.52 [44.51–44.52] MiB | 43.13 [43.12–43.15] MiB | Improved |
| Simulated Print RSS | 35.96 [35.95–35.96] MiB | 37.47 [37.47–37.50] MiB | Regression. Follow-up: [#42](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/42), panel recheck pending |

Rows without a numeric budget use the paired A result for direction. The startup RSS budget applies at
dispatch. Settled screens have their own RSS measurements.

The Wave 3 panel sweep recorded five direct cuts in B's 36 warmed Home–Files switches, compared with 36/36
completed slides in A. Press feedback was measured on longer contacts. The short-tap sampler did not verify
buffered 5 ms presses. The hero latency row covers matched poses only. Matches fell from 145/528 to 72/552.
The thumbnail measurement covers 24 B observations and has no paired A trace.

At 43 MiB of synthetic headroom, RSS was 38.38 [38.30–38.87] MiB in A and 39.87 [39.67–39.87] MiB in B.
B shed 1.65 MiB from its own warm state, with tracked cache use falling from
4,415 [4,391–4,517] to 1,564 KiB. Wake to full brightness rose from 13.2 [13.1–17.8] to
209.7 [198.7–222.0] ms with the 180 ms fade. B's first interactive wake frame took 5.0 [4.7–11.5] ms.
The boot player used its static fallback. All three synchronized B starts accepted the handoff receipt
and reached KMS Home. The animated reveal remains unverified on the panel. Fake lamp taps changed the label
in 12/12 attempts per arm at 23.3 [17.8–37.2] ms in A and 23.7 [12.0–59.1] ms in B.

### Separate candidate arms

The Wave 3 panel sweep also ran separate controlled comparisons for the startup and tint candidates.

- Startup compilation [#40](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/40), candidate
  `8a51528`. Startup RSS high-water mark fell from 36.25 [36.24–36.25] to 35.47 [35.46–35.51] MiB.
  Launch to dispatch went from 9.74 [9.59–9.77] to 9.60 [9.58–9.61] s. Print RSS remained unmeasured in this arm.
- Hero tint codec [#41](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/41), candidate `bf11545`.
  Compared with zlib on `7d53c2b`, LZ4 fast cut worker CPU per colour from 8.74 [8.65–8.88] to
  1.77 [1.69–1.80] s and frame decode CPU from 11.29 [9.45–12.40] to 5.11 [3.57–6.33] ms.
  Cache payload grew from 11.52 to 22.20 MB per colour. Median cold direct reads were nearly unchanged
  at 2.64 [1.11–15.61] vs 2.65 [1.36–12.40] ms per frame. Hero scrub remained unmeasured in this arm.

## Historical comparisons

These runs predate the Wave 3 sweep. Each uses its own control and workload. The “This app” columns
describe the measured precursor of v0.9.0-rc1.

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

In these trials, priming halved the time to first motion and missed vblanks remained. The Wave 3 sweep
verified single-vblank intervals for completed native slides. Fade cadence remains open.
`KOBRA_FADE=cut` swaps fades for cuts. `KOBRA_NATIVE_RAIL=0` uses the Python flip loop for both effects.

## Memory

These readings describe the precursor builds. See the Wave 3 results for current paired RSS measurements.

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
first Home frame matched the player's last frame on all 384,000 pixels. Physical timing of the animated handoff remains open after the Wave 3 static fallback.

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
