Slot bench/bench-fix1-paired/1796245679 · arm E · uptime 3968 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 1 | — | — | — (0) | 230.0 / 230.0 | 1.9 / 7.7 / 36.1 | 0.0 | — | — / — |
| tabs | 10 | 725.5 / 1162.9 | 616.6 / 1053.2 | 616.6 / 1053.2 (9) | 180.0 / 250.0 | 6.0 / 8.1 / 26.5 | 1.0 | — | — / — |
| files | 4 | 385.3 / 2626.8 | 275.4 / 2517.6 | 260.4 / 290.4 (3) | 185.0 / 540.0 | 9.0 / 8.2 / 20.6 | 1.0 | — | — / — |
| dialog | 4 | 631.5 / 1323.0 | 628.0 / 1213.5 | 628.0 / 1213.5 (4) | 105.0 / 110.0 | 3.4 / 7.9 / 28.3 | 1.0 | — | — / — |
| hold | 2 | 72.3 / 106.1 | 72.3 / 106.1 | 759.8 / 776.8 (2) | 75.0 / 80.0 | 5.0 / 10.5 / 31.7 | 15.0 | 23.4 | 87.4 / 100.0 |
| swipe | 2 | 56.3 / 73.8 | 56.3 / 73.8 | 605.0 / 640.3 (2) | 70.0 / 80.0 | 4.7 / 16.0 / 12.8 | 14.5 | 24.6 | 58.4 / 62.5 |
| live | 6 | — | 784.3 / 1182.3 | 701.9 / 976.5 (5) | 50.0 / 70.0 | 3.4 / 7.9 / 32.8 | 1.5 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| idle | 120 | 8.3 / 9.5 | 28.5 | 7.7 / 1.7 / 6.8 |
| tabs | 120 | 8.3 / 9.6 | 31.9 | 7.9 / 1.7 / 9.0 |
| files | 120 | 8.3 / 9.6 | 23.0 | 7.8 / 1.7 / 7.2 |
| dialog | 120 | 8.3 / 9.6 | 19.5 | 7.7 / 1.7 / 8.2 |
| hold | 240 | 4.2 / 5.2 | 14.7 | 7.7 / 1.7 / 10.7 |
| swipe | 240 | 4.2 / 7.6 | 28.0 | 8.0 / 1.7 / 7.7 |
| live | 120 | 8.3 / 9.4 | 20.8 | 7.8 / 1.7 / 8.0 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 24 / 36.

- tabs/controls: no sampled response after action trigger
- files/next: settle censored by capture end
- live/update-5: settle censored by capture end
