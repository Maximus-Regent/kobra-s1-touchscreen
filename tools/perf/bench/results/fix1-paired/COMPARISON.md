## Arm A vs B

Slot bench/bench-fix1-paired/1796245679 · uptime 3656 / 3809 s · warm-cache files 24 / 24

| Scenario | Metric | A | B | B − A | Relative Δ |
|---|---|---:|---:|---:|---:|
| idle | App CPU median per phase (ms) | 280.0 | 290.0 | +10.0 | +3.6% |
| idle | LVGL frames per phase (median) | 0.0 | 0.0 | +0.0 | — |
| idle | Observed updates per phase (median) | 0.0 | 0.0 | +0.0 | — |
| idle | App CPU (%) | 2.3 | 2.4 | +0.1 | +3.6% |
| idle | Sampler CPU (%) | 8.1 | 7.6 | -0.6 | -7.0% |
| idle | System idle (%) | 9.1 | 34.5 | +25.3 | +277.2% |
| tabs | Settle median (ms) | 888.4 | 310.7 | -577.7 | -65.0% |
| tabs | First FB median (ms) | 888.4 | 310.7 | -577.7 | -65.0% |
| tabs | Down → first FB median (ms) | 1001.2 | 427.1 | -574.2 | -57.3% |
| tabs | First ROI flush median (ms) | 875.5 | 299.5 | -576.0 | -65.8% |
| tabs | Expected refresh ready median (ms) | 884.2 | 307.8 | -576.4 | -65.2% |
| tabs | App CPU median per phase (ms) | 200.0 | 185.0 | -15.0 | -7.5% |
| tabs | Render wall median (ms) | 284.5 | 137.7 | -146.8 | -51.6% |
| tabs | Render thread CPU median (ms) | 72.9 | 71.5 | -1.3 | -1.8% |
| tabs | Full refresh wall median (ms) | 230.7 | 65.1 | -165.6 | -71.8% |
| tabs | Full refresh thread CPU median (ms) | 10.5 | 9.9 | -0.6 | -5.5% |
| tabs | Partial refresh wall median (ms) | 17.8 | 17.5 | -0.3 | -1.6% |
| tabs | Partial refresh thread CPU median (ms) | 2.1 | 2.1 | -0.0 | -2.1% |
| tabs | LVGL frames per phase (median) | 2.0 | 2.0 | +0.0 | +0.0% |
| tabs | Observed updates per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| tabs | App CPU (%) | 6.4 | 6.7 | +0.3 | +4.7% |
| tabs | Sampler CPU (%) | 7.9 | 8.1 | +0.2 | +2.1% |
| tabs | System idle (%) | 22.8 | 27.1 | +4.3 | +18.8% |
| files | Settle median (ms) | 302.0 | 947.1 | +645.1 | +213.6% |
| files | First FB median (ms) | 302.0 | 944.3 | +642.4 | +212.7% |
| files | Down → first FB median (ms) | 410.5 | 1048.6 | +638.1 | +155.4% |
| files | First ROI flush median (ms) | 293.7 | 923.6 | +630.0 | +214.5% |
| files | Expected refresh ready median (ms) | 302.6 | 944.5 | +641.9 | +212.1% |
| files | App CPU median per phase (ms) | 210.0 | 200.0 | -10.0 | -4.8% |
| files | Render wall median (ms) | 147.4 | 665.3 | +517.9 | +351.4% |
| files | Render thread CPU median (ms) | 72.5 | 73.9 | +1.4 | +2.0% |
| files | Full refresh wall median (ms) | 112.2 | 83.7 | -28.4 | -25.3% |
| files | Full refresh thread CPU median (ms) | 13.9 | 13.9 | +0.0 | +0.3% |
| files | Partial refresh wall median (ms) | 8.2 | 7.9 | -0.3 | -3.8% |
| files | Partial refresh thread CPU median (ms) | 2.1 | 2.0 | -0.1 | -3.4% |
| files | LVGL frames per phase (median) | 2.0 | 2.0 | +0.0 | +0.0% |
| files | Observed updates per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| files | App CPU (%) | 6.8 | 6.7 | -0.2 | -2.4% |
| files | Sampler CPU (%) | 8.0 | 8.1 | +0.1 | +1.3% |
| files | System idle (%) | 32.7 | 26.3 | -6.4 | -19.6% |
| dialog | Settle median (ms) | 98.3 | 151.3 | +53.0 | +53.9% |
| dialog | First FB median (ms) | 89.5 | 151.3 | +61.8 | +69.0% |
| dialog | Down → first FB median (ms) | 179.2 | 110.8 | -68.4 | -38.2% |
| dialog | First ROI flush median (ms) | 84.5 | 107.1 | +22.6 | +26.7% |
| dialog | App CPU median per phase (ms) | 110.0 | 110.0 | +0.0 | +0.0% |
| dialog | Full refresh wall median (ms) | 54.4 | 107.0 | +52.6 | +96.6% |
| dialog | Full refresh thread CPU median (ms) | 9.7 | 10.2 | +0.5 | +4.9% |
| dialog | Partial refresh wall median (ms) | 17.0 | 5.7 | -11.3 | -66.6% |
| dialog | Partial refresh thread CPU median (ms) | 2.2 | 2.5 | +0.3 | +15.1% |
| dialog | LVGL frames per phase (median) | 2.0 | 2.0 | +0.0 | +0.0% |
| dialog | Observed updates per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| dialog | App CPU (%) | 3.7 | 3.7 | +0.1 | +2.3% |
| dialog | Sampler CPU (%) | 8.1 | 8.2 | +0.0 | +0.3% |
| dialog | System idle (%) | 39.7 | 35.7 | -4.0 | -10.0% |
| hold | Settle median (ms) | 721.2 | 746.9 | +25.6 | +3.6% |
| hold | First FB median (ms) | 112.9 | 65.3 | -47.6 | -42.2% |
| hold | Down → first FB median (ms) | 112.9 | 65.3 | -47.6 | -42.2% |
| hold | First ROI flush median (ms) | 109.8 | 63.1 | -46.7 | -42.6% |
| hold | App CPU median per phase (ms) | 100.0 | 110.0 | +10.0 | +10.0% |
| hold | Partial refresh wall median (ms) | 4.1 | 3.1 | -1.0 | -24.4% |
| hold | Partial refresh thread CPU median (ms) | 1.7 | 1.7 | -0.0 | -1.9% |
| hold | LVGL frames per phase (median) | 13.5 | 17.5 | +4.0 | +29.6% |
| hold | Observed updates per phase (median) | 13.5 | 17.5 | +4.0 | +29.6% |
| hold | Motion FPS | 23.5 | 27.4 | +3.9 | +16.6% |
| hold | Motion interval p95 (ms) | 86.8 | 52.7 | -34.0 | -39.2% |
| hold | Motion max interval (ms) | 100.6 | 59.0 | -41.6 | -41.4% |
| hold | App CPU (%) | 6.7 | 7.3 | +0.7 | +10.0% |
| hold | Sampler CPU (%) | 10.5 | 10.5 | +0.0 | +0.1% |
| hold | System idle (%) | 39.0 | 39.9 | +0.9 | +2.2% |
| swipe | Settle median (ms) | 767.4 | 796.1 | +28.7 | +3.7% |
| swipe | First FB median (ms) | 56.9 | 64.9 | +8.0 | +14.1% |
| swipe | Down → first FB median (ms) | 56.9 | 64.9 | +8.0 | +14.1% |
| swipe | First ROI flush median (ms) | 54.7 | 63.0 | +8.3 | +15.1% |
| swipe | App CPU median per phase (ms) | 90.0 | 65.0 | -25.0 | -27.8% |
| swipe | Partial refresh wall median (ms) | 16.7 | 13.1 | -3.6 | -21.4% |
| swipe | Partial refresh thread CPU median (ms) | 1.8 | 1.8 | +0.1 | +3.4% |
| swipe | LVGL frames per phase (median) | 12.0 | 10.5 | -1.5 | -12.5% |
| swipe | Observed updates per phase (median) | 12.0 | 10.5 | -1.5 | -12.5% |
| swipe | Motion FPS | 17.7 | 15.2 | -2.6 | -14.5% |
| swipe | Motion interval p95 (ms) | 110.5 | 157.1 | +46.6 | +42.1% |
| swipe | Motion max interval (ms) | 191.8 | 157.1 | -34.7 | -18.1% |
| swipe | App CPU (%) | 6.0 | 4.3 | -1.7 | -27.8% |
| swipe | Sampler CPU (%) | 15.2 | 15.2 | -0.0 | -0.1% |
| swipe | System idle (%) | 14.3 | 16.7 | +2.3 | +16.3% |
| live | Settle median (ms) | 672.7 | 990.0 | +317.3 | +47.2% |
| live | First FB median (ms) | 651.6 | 1003.5 | +351.8 | +54.0% |
| live | First ROI flush median (ms) | 647.6 | 996.9 | +349.3 | +53.9% |
| live | App CPU median per phase (ms) | 60.0 | 60.0 | +0.0 | +0.0% |
| live | Partial refresh wall median (ms) | 105.1 | 18.8 | -86.3 | -82.1% |
| live | Partial refresh thread CPU median (ms) | 10.9 | 10.8 | -0.1 | -1.4% |
| live | LVGL frames per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| live | Observed updates per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| live | App CPU (%) | 4.0 | 4.2 | +0.2 | +5.6% |
| live | Sampler CPU (%) | 7.8 | 7.9 | +0.0 | +0.5% |
| live | System idle (%) | 39.5 | 36.1 | -3.4 | -8.6% |

Arm B has 2 flagged phases. See its SUMMARY.md before quoting results.

