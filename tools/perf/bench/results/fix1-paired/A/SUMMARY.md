Slot bench/bench-fix1-paired/1796245679 · arm A · uptime 3656 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 1 | — | — | — (0) | 280.0 / 280.0 | 2.3 / 8.1 / 9.1 | 0.0 | — | — / — |
| tabs | 10 | 1001.2 / 2529.4 | 888.4 / 2446.2 | 888.4 / 2454.3 (10) | 200.0 / 240.0 | 6.4 / 7.9 / 22.8 | 1.0 | — | — / — |
| files | 4 | 410.5 / 576.8 | 302.0 / 462.6 | 302.0 / 462.6 (4) | 210.0 / 210.0 | 6.8 / 8.0 / 32.7 | 1.0 | — | — / — |
| dialog | 4 | 179.2 / 204.3 | 89.5 / 100.4 | 98.3 / 274.5 (4) | 110.0 / 140.0 | 3.7 / 8.1 / 39.7 | 1.0 | — | — / — |
| hold | 2 | 112.9 / 145.8 | 112.9 / 145.8 | 721.2 / 734.2 (2) | 100.0 / 110.0 | 6.7 / 10.5 / 39.0 | 13.5 | 23.5 | 86.8 / 100.6 |
| swipe | 2 | 56.9 / 68.2 | 56.9 / 68.2 | 767.4 / 884.7 (2) | 90.0 / 90.0 | 6.0 / 15.2 / 14.3 | 12.0 | 17.7 | 110.5 / 191.8 |
| live | 6 | — | 651.6 / 1013.4 | 672.7 / 1046.7 (6) | 60.0 / 70.0 | 4.0 / 7.8 / 39.5 | 1.0 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 0 / 0 | — · — | — | — · — | — · — (0) | — | — · — | 0 / 0 |
| tabs | 10 / 11 | 230.7 / 1512.7 · 10.5 / 14.7 | 230.1 / 1512.3 | 17.8 / 103.2 · 2.1 / 2.6 | 284.5 / 1837.4 · 72.9 / 80.5 (10) | 875.5 / 2352.9 | 20.4 / 134.4 · 884.2 / 2492.2 | 0 / 0 |
| files | 4 / 4 | 112.2 / 150.5 · 13.9 / 14.2 | 111.6 / 150.1 | 8.2 / 49.8 · 2.1 / 2.2 | 147.4 / 362.8 · 72.5 / 73.8 (4) | 293.7 / 451.7 | 10.6 / 14.0 · 302.6 / 459.8 | 0 / 0 |
| dialog | 4 / 5 | 54.4 / 63.5 · 9.7 / 11.3 | 51.6 / 61.3 | 17.0 / 117.1 · 2.2 / 3.1 | — · — (0) | 84.5 / 264.3 | — · — | 0 / 0 |
| hold | 0 / 27 | — · — | — | 4.1 / 70.1 · 1.7 / 2.3 | — · — (0) | 109.8 / 141.9 | — · — | 0 / 0 |
| swipe | 0 / 24 | — · — | — | 16.7 / 86.1 · 1.8 / 2.3 | — · — (0) | 54.7 / 64.9 | — · — | 0 / 0 |
| live | 0 / 6 | — · — | — | 105.1 / 234.5 · 10.9 / 11.4 | — · — (0) | 647.6 / 1004.3 | — · — | 0 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| idle | 120 | 8.3 / 9.5 | 20.2 | 7.7 / 1.7 / 7.2 |
| tabs | 120 | 8.3 / 9.3 | 37.9 | 8.0 / 1.6 / 9.1 |
| files | 120 | 8.3 / 9.6 | 16.9 | 7.4 / 1.8 / 7.3 |
| dialog | 120 | 8.3 / 9.4 | 27.4 | 7.6 / 1.7 / 8.3 |
| hold | 240 | 4.2 / 5.6 | 25.4 | 9.3 / 1.7 / 8.7 |
| swipe | 240 | 4.2 / 8.9 | 57.4 | 8.0 / 2.0 / 7.7 |
| live | 120 | 8.3 / 9.3 | 16.2 | 7.7 / 1.7 / 6.4 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 24 / 24.
