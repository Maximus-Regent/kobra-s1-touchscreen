| Effect | Engine | Runs | Missed vblanks | Median FPS (min–max) | CPU ms/frame | Release→first scanout ms | Ready endpoints→first ms | Preparation ms | Flip interval ms | Ordered return taps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| slide | pipelined | 20 | 96 | 74.48 (26.24–76.22) | 5.50 / 6.04 / 6.18 | 57.52 / 124.10 / 188.66 | 51.87 / 79.14 / 105.16 | 17.98 / 49.02 / 65.19 | 13.12 / 26.24 / 236.16 | 2/2 |
| slide | primed | 20 | 74 | 71.17 (43.26–76.22) | 5.34 / 5.75 / 6.23 | 29.44 / 63.71 / 67.62 | 23.26 / 33.42 / 46.90 | 0.38 / 3.55 / 35.20 | 13.12 / 26.24 / 170.56 | 2/2 |
| fade | primed | 10 | 38 | 65.97 (5.44–71.74) | 7.19 / 13.64 / 13.64 | 32.15 / 209.84 / 209.84 | 26.09 / 200.04 / 200.04 | 0.40 / 3.47 / 3.47 | 13.12 / 26.25 / 183.67 | 0/1 |

Milliseconds are median / p95 / max. Misses count missing DRM sequences between the first and final confirmed frames. First-frame latency has its own column. Return-tap checks are outside the timing runs.
fade primed reached the first-flip watchdog on 3/10 trials and skipped 45 animation slots. FPS omits one-frame trials.

| Effect | Engine | Initially pending | Queued before activation | Release→handoff ms | Handoff→pager ms | Producer initialization ms | Pager entry→first paint ms | First paint ms | Queue→scanout ms | Scanout→event seen ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| slide | pipelined | 0/20 | 0/20 | 5.70 / 18.94 / 121.15 | 17.98 / 49.02 / 65.19 | 0.10 / 0.14 / 3.21 | 11.57 / 21.19 / 24.68 | 9.19 / 22.90 / 22.93 | 8.70 / 14.23 / 18.00 | 5.01 / 10.48 / 51.32 |
| slide | primed | 0/20 | 20/20 | 6.11 / 21.80 / 38.95 | 0.38 / 3.55 / 35.20 | 0.08 / 1.70 / 3.22 | 0.15 / 0.39 / 2.41 | 11.82 / 21.82 / 27.24 | 6.01 / 13.45 / 16.65 | 11.17 / 28.77 / 32.42 |
| fade | primed | 0/10 | 10/10 | 5.15 / 16.60 / 16.60 | 0.40 / 3.47 / 3.47 | 0.09 / 0.12 / 0.12 | 0.15 / 5.72 / 5.72 | 16.98 / 191.17 / 191.17 | 7.56 / 13.10 / 13.10 | 16.93 / 70.70 / 70.70 |
