| Scenario | Frames | Frame ms med / p95 | LVGL FPS | Visible FPS¹ | FB changes/s | Down → FB ms med / p95 | Up → FB ms med / p95 | App CPU | Sampler CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| idle | 1 | 323.8 / 323.8 | 0.1 | 0.1 | 0.1 | — | — | 2.8% | 5.8% |
| tabs | 41 | 24.5 / 212.9 | 2.2 | 1.0 | 1.2 | 365.7 / 584.3 | 256.8 / 474.8 | 11.9% | 5.2% |
| files | 10 | 81.8 / 3129.4 | 1.4 | 0.5 | 0.7 | 343.0 / 417.2 | 233.0 / 307.0 | 8.2% | 5.3% |
| dialog | 17 | 43.3 / 640.8 | 2.3 | 1.8 | 2.2 | 317.0 / 533.6 | 207.0 / 423.6 | 7.2% | 4.6% |
| hold | 91 | 3.9 / 59.5 | 21.7 | 21.2 | 21.2 | 66.6 / 100.0 | — | 8.3% | 2.8% |
| swipe | 78 | 4.0 / 57.3 | 19.4 | 19.1 | 19.1 | 66.7 / 116.8 | — | 6.4% | 3.6% |
| live | 6 | 125.0 / 295.5 | 0.7 | 0.7 | 2.0 | — | — | 3.8% | 5.4% |

¹ Visible FPS counts LVGL refreshes that changed sampled pixels, matched on the monotonic clock. FB changes/s counts raw signature changes and can include multiple chunks within one refresh. Neither metric measures LCD scanout. CPU uses the full phase. FPS and latency use the active window (down to release plus 500 ms, down to release for hold/swipe, whole phase for idle/live). Down latency includes the programmed hold on controls that act on release.

| Scenario | Flush ms med / p95 | Flushed pixels med / p95 | Handler ms med / p95 | App render ms med / p95 | Tick beside render ms med / p95 |
|---|---:|---:|---:|---:|---:|
| idle | 8.1 / 8.1 | 384000.0 / 384000.0 | 0.1 / 1.6 | — | 0.8 / 13.9 |
| tabs | 7.6 / 36.6 | 6992.0 / 384000.0 | 0.1 / 236.0 | 163.4 / 3309.6 | 0.9 / 5.2 |
| files | 6.8 / 264.5 | 3840.0 / 384000.0 | 0.1 / 213.8 | 130.7 / 2281.1 | 0.7 / 0.9 |
| dialog | 8.4 / 85.8 | 384000.0 / 384000.0 | 0.1 / 141.7 | — | 3.7 / 45.7 |
| hold | 0.3 / 4.2 | 3816.0 / 6984.0 | 1.1 / 24.9 | — | 1.5 / 25.5 |
| swipe | 0.3 / 11.9 | 3024.0 / 5616.0 | 1.9 / 53.1 | — | 5.2 / 61.9 |
| live | 31.5 / 59.6 | 136146.0 / 159542.0 | 0.1 / 30.2 | — | 5.6 / 158.5 |

Sampling target 60 Hz over 10 rows per region, median / p95 interval 16.7 / 17.6 ms, maximum 33.5 ms. Unmatched framebuffer changes 0.

- dialog/close had no sampled response (2).
- dialog/open had no sampled response (1).
- files/next did not log render of files (3).
- files/next had no sampled response (5).
- files/previous did not log render of files (4).
- files/previous had no sampled response (3).
- tabs/controls did not log render of controls (3).
- tabs/controls had no sampled response (2).
- tabs/filament did not log render of filament (1).
- tabs/filament had no sampled response (1).
- tabs/files did not log render of files (4).
- tabs/files had no sampled response (5).
- tabs/home did not log render of home (1).
- tabs/home had no sampled response (1).
- tabs/settings did not log render of settings (2).
- tabs/settings had no sampled response (3).
