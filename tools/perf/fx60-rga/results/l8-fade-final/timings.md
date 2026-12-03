| Effect | Engine | Runs | Missed vblanks | Median FPS (min–max) | CPU ms/frame | Release→first scanout ms | Ready endpoints→first ms | Preparation ms | Flip interval ms | Ordered return taps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fade | primed | 20 | 67 | 66.69 (3.46–76.22) | 7.18 / 14.36 / 16.11 | 30.40 / 57.38 / 96.03 | 24.11 / 49.22 / 91.05 | 0.41 / 2.73 / 4.21 | 13.12 / 39.36 / 288.65 | 0/2 |
| fade | pipelined | 20 | 41 | 76.21 (45.17–76.22) | 6.76 / 8.17 / 8.30 | 57.31 / 101.40 / 124.55 | 52.39 / 88.17 / 120.36 | 18.84 / 60.08 / 103.16 | 13.12 / 26.24 / 131.20 | 0/2 |

Milliseconds are median / p95 / max. Misses count missing DRM sequences between the first and final confirmed frames. First-frame latency has its own column. Return-tap checks are outside the timing runs.
fade primed reached the first-flip watchdog on 1/20 trials and skipped 15 animation slots. FPS omits one-frame trials.
fade primed skipped 74 animation slots with 1 watchdog cuts. First-painter CPU ms: 5.06 / 5.34 / 5.59.
fade pipelined skipped 0 animation slots with 0 watchdog cuts. First-painter CPU ms: 4.67 / 6.60 / 6.63.

| Effect | Engine | Initially pending | Queued before activation | Release→handoff ms | Handoff→pager ms | Producer initialization ms | Pager entry→first paint ms | First paint ms | Queue→scanout ms | Scanout→event seen ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fade | primed | 0/20 | 20/20 | 5.61 / 9.86 / 10.30 | 0.41 / 2.73 / 4.21 | 0.10 / 0.27 / 0.31 | 0.19 / 0.53 / 3.92 | 14.97 / 44.78 / 71.00 | 7.29 / 14.62 / 19.32 | 16.29 / 33.02 / 275.70 |
| fade | pipelined | 0/20 | 0/20 | 5.27 / 13.95 / 34.60 | 18.84 / 60.08 / 103.16 | 2.03 / 19.28 / 22.94 | 7.26 / 15.46 / 34.67 | 9.18 / 16.56 / 23.79 | 8.11 / 17.98 / 20.42 | 4.70 / 9.01 / 11.05 |
