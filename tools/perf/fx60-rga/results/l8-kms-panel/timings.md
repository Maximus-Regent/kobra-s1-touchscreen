| Effect | Engine | Runs | Missed vblanks | Median FPS (min–max) | CPU ms/frame | Release→first scanout ms | Ready endpoints→first ms | Preparation ms | Flip interval ms | Ordered return taps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| slide | serial | 20 | 236 | 58.22 (18.40–69.59) | 5.76 / 6.42 / 6.98 | 32.91 / 289.11 / 488.89 | 22.04 / 121.15 / 320.64 | 12.45 / 111.76 / 314.07 | 13.12 / 52.48 / 170.56 | 2/2 |
| slide | neon | 20 | 67 | 72.75 (36.38–76.22) | 5.41 / 6.07 / 6.23 | 57.12 / 76.89 / 87.69 | 50.33 / 71.36 / 81.88 | 20.88 / 38.61 / 71.19 | 13.12 / 26.24 / 262.38 | 2/2 |
| fade | neon | 20 | 41 | 71.74 (48.78–76.22) | 6.90 / 8.19 / 8.78 | 70.76 / 133.89 / 170.48 | 59.42 / 126.74 / 136.06 | 27.36 / 99.88 / 102.77 | 13.12 / 26.24 / 78.72 | 2/2 |
| fade | serial | 20 | 309 | 45.16 (18.48–55.43) | 8.26 / 9.29 / 9.85 | 34.00 / 234.56 / 362.58 | 23.53 / 64.33 / 120.09 | 17.57 / 50.83 / 112.40 | 26.24 / 65.53 / 275.52 | 2/2 |

Milliseconds are median / p95 / max. Misses count missing DRM sequences between the first and final confirmed frames. First-frame latency has its own column. Return-tap checks are outside the timing runs.
