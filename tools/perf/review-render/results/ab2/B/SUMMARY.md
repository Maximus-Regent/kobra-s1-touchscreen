Slot review-render/bench-ab2/1796248254 · arm B · uptime 6319 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 10 | 286.0 / 634.2 | 175.7 / 519.3 | 175.7 / 519.3 (7) | 130.0 / 150.0 | 7.0 / 4.6 / 25.5 | 1.0 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 7 / 10 | 118.1 / 482.4 · 9.5 / 15.5 | 117.8 / 482.2 | 26.6 / 105.2 · 2.0 / 2.5 | 9.3 / 1158.5 · 1.4 / 86.4 (10) | 154.2 / 501.6 | 22.2 / 297.5 · 163.1 / 512.2 | 0 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| tabs | 60 | 16.7 / 18.1 | 28.8 | 8.8 / 1.7 / 16.7 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 24 / 24.

- tabs/filament: no sampled response after action trigger
- tabs/filament: no ROI flush followed the expected render
- tabs/files: no sampled response after action trigger
- tabs/files: no ROI flush followed the expected render
- tabs/controls: no sampled response after action trigger
- tabs/controls: no ROI flush followed the expected render
