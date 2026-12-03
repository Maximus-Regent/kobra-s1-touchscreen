Slot bench/bench-fix1-noise/1796244964 · arm A · uptime 2939 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 1 | — | — | — (0) | 280.0 / 280.0 | 2.3 / 8.0 / 43.0 | 0.0 | — | — / — |
| tabs | 15 | 367.0 / 1816.8 | 253.1 / 1707.6 | 345.6 / 1902.4 (15) | 230.0 / 520.0 | 7.8 / 7.9 / 30.5 | 1.0 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 0 / 0 | — · — | — | — · — | — · — (0) | — | — · — | 0 / 0 |
| tabs | 20 / 19 | 78.1 / 262.1 · 10.2 / 13.4 | 77.6 / 261.7 | 4.0 / 169.0 · 2.1 / 3.2 | 114.5 / 1380.8 · 63.4 / 77.1 (20) | 192.8 / 1695.4 | 25.9 / 1341.9 · 247.4 / 1901.6 | 2 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| idle | 120 | 8.3 / 9.5 | 22.9 | 8.7 / 1.6 / 12.8 |
| tabs | 120 | 8.3 / 9.3 | 21.0 | 8.4 / 1.7 / 9.5 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 12 / 12.
