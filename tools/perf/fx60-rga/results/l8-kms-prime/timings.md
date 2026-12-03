| Effect | Engine | Runs | Missed vblanks | Median FPS (min–max) | CPU ms/frame | Release→first scanout ms | Ready endpoints→first ms | Preparation ms | Flip interval ms | Ordered return taps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| slide | pipelined | 10 | 155 | 72.75 (12.31–76.22) | 5.20 / 6.29 / 6.29 | 76.88 / 424.77 / 424.77 | 69.58 / 365.37 / 365.37 | 23.13 / 162.63 / 162.63 | 13.12 / 65.60 / 236.16 | 1/1 |
| slide | primed | 0 | 0 | — | — | — | — | — | — | 0/1 |

Milliseconds are median / p95 / max. Misses count missing DRM sequences between the first and final confirmed frames. First-frame latency has its own column. Return-tap checks are outside the timing runs.

| Effect | Engine | Initially pending | Queued before activation | Release→handoff ms | Handoff→pager ms | Producer initialization ms | Pager accepted→first paint ms | First paint ms | Queue→scanout ms | Scanout→event seen ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| slide | pipelined | 0/10 | 0/10 | 6.00 / 206.28 / 206.28 | 23.13 / 162.63 / 162.63 | 0.11 / 0.31 / 0.31 | 12.66 / 137.98 / 137.98 | 9.18 / 122.63 / 122.63 | 7.79 / 13.88 / 13.88 | 3.33 / 118.16 / 118.16 |
