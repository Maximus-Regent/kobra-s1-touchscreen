| Scenario | Frames | Frame ms med / p95 | LVGL FPS | Visible FPS¹ | FB changes/s | Down → FB ms med / p95 | Up → FB ms med / p95 | App CPU | Sampler CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 0 | — | 0.0 | 0.0 | 0.0 | — | — | 2.2% | 11.4% |
| tabs | 22 | 30.3 / 155.0 | 2.4 | 0.9 | 1.2 | 329.9 / 508.3 | 219.3 / 398.9 | 14.6% | 10.1% |
| files | 5 | 61.0 / 428.4 | 1.4 | 0.5 | 1.4 | 257.4 / 414.3 | 169.7 / 307.3 | 16.2% | 10.5% |
| dialog | 12 | 25.0 / 63.3 | 3.3 | 2.5 | 2.5 | 117.4 / 208.9 | 86.2 / 98.3 | 6.0% | 8.9% |
| hold | 49 | 3.5 / 34.4 | 23.3 | 23.3 | 23.3 | 66.7 / 67.0 | — | 7.6% | 5.3% |
| swipe | 41 | 4.9 / 47.1 | 20.4 | 20.4 | 20.4 | 50.0 / 50.1 | — | 6.9% | 6.1% |
| live | 6 | 41.9 / 90.1 | 0.7 | 0.7 | 1.8 | — | — | 4.2% | 11.0% |

¹ Visible FPS counts LVGL refreshes that changed sampled pixels, matched on the monotonic clock. FB changes/s counts raw signature changes and can include multiple chunks within one refresh. Neither metric measures LCD scanout. CPU uses the full phase. FPS and latency use the active window (down to release plus 500 ms, down to release for hold/swipe, whole phase for idle/live). Down latency includes the programmed hold on controls that act on release.

| Scenario | Flush ms med / p95 | Flushed pixels med / p95 | Handler ms med / p95 | App render ms med / p95 | Tick beside render ms med / p95 |
|---|---:|---:|---:|---:|---:|
| idle | — | — | 0.1 / 1.5 | — | 0.9 / 17.3 |
| tabs | 8.1 / 26.2 | 6992.0 / 384000.0 | 0.1 / 160.3 | 175.3 / 1048.3 | 0.9 / 4.2 |
| files | 30.5 / 106.0 | 3840.0 / 384000.0 | 0.1 / 61.4 | 1102.7 / 2004.6 | 2.2 / 16.2 |
| dialog | 6.8 / 14.6 | 210216.0 / 384000.0 | 0.1 / 33.4 | — | 2.3 / 32.6 |
| hold | 0.4 / 1.3 | 3672.0 / 6840.0 | 1.8 / 27.4 | — | 1.1 / 3.3 |
| swipe | 0.3 / 12.3 | 3240.0 / 5976.0 | 1.2 / 43.4 | — | 2.6 / 53.3 |
| live | 7.3 / 10.3 | 134018.0 / 159542.0 | 0.1 / 3.0 | — | 4.0 / 32.0 |

Sampling target 120 Hz over 10 rows per region, median / p95 interval 8.3 / 9.8 ms, maximum 24.7 ms. Unmatched framebuffer changes 0.

- files/next had no sampled response (2).
- files/previous did not log render of files (1).
- files/previous had no sampled response (2).
- tabs/controls did not log render of controls (1).
- tabs/controls had no sampled response (1).
- tabs/filament had no sampled response (2).
- tabs/files did not log render of files (1).
- tabs/files had no sampled response (3).
- tabs/home had no sampled response (1).
