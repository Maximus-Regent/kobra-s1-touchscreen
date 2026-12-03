| Engine | Transition | Size | n | FPS median (range) | Frames presented | Missed slots | Loop CPU ms/frame | Request-to-first flip ms | Anchor-to-first flip ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| rga | slide | 800 × 480 | 5 | 69.29 (50.81–72.76) | 16–21/22 | 1–7 | 1.70/1.93/1.93 | 38.71/45.79/45.79 | 13.12/13.12/13.12 |

| Engine | Transition | Size | Run | Frames | FPS | Flip intervals | Held vblanks | Missed slots | Composer job wall | Composer CPU | Loop CPU |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| rga | slide | 800 × 480 | 1 | 18/22 | 62.36 | 13.12/39.36/39.36 | 4 | 4 | 1.30/9.12/9.12 | 1.47/3.32/3.32 | loop CPU 1.93 ms/frame |
| rga | slide | 800 × 480 | 2 | 21/22 | 72.76 | 13.12/13.13/26.24 | 1 | 1 | 1.50/4.05/5.85 | 1.34/1.59/1.68 | loop CPU 1.69 ms/frame |
| rga | slide | 800 × 480 | 3 | 20/22 | 69.29 | 13.12/26.24/26.24 | 2 | 2 | 1.33/2.11/2.85 | 1.27/1.46/1.62 | loop CPU 1.65 ms/frame |
| rga | slide | 800 × 480 | 4 | 16/22 | 50.81 | 13.12/65.60/65.60 | 8 | 7 | 1.40/2.32/2.32 | 1.30/1.99/1.99 | loop CPU 1.70 ms/frame |
| rga | slide | 800 × 480 | 5 | 21/22 | 72.76 | 13.12/13.14/26.24 | 1 | 1 | 1.39/1.92/2.06 | 1.32/1.57/1.60 | loop CPU 1.71 ms/frame |
