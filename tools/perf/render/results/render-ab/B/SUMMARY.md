Slot render/bench-render-ab/1796246205 · arm B · uptime 4336 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 25 | 390.5 / 985.2 | 275.6 / 874.4 | 247.2 / 776.9 (23) | 120.0 / 140.0 | 6.5 / 4.5 / 34.1 | 1.0 | — | — / — |
| files | 10 | 575.8 / 1267.4 | 467.3 / 1161.7 | 316.2 / 811.9 (7) | 150.0 / 480.0 | 11.9 / 4.6 / 25.6 | 1.0 | — | — / — |
| hold | 5 | 71.9 / 225.3 | 71.9 / 225.3 | 729.0 / 793.0 (5) | 100.0 / 100.0 | 6.1 / 10.5 / 35.0 | 16.0 | 23.9 | 87.6 / 175.2 |
| swipe | 5 | 67.7 / 153.7 | 67.7 / 153.7 | 676.6 / 963.4 (5) | 70.0 / 80.0 | 4.7 / 15.4 / 25.3 | 14.0 | 18.1 | 148.4 / 253.0 |
| live | 6 | — | 677.4 / 1256.4 | 562.2 / 829.5 (4) | 55.0 / 90.0 | 4.0 / 4.2 / 29.5 | 1.0 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 24 / 25 | 202.9 / 841.7 · 10.0 / 15.0 | 202.7 / 841.5 | 3.3 / 81.8 · 2.0 / 2.3 | 1.8 / 179.6 · 1.1 / 76.1 (25) | 253.1 / 855.4 | 21.4 / 33.3 · 274.8 / 864.2 | 0 / 0 |
| files | 8 / 11 | 96.0 / 263.8 · 16.3 / 16.7 | 95.8 / 257.5 | 2.4 / 62.5 · 1.6 / 13.7 | 347.1 / 1113.4 · 53.7 / 57.2 (10) | 451.7 / 1155.2 | 5.7 / 32.4 · 429.2 / 813.7 | 0 / 0 |
| hold | 0 / 73 | — · — | — | 4.2 / 70.7 · 1.8 / 2.2 | — · — (0) | 64.6 / 221.6 | — · — | 1 / 0 |
| swipe | 0 / 57 | — · — | — | 4.1 / 115.7 · 1.7 / 2.2 | — · — (0) | 63.2 / 149.8 | — · — | 1 / 0 |
| live | 0 / 7 | — · — | — | 92.6 / 250.2 · 9.2 / 9.9 | — · — (0) | 673.7 / 1248.7 | — · — | 0 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| tabs | 60 | 16.7 / 18.0 | 34.5 | 7.8 / 1.7 / 9.7 |
| files | 60 | 16.7 / 18.0 | 33.2 | 7.9 / 1.7 / 7.5 |
| hold | 240 | 4.2 / 5.2 | 21.6 | 7.7 / 1.7 / 7.9 |
| swipe | 240 | 4.2 / 8.8 | 84.7 | 8.5 / 1.9 / 6.5 |
| live | 60 | 16.7 / 18.3 | 28.3 | 7.8 / 1.9 / 9.4 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 12 / 24.

- tabs/home: settle censored by capture end
- tabs/files: no sampled response after action trigger
- tabs/files: no ROI flush followed the expected render
- files/next: settle censored by capture end
- files/previous: settle censored by capture end
- files/previous: no ROI flush followed the expected render
- files/next: settle censored by capture end
- files/next: no ROI flush followed the expected render
- live/update-4: settle censored by capture end
- live/update-6: settle censored by capture end
