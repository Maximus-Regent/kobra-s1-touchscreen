Slot render/bench-render-ab/1796246205 · arm A · uptime 4181 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 25 | 414.9 / 1117.1 | 304.2 / 998.6 | 290.4 / 557.0 (20) | 130.0 / 210.0 | 9.7 / 4.5 / 30.7 | 1.0 | — | — / — |
| files | 10 | 383.8 / 925.6 | 274.4 / 798.4 | 275.4 / 798.4 (9) | 170.0 / 490.0 | 13.1 / 4.6 / 30.4 | 1.0 | — | — / — |
| hold | 5 | 43.7 / 110.3 | 43.7 / 110.3 | 721.2 / 825.7 (5) | 90.0 / 110.0 | 6.0 / 10.6 / 37.2 | 16.0 | 23.4 | 77.9 / 164.5 |
| swipe | 5 | 78.8 / 143.2 | 78.8 / 143.2 | 673.9 / 769.3 (5) | 70.0 / 90.0 | 4.8 / 15.5 / 26.7 | 11.0 | 17.6 | 108.9 / 120.8 |
| live | 6 | — | 663.3 / 1074.3 | 669.9 / 777.6 (4) | 60.0 / 90.0 | 4.1 / 4.1 / 36.9 | 1.0 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 23 / 25 | 76.1 / 385.1 · 9.6 / 14.6 | 75.7 / 384.6 | 3.7 / 72.3 · 2.0 / 2.3 | 134.1 / 999.9 · 62.4 / 77.1 (23) | 274.9 / 1089.8 | 26.5 / 71.3 · 295.3 / 1097.5 | 1 / 0 |
| files | 11 / 10 | 112.9 / 301.5 · 14.1 / 15.3 | 112.4 / 301.1 | 2.7 / 16.2 · 1.8 / 2.1 | 169.7 / 698.1 · 73.0 / 77.2 (9) | 262.8 / 776.3 | 9.4 / 48.2 · 297.0 / 785.0 | 0 / 0 |
| hold | 0 / 75 | — · — | — | 3.9 / 44.7 · 1.7 / 2.1 | — · — (0) | 41.1 / 90.2 | — · — | 0 / 0 |
| swipe | 0 / 56 | — · — | — | 9.5 / 75.4 · 1.8 / 2.2 | — · — (0) | 74.9 / 140.7 | — · — | 0 / 0 |
| live | 0 / 5 | — · — | — | 100.8 / 135.8 · 10.3 / 10.8 | — · — (0) | 652.5 / 1058.8 | — · — | 0 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| tabs | 60 | 16.7 / 17.9 | 33.7 | 7.9 / 1.7 / 9.9 |
| files | 60 | 16.7 / 17.8 | 28.9 | 8.1 / 1.8 / 7.8 |
| hold | 240 | 4.2 / 5.3 | 14.7 | 8.1 / 1.9 / 7.6 |
| swipe | 240 | 4.2 / 8.4 | 59.8 | 7.6 / 1.9 / 8.5 |
| live | 60 | 16.7 / 18.4 | 26.8 | 7.9 / 1.6 / 9.6 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 12 / 24.

- tabs/settings: no sampled response after action trigger
- tabs/files: no sampled response after action trigger
- tabs/files: expected view/page was not rendered
- tabs/controls: expected view/page was not rendered
- tabs/files: settle censored by capture end
- tabs/files: settle censored by capture end
- tabs/settings: no sampled response after action trigger
- tabs/settings: expected view/page was not rendered
- files/previous: no sampled response after action trigger
- files/previous: expected view/page was not rendered
- live/update-3: settle censored by capture end
- live/update-6: no sampled response after action trigger
