| Scenario | Frames | Frame ms med / p95 | LVGL FPS | Visible FPS¹ | FB changes/s | Down → FB ms med / p95 | Up → FB ms med / p95 | App CPU | Sampler CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 0 | — | 0.0 | 0.0 | 0.0 | — | — | 2.2% | 7.7% |
| tabs | 32 | 40.4 / 491.9 | 0.7 | 0.4 | 0.6 | 633.6 / 1375.2 | 523.6 / 1265.2 | 6.8% | 7.6% |
| files | 13 | 81.2 / 222.4 | 0.8 | 0.4 | 0.5 | 466.9 / 916.6 | 356.8 / 806.9 | 8.0% | 7.6% |
| dialog | 12 | 12.1 / 90.0 | 3.3 | 2.5 | 2.7 | 116.9 / 233.9 | 73.6 / 124.0 | 6.2% | 7.8% |
| hold | 52 | 3.1 / 26.9 | 24.8 | 24.3 | 24.3 | 66.7 / 66.7 | — | 8.6% | 5.4% |
| swipe | 36 | 5.1 / 74.9 | 17.9 | 17.9 | 17.9 | 50.0 / 58.2 | — | 5.6% | 6.2% |
| live | 6 | 20.2 / 55.7 | 0.7 | 0.7 | 1.1 | — | — | 3.7% | 7.5% |

¹ Visible FPS counts LVGL refreshes that changed sampled pixels, matched on the monotonic clock. FB changes/s counts raw signature changes and can include multiple chunks within one refresh. Both metrics use framebuffer memory. LCD scanout requires an optical measurement. CPU uses the full phase. FPS and latency use the active window (down through the rest of the tab or page phase, down to release plus 500 ms for other taps, down to release for hold/swipe, whole phase for idle/live). Down latency includes the programmed hold on controls that act on release.

| Scenario | Flush ms med / p95 | Flushed pixels med / p95 | Handler ms med / p95 | App render ms med / p95 | Tick excluding render ms med / p95 |
|---|---:|---:|---:|---:|---:|
| idle | — | — | 0.1 / 1.6 | — | 0.8 / 23.3 |
| tabs | 7.8 / 96.7 | 195496.0 / 384000.0 | 0.1 / 4.3 | 169.3 / 1117.7 | 1.1 / 21.3 |
| files | 6.7 / 36.1 | 384000.0 / 384000.0 | 0.1 / 4.2 | 185.2 / 571.3 | 0.9 / 13.2 |
| dialog | 5.3 / 40.5 | 210216.0 / 384000.0 | 0.1 / 20.1 | — | 3.1 / 46.1 |
| hold | 0.3 / 0.9 | 3564.0 / 6840.0 | 1.3 / 21.9 | — | 1.7 / 1.7 |
| swipe | 0.3 / 1.0 | 2916.0 / 5904.0 | 1.3 / 56.1 | — | 1.1 / 1.1 |
| live | 6.5 / 7.2 | 134018.0 / 159542.0 | 0.1 / 10.1 | — | 10.4 / 45.6 |

Sampling target 120 Hz over 10 rows per region (staggered strips on wide rows), median / p95 interval 8.3 / 9.1 ms, maximum 27.7 ms. Unmatched framebuffer changes 0.
