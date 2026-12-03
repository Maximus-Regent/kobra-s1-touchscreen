# Tab switching on L17.2

Warm cut-mode medians fell **61–68%** across Filament, Files, Controls and Settings. L17.2 served 2 of 96 outbound taps from cached frames. The patch served 95 of 96. All five before/after PNG pairs are byte-identical.

## Home with production transitions

The supplied production panel trace reports **345.0 ms median down to settled** and **289.0 ms median release to settled** across six Home returns. Four returns show new body pixels within 14–16 ms of release and settle 287–322 ms after release. The other two returns settle on the first content change, consistent with cuts. In all 24 outbound samples the first content change also marks the destination. The detector reports the beginning of its validated stable window.

| Home source | Release to first content (ms) | Release to settled (ms) | Down to settled (ms) |
|---|---:|---:|---:|
| Filament | 15.8 | 321.9 | 377.3 |
| Files | 14.0 | 290.8 | 346.2 |
| Controls | 111.4 | 111.4 | 169.3 |
| Settings | 45.1 | 45.1 | 101.0 |
| Filament | 14.1 | 322.1 | 379.6 |
| Files | 13.7 | 287.1 | 343.8 |

The host replay used the production slide producer and emulated 76.22 Hz DRM events. Each build completed three Home slides through slot 22. The first and last composed Home frames were **275.52 ms apart** in every case. Median down to endpoint was **325.9 ms before and 331.1 ms after**. Median release to endpoint was **280.7 and 286.0 ms**. The first composed Home frame appeared within about one vblank of release. The 150 ms production target requires changing or bypassing the slide because the first-to-last interval alone is 275.52 ms. [Panel Home samples](evidence/panel-production-home.json) · [Host baseline slide](evidence/slide-base.json) · [Host patched slide](evidence/slide-final.json)

Rapid Home returns in cut mode still redraw if a prior rail press is animating or if the subscription changes the visible Home contents. For example, Controls uses a different slot-material projection. Home must refresh its strip when it is entered with that projection. Cut Home release-to-frame was **1.71 → 1.72 ms** in the rapid-tap host run.

## Cut-mode latency

The harness sends ordered evdev records through a FIFO to LVGL's real pointer path. Each press lasts 55 ms. Each sample begins at release injection and ends at the final destination flush callback or cached frame copy into the emulated scanout. The main runs use 24 outbound taps per destination and 96 Home returns. They start with the app warm and run back-to-back rail taps. Percentiles use nearest rank.

The host uses the existing native x86-64 LVGL build, the panel dimensions and format, partial refresh, and 180° software rotation. The real Moon client connects only to the existing local HTTP/WebSocket fixture, with thumbnails enabled. Clock, Wi-Fi and storage readings are pinned. The timings measure application and renderer cost on this host. Hardware scanout, the Cortex-A7 and camera contention still need panel measurement to verify the **42.7 ms median** and **60 ms p95** gates.

| Destination | Integ C p50 / p95 (ms) | L17.2 p50 / p95 (ms) | Patched p50 / p95 (ms) | Median reduction | p95 reduction | Cached frames before → after |
|---|---:|---:|---:|---:|---:|---:|
| Home | 2.02 / 3.23 | 1.71 / 2.70 | 1.72 / 2.50 | −0.5% | 7% | 0 → 0 of 96 |
| Filament | 0.51 / 0.78 | 1.41 / 1.85 | 0.55 / 1.35 | 61% | 27% | 2 → 24 of 24 |
| Files | 1.66 / 2.17 | 1.38 / 2.38 | 0.44 / 0.78 | 68% | 67% | 0 → 23 of 24 |
| Controls | 0.40 / 0.61 | 1.35 / 1.74 | 0.49 / 0.67 | 63% | 62% | 0 → 24 of 24 |
| Settings | 0.53 / 0.81 | 1.40 / 1.99 | 0.52 / 0.97 | 63% | 51% | 0 → 24 of 24 |

A second host pair reproduced the median gains and measured Filament p95 at 2.10 → 0.82 ms. Integ C used the staged Python from the SCALER2 panel hold. Its navigation implementation could keep snapshots usable with small damage regions. L17.2 retained its widget trees but invalidated the entire snapshot when the active tab received rail-press feedback. Its cache eligibility also depended on the identity of the last Moonraker state, even when the newly published state projected to identical pixels. [Integ C](evidence/integ-c/summary.json) · [L17.2 samples](evidence/l172/samples.json) · [Patched samples](evidence/patched/samples.json) · [Second baseline](evidence/pair2-baseline/summary.json) · [Second patched](evidence/pair2-patched/summary.json)

The cut path now treats the fixed 104 px rail as temporary press damage. It uses a cached destination only after the rail is resting and the current state has been projected into the retained widgets. Changed labels or regions, pending work, active modal UI and memory policy can force a normal draw. Home's cut cache key also tracks its live versus precomposited hero representation. This reuses the existing page pool and avoids running a second projection when the validated inputs are still current.

| Destination | Adaptive off p50 / p95 (ms) | Patched with adaptive off p50 / p95 (ms) | Median reduction |
|---|---:|---:|---:|
| Home | 1.79 / 2.57 | 1.77 / 2.55 | 1% |
| Filament | 1.48 / 1.96 | 0.68 / 0.99 | 54% |
| Files | 1.44 / 1.63 | 0.47 / 0.76 | 67% |
| Controls | 1.38 / 1.76 | 0.49 / 0.70 | 64% |
| Settings | 1.46 / 2.06 | 0.56 / 0.88 | 61% |

## Where the time goes

These are per-stage medians from the separately instrumented profile runs, before → after in milliseconds. Native LVGL render events bracket drawing. The flush callback measures software rotation for live draws and the memory copy for cached frames. Widget construction and style timings cover the Python binding calls. Native style lookup is part of draw. The projection interval covers refresh_parts, refresh_labels, state and slot mapping, excluding separately timed widget, style and layout calls. The remaining wall time includes evdev, event dispatch, callback scheduling and uninstrumented app work.

| Destination | Widget creation | Style writes | Explicit layout | Projection | Native draw | Flush / copy | Profiled wall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Home | 0.000 → 0.000 | 0.000 → 0.000 | 0.015 → 0.015 | 0.191 → 0.184 | 0.845 → 0.859 | 0.135 → 0.132 | 1.774 → 1.842 |
| Filament | 0.000 → 0.000 | 0.000 → 0.000 | 0.011 → 0.010 | 0.172 → 0.165 | 0.960 → 0.000 | 0.141 → 0.136 | 1.825 → 0.844 |
| Files | 0.000 → 0.000 | 0.000 → 0.000 | 0.013 → 0.012 | 0.206 → 0.190 | 1.022 → 0.000 | 0.138 → 0.128 | 2.130 → 0.775 |
| Controls | 0.000 → 0.000 | 0.000 → 0.000 | 0.011 → 0.010 | 0.078 → 0.090 | 0.835 → 0.000 | 0.133 → 0.137 | 1.557 → 0.782 |
| Settings | 0.000 → 0.000 | 0.000 → 0.000 | 0.012 → 0.010 | 0.074 → 0.081 | 0.928 → 0.000 | 0.134 → 0.178 | 1.695 → 0.846 |

Native pre-render layout and invalid-area setup combined added about 0.003 ms to the warm redraws. The cProfile traces confirm reuse of retained roots. Files projection is principally window selection and tile updates, with thumbnail conversion in a worker. Filament's warm update mostly reads slot and dryer state. The warm Home trace shows state and small region refreshes alongside drawing. It does not support hero rebuild or tint generation as the cause of the measured production Home slide duration. [Before profiles](evidence/l172-profile/) · [After profiles](evidence/patched-profile/)

A separate cold run opened each outbound screen once, with snapshots disabled before the idle prebuild. Initial Filament spends time building spool pixels and composing ACE layers. Initial Files spends time fitting names and drawing the first view. This shows the cost of the fallback path and does not substitute for warm measurements. One cold release per outbound tab and four Home returns were sampled.

| Cold destination | Widgets (ms) | Style writes (ms) | Explicit layout (ms) | Projection (ms) | Draw (ms) | Flush (ms) | Wall (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Home return | 0.05 | 0.10 | 0.06 | 0.81 | 0.97 | 0.13 | 2.94 |
| Filament | 0.33 | 1.36 | 0.29 | 22.15 | 1.67 | 0.15 | 34.03 |
| Files | 0.25 | 0.53 | 0.28 | 4.71 | 15.73 | 3.69 | 28.08 |
| Controls | 0.34 | 0.75 | 0.24 | 1.08 | 1.02 | 0.12 | 6.20 |
| Settings | 0.19 | 0.58 | 0.25 | 1.04 | 0.95 | 0.13 | 5.26 |

## Memory and warm Home CPU

Per-tab RSS is the observed host smaps_rollup increase across the existing builder and first state projection, with snapshot allocations disabled for the measurement. A zero is below the 4 KiB page granularity. Heap reuse and first-use asset pages affect these readings. The only new retained allocation is one five-element list of references to already-existing rail widget pointers per root. Its measured CPython list size is 120 bytes per root, 600 bytes for the five tabs, plus one matching list if the existing Start view is mounted. The patch adds zero pixel buffers. L17.2 already budgets five 1,500 KiB scanout pages in CMA. The existing PRINTMODE and adaptive release paths still shed those pages and inactive roots as required.

| Cached screen | L17.2 builder RSS increment | Patched builder RSS increment | New list per root |
|---|---:|---:|---:|
| Home | 236 KiB | 152 KiB | 120 bytes |
| Filament | 132 KiB | 16 KiB | 120 bytes |
| Files | 60 KiB | 12 KiB | 120 bytes |
| Controls | 8 KiB | 0 KiB | 120 bytes |
| Settings | 0 KiB | 0 KiB | 120 bytes |
| Total | 436 KiB | 180 KiB | 600 bytes |

In the same-harness 60-second warm Home pair, process CPU was 0.0479% before and 0.0494% after. Main-thread CPU was 0.0048% and 0.0061%. In the second 60-second pair, process CPU was 0.0527% before and 0.0478% after. Main-thread CPU was 0.0051% and 0.0039%. Variation in the two pairs is larger than the mean change. There was no measurable steady idle CPU increase on the host. Current-harness whole-process RSS was flat during both samples, at 61,636 and 61,400 KiB respectively. [RSS before](evidence/cold-rss-before.json) · [RSS after](evidence/cold-rss-after.json) · [Warm baseline](evidence/l172/idle.json) · [Warm patched](evidence/patched/idle.json)

## Verification

- Full RGB and file-byte comparison passed on all five 800×480 pairs. Each tab had zero changed pixels. In a separate check the harness forced a native LVGL redraw immediately after each of nine cached presentations. It also verified the first Settings frame switched to 86° when hidden telemetry changed and an old snapshot was present. [Before captures](screenshots/before/) · [After captures](screenshots/after/) · [Pixel diff](evidence/pixel-diff.json) · [Freshness test](evidence/pixel-oracle-freshness.json)
- The command-gate suite passed with the filament option. It exercised deferred-render recovery, the snapshot stamp, motion command guards and paused-runout load/unload guards through the local fake. The thumbnail retry race test passed. [Command gates](evidence/motion.log) · [Files retry](evidence/retry.log)
- The PRINTMODE replay passed with adaptive disabled. The adaptive-on RICH/LEAN, pressure, growth, upload, reconnect and recovery replay passed. Its simulated print dropped from 59,544 to 42,312 KiB RSS on first shed and to 40,916 KiB after settling. [PRINTMODE](evidence/printmode-off.log) · [Adaptive](evidence/adaptive.log)
- The design replay completed 48 captures, including both emulated KMS handoff frames and the expected injected fallback. The FX60 replay completed 20 fades with zero watchdog cuts or cache misses in the timed cohort. Two additional stale-Home cases showed the new temperature and print status on the first frame. [Design replay](evidence/design.log) · [FX60](evidence/fades.log)
- Python and shell syntax checks passed. The archived ARM/uClibc CPython 3.11.6 compiled all 31 candidate modules under QEMU. The patch replayed onto the frozen app with zero fuzz and zero offsets, and both output files matched the tested candidate. Independent Sol review was outside the assigned implementation-agent work. [Syntax](evidence/syntax.log) · [ARM compilation](evidence/arm-compile.log) · [Patch replay](evidence/patch.log)

## Reproduction

Run from WSL /home/z/kobra. Each output directory must be new. The benchmark binds its own loopback fixture, and the release replays above ran in loopback-only network namespaces.

~~~bash
layer=scratch/integ/stack/L17.2/app
work=$(mktemp -d /tmp/kobra-tabswitch.XXXXXX)
cp -a "$layer" "$work/patched"
patch --fuzz=0 --batch -p1 -d "$work/patched" < scratch/perf/tabswitch/PATCH-TABSWITCH.diff

bench=scratch/perf/tabswitch/bench.py
python=/home/z/venv-design/bin/python
"$python" -B "$bench" "$layer" "$work/before" --trials 24 --gap 0 --warm 18 --idle 60
"$python" -B "$bench" "$work/patched" "$work/after" --trials 24 --gap 0 --warm 18 --idle 60
"$python" -B "$bench" "$work/patched" "$work/pixels" --trials 2 --warm 18 --verify-pixels --freshness

old=scratch/integ/evidence/panel-l8-scaler2-final/stage.d9e7Dm/l8-kms
"$python" -B "$bench" "$old" "$work/integ-c" --trials 24 --gap 0 --warm 18
~~~

Use --adaptive 0 for the off arm, --profile for cProfile and timed Python stages, and --cold --no-snapshots --memory for the per-screen RSS probes. [Harness](bench.py)

Frozen L17.2 manifest SHA-256 is d9aff6e368b07103dec0d237bf509e5f7919db0808a7a41fc613145f3de155ce. Patch SHA-256 is 4bb55f6081428de20b9e35bba8e5a1958daaa4d4e5036c02c2cbc085a4ddcca9. [Patch](PATCH-TABSWITCH.diff) · [Checksum](SHA256SUMS)

