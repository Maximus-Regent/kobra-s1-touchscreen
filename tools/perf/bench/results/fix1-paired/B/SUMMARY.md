Slot bench/bench-fix1-paired/1796245679 · arm B · uptime 3809 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 1 | — | — | — (0) | 290.0 / 290.0 | 2.4 / 7.6 / 34.5 | 0.0 | — | — / — |
| tabs | 10 | 427.1 / 1063.4 | 310.7 / 955.5 | 310.7 / 955.5 (10) | 185.0 / 280.0 | 6.7 / 8.1 / 27.1 | 1.0 | — | — / — |
| files | 4 | 1048.6 / 1694.1 | 944.3 / 1585.2 | 947.1 / 1587.9 (4) | 200.0 / 210.0 | 6.7 / 8.1 / 26.3 | 1.0 | — | — / — |
| dialog | 4 | 110.8 / 547.9 | 151.3 / 435.9 | 151.3 / 452.5 (4) | 110.0 / 140.0 | 3.7 / 8.2 / 35.7 | 1.0 | — | — / — |
| hold | 2 | 65.3 / 82.4 | 65.3 / 82.4 | 746.9 / 752.4 (2) | 110.0 / 110.0 | 7.3 / 10.5 / 39.9 | 17.5 | 27.4 | 52.7 / 59.0 |
| swipe | 2 | 64.9 / 67.5 | 64.9 / 67.5 | 796.1 / 980.0 (2) | 65.0 / 80.0 | 4.3 / 15.2 / 16.7 | 10.5 | 15.2 | 157.1 / 157.1 |
| live | 6 | — | 1003.5 / 1317.5 | 990.0 / 1020.0 (4) | 60.0 / 90.0 | 4.2 / 7.9 / 36.1 | 1.0 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 0 / 0 | — · — | — | — · — | — · — (0) | — | — · — | 0 / 0 |
| tabs | 10 / 10 | 65.1 / 515.6 · 9.9 / 14.9 | 64.7 / 515.2 | 17.5 / 75.4 · 2.1 / 2.6 | 137.7 / 786.5 · 71.5 / 78.5 (10) | 299.5 / 944.0 | 10.5 / 48.7 · 307.8 / 952.3 | 0 / 0 |
| files | 4 / 4 | 83.7 / 382.4 · 13.9 / 14.2 | 83.2 / 382.0 | 7.9 / 63.3 · 2.0 / 2.2 | 665.3 / 1484.7 · 73.9 / 77.9 (4) | 923.6 / 1574.2 | 27.5 / 63.6 · 944.5 / 1582.9 | 0 / 0 |
| dialog | 4 / 5 | 107.0 / 228.4 · 10.2 / 11.3 | 91.4 / 228.1 | 5.7 / 34.8 · 2.5 / 2.7 | — · — (0) | 107.1 / 406.9 | — · — | 1 / 0 |
| hold | 0 / 35 | — · — | — | 3.1 / 18.1 · 1.7 / 2.0 | — · — (0) | 63.1 / 78.7 | — · — | 0 / 0 |
| swipe | 0 / 21 | — · — | — | 13.1 / 85.9 · 1.8 / 2.6 | — · — (0) | 63.0 / 65.0 | — · — | 0 / 0 |
| live | 0 / 4 | — · — | — | 18.8 / 79.3 · 10.8 / 11.0 | — · — (0) | 996.9 / 1315.4 | — · — | 0 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| idle | 120 | 8.3 / 9.0 | 21.8 | 7.9 / 1.7 / 7.1 |
| tabs | 120 | 8.3 / 9.4 | 32.4 | 7.6 / 1.7 / 9.0 |
| files | 120 | 8.3 / 9.5 | 22.0 | 8.0 / 1.7 / 7.2 |
| dialog | 120 | 8.3 / 9.7 | 21.5 | 8.1 / 1.7 / 8.7 |
| hold | 240 | 4.2 / 5.1 | 13.8 | 7.3 / 1.7 / 7.3 |
| swipe | 240 | 4.2 / 7.8 | 67.9 | 8.0 / 1.3 / 5.0 |
| live | 120 | 8.3 / 9.5 | 15.0 | 8.1 / 1.7 / 8.6 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 24 / 24.

- live/update-1: settle censored by capture end
- live/update-4: settle censored by capture end
