# Kobra S1 panel baseline

Use a baseline arm collected back to back with the candidate under the same lock. These figures describe the reference and the observed repeatability of identical code on this panel. [Paired workflow](README.md)

## Same-slot repeatability

`fix1-paired` completed 29 measured phases in each of A, B and E. A and B used the same baseline snapshot, stock LVGL binding, instrumented mode and sampler settings. E used the same baseline in external-only mode. Each arm entered with an empty cache and reached 24 cache files after warming Files pages 1 and 2. Printer uptime at arm start was 3,656, 3,809 and 3,968 seconds. [A summary](results/fix1-paired/A/SUMMARY.md) · [B summary](results/fix1-paired/B/SUMMARY.md) · [E summary](results/fix1-paired/E/SUMMARY.md)

| Metric | A | B | A/B observed range | B relative to A |
|---|---:|---:|---:|---:|
| Rail tabs release → settle, median | 888.4 ms | 310.7 ms | 310.7–888.4 ms | −65.0% |
| Files release → settle, median | 302.0 ms | 947.1 ms | 302.0–947.1 ms | +213.6% |
| Tune dialog release → settle, median | 98.3 ms | 151.3 ms | 98.3–151.3 ms | +53.9% |
| Hold down → first framebuffer change, median | 112.9 ms | 65.3 ms | 65.3–112.9 ms | −42.1% |
| Hold motion FPS | 23.5 | 27.4 | 23.5–27.4 | +16.6% |
| Swipe motion FPS | 17.7 | 15.2 | 15.2–17.7 | −14.5% |
| Hold maximum frame interval | 100.6 ms | 59.0 ms | 59.0–100.6 ms | −41.4% |
| Swipe maximum frame interval | 191.8 ms | 157.1 ms | 157.1–191.8 ms | −18.1% |
| Rail render main-thread CPU, median | 72.9 ms | 71.5 ms | 71.5–72.9 ms | −1.8% |
| Files render main-thread CPU, median | 72.5 ms | 73.9 ms | 72.5–73.9 ms | +2.0% |

Both arms rendered the expected view or page for all 10 tab switches and four Files actions. System idle shifted from 22.8% to 27.1% during tabs and from 32.7% to 26.3% during Files. Rail full-refresh wall medians moved from 230.7 to 65.1 ms while median thread CPU moved from 10.5 to 9.9 ms. Treat the ranges as observed spreads from two identical arms. [Full A/B deltas](results/fix1-paired/COMPARISON.md)

The external-only arm measured 616.6 ms median tab settle over nine responses and 260.4 ms median Files settle over three uncensored responses. It estimated 23.4 hold FPS and 24.6 swipe FPS by coalescing framebuffer change clusters. Idle app CPU was 230 ms in E and 280 ms in A over 12 s. The corresponding system idle percentages were 36.1% and 9.1%. The overhead table records the observed differences under those conditions. B had two censored live updates. E missed one tab response and censored one Files and one live settle sample. [Overhead comparison](results/fix1-paired/OVERHEAD.md)

## Method and bottlenecks

```sh
bash /home/z/kobra/scratch/perf/bench/run-track.sh bench baseline-repeat \
  --baseline --ab --overhead --wait --warm-cache --rounds 2
```

The wide ROIs targeted 120 Hz at 10 sampled rows. Hold and swipe used 240 Hz. The A/B p95 sample intervals reached 9.7 ms on wide ROIs and 8.9 ms on narrow ROIs. A swipe sampling gap reached 67.9 ms, so use the reported gaps and unseen-frame counts when interpreting motion. The sampler used 7.6%–8.2% of a core on the wide ROIs and 10.5%–15.2% on the narrow ROIs in A/B.

For rail navigation, median release → expected render start was 20.4 ms in A and 10.5 ms in B. Median render wall time was 284.5 and 137.7 ms. Median release → expected refresh ready was 884.2 and 307.8 ms. These are independent medians. Navigation settle includes any later ROI changes and requires a 250 ms quiet tail.

The stock binding defaults to 33 ms input and refresh periods. The baseline loop sleeps at least 10 ms and truncates fractional milliseconds before calling `lv.tick_inc`. The hold fill uses a 30 ms app timer. The motion intervals show the combined timing effects of the app, LVGL, scheduling and sampling.

The watchdog ended the trailing native-hook smoke at its active deadline after A, B and E completed. The native entry point had already written profiler rows. Restoration verified deployed PID 2985, total hold time was 513 s, and the lowest sampled available memory was 63,740 KiB. The first attempt, which used separate proxy and sampler processes, stopped at the memory floor during Files. [Paired run log](results/fix1-paired/runner.log) · [Native startup trace](results/fix1-paired/hook/perf.csv) · [First attempt](results/fix1-noise/runner.log)

The standalone native-hook run completed one 220 ms tap to Filament. Release to first ROI flush was 1,232.5 ms, and release to framebuffer settle was 1,240.2 ms. The runner verified deployed PID 3541 and released the lock after 68 s. [One-off summary](results/fix1-one-tap/run/SUMMARY.md) · [One-off restore log](results/fix1-one-tap/restore.log)
