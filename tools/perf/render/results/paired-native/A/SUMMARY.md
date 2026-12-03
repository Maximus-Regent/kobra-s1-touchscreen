Slot render/bench-paired-native/1796244441 · arm A · uptime 2417 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 1 | — | — | — (0) | 270.0 / 270.0 | 2.2 / 4.3 / 37.3 | 0.0 | — | — / — |
| tabs | 30 | 400.5 / 1119.2 | 291.6 / 1009.1 | 273.2 / 888.0 (27) | 140.0 / 220.0 | 10.7 / 4.6 / 32.9 | 1.0 | — | — / — |
| files | 12 | 404.9 / 693.7 | 294.4 / 579.4 | 294.4 / 595.5 (11) | 175.0 / 390.0 | 12.9 / 4.5 / 31.8 | 1.0 | — | — / — |
| dialog | 12 | 195.4 / 658.4 | 178.0 / 546.6 | 199.5 / 688.6 (12) | 80.0 / 120.0 | 5.2 / 4.5 / 37.3 | 1.0 | — | — / — |
| hold | 6 | 78.7 / 186.3 | 78.7 / 186.3 | 745.6 / 780.9 (4) | 75.0 / 100.0 | 5.8 / 10.9 / 23.8 | 11.0 | 17.1 | 210.0 / 260.8 |
| swipe | 6 | 50.0 / 133.7 | 50.0 / 133.7 | 604.4 / 690.5 (6) | 80.0 / 90.0 | 6.4 / 17.6 / 32.3 | 15.0 | 22.8 | 87.4 / 120.7 |
| live | 6 | — | 674.3 / 1138.5 | 610.3 / 957.5 (5) | 60.0 / 80.0 | 4.1 / 4.2 / 27.7 | 1.0 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 0 / 0 | — · — | — | — · — | — · — (0) | — | — · — | 0 / 0 |
| tabs | 30 / 30 | 59.0 / 215.9 · 10.0 / 14.5 | 58.5 / 214.8 | 7.8 / 41.7 · 2.0 / 2.3 | 131.7 / 931.3 · 64.0 / 78.7 (30) | 275.0 / 966.5 | 21.1 / 31.2 · 286.6 / 1040.9 | 0 / 0 |
| files | 12 / 12 | 102.4 / 413.6 · 13.9 / 14.6 | 101.3 / 412.6 | 8.1 / 52.1 · 1.8 / 2.1 | 153.0 / 477.2 · 70.9 / 74.4 (11) | 273.4 / 557.3 | 19.4 / 40.3 · 288.0 / 586.1 | 0 / 0 |
| dialog | 12 / 13 | 120.2 / 599.1 · 10.3 / 11.4 | 84.6 / 574.4 | 4.4 / 91.3 · 2.3 / 2.7 | — · — (0) | 189.1 / 535.3 | — · — | 1 / 0 |
| hold | 0 / 63 | — · — | — | 4.1 / 78.6 · 1.8 / 2.4 | — · — (0) | 73.4 / 182.4 | — · — | 0 / 0 |
| swipe | 0 / 82 | — · — | — | 4.0 / 53.8 · 1.7 / 2.3 | — · — (0) | 49.1 / 129.9 | — · — | 0 / 0 |
| live | 0 / 6 | — · — | — | 63.3 / 586.4 · 11.0 / 12.5 | — · — (0) | 667.9 / 1130.6 | — · — | 0 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| idle | 60 | 16.7 / 17.4 | 22.3 | 7.4 / 1.7 / 6.9 |
| tabs | 60 | 16.7 / 17.7 | 34.9 | 7.9 / 1.7 / 9.7 |
| files | 60 | 16.7 / 17.7 | 31.9 | 8.0 / 1.8 / 8.1 |
| dialog | 60 | 16.7 / 17.4 | 28.4 | 7.9 / 1.7 / 8.1 |
| hold | 240 | 4.2 / 5.2 | 29.4 | 7.9 / 1.8 / 7.1 |
| swipe | 240 | 4.2 / 7.5 | 46.2 | 7.6 / 1.7 / 7.9 |
| live | 60 | 16.7 / 17.7 | 19.9 | 8.2 / 1.9 / 8.8 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 6 / 6 / 24.

- tabs/controls: expected view/page was not rendered
- tabs/settings: settle censored by capture end
- tabs/home: settle censored by capture end
- tabs/files: settle censored by capture end
- files/next: no sampled response after action trigger
- files/next: expected view/page was not rendered
- hold/release: settle censored by capture end
- hold/release: settle censored by capture end
- live/update-6: settle censored by capture end
