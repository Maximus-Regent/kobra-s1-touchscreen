## Arm A vs E

Slot bench/bench-fix1-paired/1796245679 · uptime 3656 / 3968 s · warm-cache files 24 / 24
Instrumentation differs. Compare wall/CPU and latency. The update counts use different estimators.

| Scenario | Metric | A | B | B − A | Relative Δ |
|---|---|---:|---:|---:|---:|
| idle | App CPU median per phase (ms) | 280.0 | 230.0 | -50.0 | -17.9% |
| idle | App CPU (%) | 2.3 | 1.9 | -0.4 | -17.9% |
| idle | Sampler CPU (%) | 8.1 | 7.7 | -0.5 | -5.8% |
| idle | System idle (%) | 9.1 | 36.1 | +27.0 | +295.0% |
| tabs | Settle median (ms) | 888.4 | 616.6 | -271.8 | -30.6% |
| tabs | First FB median (ms) | 888.4 | 616.6 | -271.8 | -30.6% |
| tabs | Down → first FB median (ms) | 1001.2 | 725.5 | -275.8 | -27.5% |
| tabs | App CPU median per phase (ms) | 200.0 | 180.0 | -20.0 | -10.0% |
| tabs | App CPU (%) | 6.4 | 6.0 | -0.4 | -5.7% |
| tabs | Sampler CPU (%) | 7.9 | 8.1 | +0.1 | +1.7% |
| tabs | System idle (%) | 22.8 | 26.5 | +3.7 | +16.0% |
| files | Settle median (ms) | 302.0 | 260.4 | -41.6 | -13.8% |
| files | First FB median (ms) | 302.0 | 275.4 | -26.6 | -8.8% |
| files | Down → first FB median (ms) | 410.5 | 385.3 | -25.2 | -6.1% |
| files | App CPU median per phase (ms) | 210.0 | 185.0 | -25.0 | -11.9% |
| files | App CPU (%) | 6.8 | 9.0 | +2.2 | +31.6% |
| files | Sampler CPU (%) | 8.0 | 8.2 | +0.2 | +2.6% |
| files | System idle (%) | 32.7 | 20.6 | -12.1 | -37.1% |
| dialog | Settle median (ms) | 98.3 | 628.0 | +529.7 | +538.9% |
| dialog | First FB median (ms) | 89.5 | 628.0 | +538.5 | +601.6% |
| dialog | Down → first FB median (ms) | 179.2 | 631.5 | +452.4 | +252.5% |
| dialog | App CPU median per phase (ms) | 110.0 | 105.0 | -5.0 | -4.5% |
| dialog | App CPU (%) | 3.7 | 3.4 | -0.3 | -6.8% |
| dialog | Sampler CPU (%) | 8.1 | 7.9 | -0.2 | -2.2% |
| dialog | System idle (%) | 39.7 | 28.3 | -11.4 | -28.7% |
| hold | Settle median (ms) | 721.2 | 759.8 | +38.6 | +5.3% |
| hold | First FB median (ms) | 112.9 | 72.3 | -40.6 | -35.9% |
| hold | Down → first FB median (ms) | 112.9 | 72.3 | -40.6 | -35.9% |
| hold | App CPU median per phase (ms) | 100.0 | 75.0 | -25.0 | -25.0% |
| hold | App CPU (%) | 6.7 | 5.0 | -1.7 | -25.0% |
| hold | Sampler CPU (%) | 10.5 | 10.5 | +0.0 | +0.3% |
| hold | System idle (%) | 39.0 | 31.7 | -7.3 | -18.7% |
| swipe | Settle median (ms) | 767.4 | 605.0 | -162.4 | -21.2% |
| swipe | First FB median (ms) | 56.9 | 56.3 | -0.6 | -1.1% |
| swipe | Down → first FB median (ms) | 56.9 | 56.3 | -0.6 | -1.1% |
| swipe | App CPU median per phase (ms) | 90.0 | 70.0 | -20.0 | -22.2% |
| swipe | App CPU (%) | 6.0 | 4.7 | -1.3 | -22.2% |
| swipe | Sampler CPU (%) | 15.2 | 16.0 | +0.8 | +5.3% |
| swipe | System idle (%) | 14.3 | 12.8 | -1.5 | -10.5% |
| live | Settle median (ms) | 672.7 | 701.9 | +29.2 | +4.3% |
| live | First FB median (ms) | 651.6 | 784.3 | +132.7 | +20.4% |
| live | App CPU median per phase (ms) | 60.0 | 50.0 | -10.0 | -16.7% |
| live | App CPU (%) | 4.0 | 3.4 | -0.6 | -13.9% |
| live | Sampler CPU (%) | 7.8 | 7.9 | +0.0 | +0.5% |
| live | System idle (%) | 39.5 | 32.8 | -6.6 | -16.8% |

Arm E has 3 flagged phases. See its SUMMARY.md before quoting results.

