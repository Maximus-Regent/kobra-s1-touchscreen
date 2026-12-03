Slot review-render/bench-ab2/1796248254 · arm A · uptime 6231 s

| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 15 | 420.2 / 1188.9 | 316.0 / 1065.1 | 264.0 / 758.8 (10) | 130.0 / 210.0 | 9.1 / 4.5 / 22.0 | 1.0 | — | — / — |
| files | 6 | 461.6 / 855.5 | 356.3 / 753.7 | 356.3 / 753.7 (3) | 175.0 / 290.0 | 12.8 / 4.5 / 15.0 | 0.5 | — | — / — |

Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each full capture window. Motion FPS uses first-to-last motion update per gesture, through release. External-only updates are framebuffer change clusters within one nominal sample interval. p95 is nearest rank and is the maximum for n < 20.

| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | ROI frames unseen / FB changes unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tabs | 11 / 14 | 42.8 / 2486.0 · 9.6 / 14.5 | 42.4 / 2485.6 | 3.1 / 132.0 · 2.1 / 2.5 | 187.8 / 1024.6 · 67.9 / 85.5 (12) | 306.5 / 906.1 | 24.7 / 112.4 · 261.6 / 746.4 | 0 / 0 |
| files | 6 / 4 | 191.5 / 975.5 · 14.5 / 15.1 | 191.1 / 971.3 | 10.8 / 22.3 · 2.1 / 2.2 | 704.6 / 900.2 · 77.2 / 79.9 (5) | 545.8 / 1209.3 | — · — | 1 / 0 |

Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.

| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |
|---|---:|---:|---:|---:|
| tabs | 60 | 16.7 / 18.5 | 37.8 | 9.2 / 1.6 / 17.2 |
| files | 60 | 16.7 / 17.5 | 39.9 | 8.3 / 1.9 / 14.7 |

Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed deadlines. LCD scanout and pixel response require optical measurement. Cache files before / after warm-up / at end are 0 / 24 / 36.

- tabs/home: no sampled response after action trigger
- tabs/home: expected view/page was not rendered
- tabs/filament: settle censored by capture end
- tabs/filament: expected view/page was not rendered
- tabs/files: no sampled response after action trigger
- tabs/files: expected view/page was not rendered
- tabs/settings: no sampled response after action trigger
- tabs/settings: no ROI flush followed the expected render
- tabs/files: no sampled response after action trigger
- tabs/files: no ROI flush followed the expected render
- files/next: no sampled response after action trigger
- files/next: expected view/page was not rendered
- files/previous: no sampled response after action trigger
- files/previous: expected view/page was not rendered
- files/next: expected view/page was not rendered
- files/previous: expected view/page was not rendered
- files/next: no sampled response after action trigger
- files/next: expected view/page was not rendered
- files/previous: expected view/page was not rendered
