## Arm A vs B

Slot render/bench-render-ab/1796246205 · uptime 4181 / 4336 s · warm-cache files 12 / 12

| Scenario | Metric | A | B | B − A | Relative Δ |
|---|---|---:|---:|---:|---:|
| tabs | Settle median (ms) | 290.4 | 247.2 | -43.2 | -14.9% |
| tabs | First FB median (ms) | 304.2 | 275.6 | -28.6 | -9.4% |
| tabs | Down → first FB median (ms) | 414.9 | 390.5 | -24.5 | -5.9% |
| tabs | First ROI flush median (ms) | 274.9 | 253.1 | -21.8 | -7.9% |
| tabs | Expected refresh ready median (ms) | 295.3 | 274.8 | -20.5 | -6.9% |
| tabs | App CPU median per phase (ms) | 130.0 | 120.0 | -10.0 | -7.7% |
| tabs | Render wall median (ms) | 134.1 | 1.8 | -132.3 | -98.6% |
| tabs | Render thread CPU median (ms) | 62.4 | 1.1 | -61.2 | -98.2% |
| tabs | Full refresh wall median (ms) | 76.1 | 202.9 | +126.7 | +166.5% |
| tabs | Full refresh thread CPU median (ms) | 9.6 | 10.0 | +0.4 | +4.4% |
| tabs | Partial refresh wall median (ms) | 3.7 | 3.3 | -0.4 | -10.2% |
| tabs | Partial refresh thread CPU median (ms) | 2.0 | 2.0 | +0.0 | +2.5% |
| tabs | LVGL frames per phase (median) | 2.0 | 2.0 | +0.0 | +0.0% |
| tabs | Observed updates per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| tabs | App CPU (%) | 9.7 | 6.5 | -3.2 | -33.0% |
| tabs | Sampler CPU (%) | 4.5 | 4.5 | +0.0 | +0.3% |
| tabs | System idle (%) | 30.7 | 34.1 | +3.4 | +11.0% |
| files | Settle median (ms) | 275.4 | 316.2 | +40.7 | +14.8% |
| files | First FB median (ms) | 274.4 | 467.3 | +192.8 | +70.3% |
| files | Down → first FB median (ms) | 383.8 | 575.8 | +192.0 | +50.0% |
| files | First ROI flush median (ms) | 262.8 | 451.7 | +188.9 | +71.9% |
| files | Expected refresh ready median (ms) | 297.0 | 429.2 | +132.3 | +44.5% |
| files | App CPU median per phase (ms) | 170.0 | 150.0 | -20.0 | -11.8% |
| files | Render wall median (ms) | 169.7 | 347.1 | +177.4 | +104.6% |
| files | Render thread CPU median (ms) | 73.0 | 53.7 | -19.4 | -26.5% |
| files | Full refresh wall median (ms) | 112.9 | 96.0 | -16.9 | -15.0% |
| files | Full refresh thread CPU median (ms) | 14.1 | 16.3 | +2.2 | +15.5% |
| files | Partial refresh wall median (ms) | 2.7 | 2.4 | -0.3 | -11.0% |
| files | Partial refresh thread CPU median (ms) | 1.8 | 1.6 | -0.2 | -13.5% |
| files | LVGL frames per phase (median) | 2.0 | 2.0 | +0.0 | +0.0% |
| files | Observed updates per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| files | App CPU (%) | 13.1 | 11.9 | -1.2 | -9.1% |
| files | Sampler CPU (%) | 4.6 | 4.6 | +0.1 | +1.8% |
| files | System idle (%) | 30.4 | 25.6 | -4.8 | -15.7% |
| hold | Settle median (ms) | 721.2 | 729.0 | +7.8 | +1.1% |
| hold | First FB median (ms) | 43.7 | 71.9 | +28.2 | +64.6% |
| hold | Down → first FB median (ms) | 43.7 | 71.9 | +28.2 | +64.6% |
| hold | First ROI flush median (ms) | 41.1 | 64.6 | +23.5 | +57.2% |
| hold | App CPU median per phase (ms) | 90.0 | 100.0 | +10.0 | +11.1% |
| hold | Partial refresh wall median (ms) | 3.9 | 4.2 | +0.3 | +6.8% |
| hold | Partial refresh thread CPU median (ms) | 1.7 | 1.8 | +0.1 | +6.9% |
| hold | LVGL frames per phase (median) | 16.0 | 16.0 | +0.0 | +0.0% |
| hold | Observed updates per phase (median) | 16.0 | 16.0 | +0.0 | +0.0% |
| hold | Motion FPS | 23.4 | 23.9 | +0.5 | +2.1% |
| hold | Motion interval p95 (ms) | 77.9 | 87.6 | +9.8 | +12.6% |
| hold | Motion max interval (ms) | 164.5 | 175.2 | +10.6 | +6.5% |
| hold | App CPU (%) | 6.0 | 6.1 | +0.1 | +2.2% |
| hold | Sampler CPU (%) | 10.6 | 10.5 | -0.1 | -0.9% |
| hold | System idle (%) | 37.2 | 35.0 | -2.2 | -5.8% |
| swipe | Settle median (ms) | 673.9 | 676.6 | +2.8 | +0.4% |
| swipe | First FB median (ms) | 78.8 | 67.7 | -11.1 | -14.1% |
| swipe | Down → first FB median (ms) | 78.8 | 67.7 | -11.1 | -14.1% |
| swipe | First ROI flush median (ms) | 74.9 | 63.2 | -11.7 | -15.6% |
| swipe | App CPU median per phase (ms) | 70.0 | 70.0 | +0.0 | +0.0% |
| swipe | Partial refresh wall median (ms) | 9.5 | 4.1 | -5.4 | -56.7% |
| swipe | Partial refresh thread CPU median (ms) | 1.8 | 1.7 | -0.1 | -3.0% |
| swipe | LVGL frames per phase (median) | 11.0 | 14.0 | +3.0 | +27.3% |
| swipe | Observed updates per phase (median) | 11.0 | 14.0 | +3.0 | +27.3% |
| swipe | Motion FPS | 17.6 | 18.1 | +0.5 | +2.9% |
| swipe | Motion interval p95 (ms) | 108.9 | 148.4 | +39.5 | +36.2% |
| swipe | Motion max interval (ms) | 120.8 | 253.0 | +132.2 | +109.4% |
| swipe | App CPU (%) | 4.8 | 4.7 | -0.1 | -2.7% |
| swipe | Sampler CPU (%) | 15.5 | 15.4 | -0.2 | -1.1% |
| swipe | System idle (%) | 26.7 | 25.3 | -1.4 | -5.4% |
| live | Settle median (ms) | 669.9 | 562.2 | -107.7 | -16.1% |
| live | First FB median (ms) | 663.3 | 677.4 | +14.1 | +2.1% |
| live | First ROI flush median (ms) | 652.5 | 673.7 | +21.2 | +3.3% |
| live | App CPU median per phase (ms) | 60.0 | 55.0 | -5.0 | -8.3% |
| live | Partial refresh wall median (ms) | 100.8 | 92.6 | -8.1 | -8.1% |
| live | Partial refresh thread CPU median (ms) | 10.3 | 9.2 | -1.2 | -11.2% |
| live | LVGL frames per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| live | Observed updates per phase (median) | 1.0 | 1.0 | +0.0 | +0.0% |
| live | App CPU (%) | 4.1 | 4.0 | -0.1 | -2.7% |
| live | Sampler CPU (%) | 4.1 | 4.2 | +0.1 | +2.2% |
| live | System idle (%) | 36.9 | 29.5 | -7.4 | -20.0% |

Arm A has 12 flagged phases. See its SUMMARY.md before quoting results.

Arm B has 10 flagged phases. See its SUMMARY.md before quoting results.

