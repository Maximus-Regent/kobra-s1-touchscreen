## deployed-observation/deployed — 62.9 s

Brightness 255. Panel owner values [('design',)]. MemAvailable median 69.07 MiB (68.30–69.86). Observed established Moonraker connections [()].

user 50.96%, nice 8.47%, system 17.27%, idle 22.23%, iowait 0.05%, irq 0.00%, softirq 1.03%, steal 0.00%. System 4106.3 context switches/s and 2359.7 interrupts/s.
Stable PID CPU sum 38.08% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1520 | 8.15% | 6.45–9.67 | 0 | 32.89 | — | — | 18.4 / 116.8 | 0.00% |  |
| gklib | 899 | 7.94% | 7.18–8.63 | -5 | 12.14 | — | — | 904.3 / 43.0 | 0.00% |  |
| python | 3288 | 6.83% | 5.70–8.65 | 10 | 25.35 | — | — | 76.3 / 83.9 | 0.00% |  |
| kworker/u3:0-uvcvideo | 3303 | 4.95% | 4.30–5.39 | -20 | 0.00 | — | — | 169.6 / 0.0 | 0.00% | worker_thread |
| python | 3384 | 2.37% | 2.32–2.40 | 15 | 6.00 | — | — | 0.0 / 34.3 | 0.00% |  |
| mjpg_streamer | 1522 | 1.62% | 1.42–1.75 | 0 | 8.30 | — | — | 18.8 / 0.2 | 0.00% |  |
| python | 3241 | 0.83% | 0.82–0.85 | 0 | 10.70 | — | — | 6.3 / 0.6 | 0.00% |  |
| kworker/0:0-events_power_efficient | 1006 | 0.78% | 0.44–0.97 | 0 | 0.00 | — | — | 148.5 / 54.1 | 0.00% | worker_thread |
| RTW_XMIT_THREAD | 1604 | 0.70% | 0.50–0.97 | 0 | 0.00 | — | — | 435.1 / 4.9 | 0.00% | down_killable |
| kworker/0:1-events | 1139 | 0.54% | 0.45–0.68 | 0 | 0.00 | — | — | 94.4 / 37.3 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1605 | 0.42% | 0.39–0.48 | 0 | 0.00 | — | — | 64.9 / 0.0 | 0.00% | down_killable |
| gkapi | 922 | 0.41% | 0.24–0.60 | 0 | 9.49 | — | — | 38.0 / 1.7 | 0.00% |  |
| RTWHALXT | 1607 | 0.38% | 0.30–0.43 | 0 | 0.00 | — | — | 30.4 / 62.7 | 0.00% | down_killable |
| rinkhals-web | 1366 | 0.36% | 0.00–0.55 | 0 | 4.54 | — | — | 43.8 / 27.1 | 0.00% |  |
| dropbear | 795 | 0.36% | 0.29–0.40 | 0 | 0.73 | — | — | 2.5 / 2.8 | 0.00% |  |
| dropbear | 1930 | 0.28% | 0.24–0.30 | 0 | 0.71 | — | — | 6.2 / 0.7 | 0.00% |  |
| kworker/u2:1-events_unbound | 301 | 0.25% | 0.24–0.25 | 0 | 0.00 | — | — | 74.3 / 0.2 | 0.00% | worker_thread |
| kworker/u2:2-events_unbound | 3304 | 0.23% | 0.20–0.24 | 0 | 0.00 | — | — | 60.4 / 0.5 | 0.00% | worker_thread |
| python3 | 1106 | 0.20% | 0.10–0.29 | 0 | 6.84 | — | — | 3.9 / 0.4 | 0.00% |  |
| ksoftirqd/0 | 7 | 0.16% | 0.14–0.20 | 0 | 0.00 | — | — | 89.8 / 0.0 | 0.00% | smpboot_thread_fn |
| RTW_CMD_THREAD | 1606 | 0.10% | 0.05–0.15 | 0 | 0.00 | — | — | 51.7 / 0.5 | 0.00% | down_killable |
| vmcu | 275 | 0.07% | 0.05–0.10 | 0 | 0.00 | — | — | 56.4 / 0.0 | 0.00% | msleep |
| init | 1 | 0.07% | 0.05–0.10 | 0 | 0.66 | — | — | 1.9 / 0.2 | 0.00% |  |
| lighttpd | 1177 | 0.02% | 0.00–0.05 | 0 | 0.72 | — | — | 1.0 / 0.0 | 0.00% |  |
| kworker/0:3H-mmc_complete | 91 | 0.02% | 0.00–0.05 | -20 | 0.00 | — | — | 5.1 / 2.7 | 0.00% | worker_thread |
| kcompactd0 | 11 | 0.02% | 0.00–0.05 | 0 | 0.00 | — | — | 1.8 / 0.1 | 0.00% | kcompactd |
| exe | 1216 | 0.02% | 0.00–0.05 | 0 | 0.76 | — | — | 0.7 / 0.1 | 0.00% |  |
| dropbear | 3377 | 0.02% | 0.00–0.05 | 0 | 0.71 | — | — | 0.1 / 0.1 | 0.00% |  |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1556 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 274 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 263 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2117 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.2 / 0.0 | 0.00% |  |
| udhcpc | 2017 | 0.00% | 0.00–0.00 | 0 | 0.50 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 1.09 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1147 | 0.00% | 0.00–0.00 | 0 | 1.17 | — | — | 0.0 / 0.0 | 0.00% |  |
| sh | 1101 | 0.00% | 0.00–0.00 | 0 | 0.82 | — | — | 0.2 / 0.0 | 0.00% |  |
| rtk_hciattach | 1510 | 0.00% | 0.00–0.00 | 0 | 0.64 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 265 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 260 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1146 | 0.00% | 0.00–0.00 | 0 | 0.68 | — | — | 0.9 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 1367 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1161 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:2H-mmc_complete | 87 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:2-pm | 1429 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 262 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 261 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 251 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1275 | 0.00% | 0.00–0.00 | 0 | 0.77 | — | — | 0.0 / 0.0 | 0.00% |  |
| dropbear | 3388 | 0.00% | 0.00–0.00 | 0 | 0.71 | — | — | 0.0 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 414 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1509 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1508 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1608 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 923 | 0.00% | 0.00–0.00 | 0 | 34.18 | — | — | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1520 | python | 7.06% | 0 | 0 | 5.9 / 107.1 |
| python | 3288 | python | 5.57% | 10 | 0 | 58.2 / 66.9 |
| kworker/u3:0-uvcvideo | 3303 | kworker/u3:0-uvcvideo | 4.95% | -20 | 0 | 169.6 / 0.0 |
| python | 3384 | python | 2.37% | 15 | 0 | 0.0 / 34.3 |
| mjpg_streamer | 1530 | mjpg_streamer | 1.59% | 0 | 0 | 18.8 / 0.2 |
| gklib | 919 | gklib | 1.45% | -5 | 0 | 103.0 / 13.2 |
| gklib | 918 | gklib | 1.36% | -5 | 0 | 127.1 / 2.4 |
| gklib | 911 | gklib | 1.34% | -5 | 0 | 100.0 / 8.0 |
| gklib | 906 | gklib | 1.14% | -5 | 0 | 346.5 / 2.0 |
| gklib | 921 | gklib | 0.93% | -5 | 0 | 86.5 / 6.8 |
| gklib | 910 | gklib | 0.93% | -5 | 0 | 82.2 / 5.9 |
| moonraker.py | 2054 | python | 0.83% | 0 | 0 | 3.0 / 9.0 |
| kworker/0:0-events_power_efficient | 1006 | kworker/0:0-events_power_efficient | 0.78% | 0 | 0 | 148.5 / 54.1 |
| python | 3425 | python | 0.77% | 10 | 0 | 7.3 / 12.1 |
| gklib | 1551 | gklib | 0.74% | -5 | 0 | 53.9 / 4.6 |
| RTW_XMIT_THREAD | 1604 | RTW_XMIT_THREAD | 0.70% | 0 | 0 | 435.1 / 4.9 |
| kworker/0:1-events | 1139 | kworker/0:1-events | 0.54% | 0 | 0 | 94.4 / 37.3 |
| RTW_RECV_THREAD | 1605 | RTW_RECV_THREAD | 0.42% | 0 | 1 | 64.9 / 0.0 |
| python | 3422 | python | 0.41% | 10 | 0 | 10.4 / 3.8 |
| RTWHALXT | 1607 | RTWHALXT | 0.38% | 0 | 0 | 30.4 / 62.7 |
| dropbear | 795 | dropbear | 0.36% | 0 | 0 | 2.5 / 2.8 |
| moonraker.py | 1798 | python | 0.28% | 0 | 0 | 8.8 / 0.7 |
| dropbear | 1930 | dropbear | 0.28% | 0 | 0 | 6.2 / 0.7 |
| kworker/u2:1-events_unbound | 301 | kworker/u2:1-events_unbound | 0.26% | 0 | 0 | 74.3 / 0.2 |
| python | 3241 | python | 0.21% | 0 | 0 | 6.3 / 0.6 |
| kworker/u2:2-events_unbound | 3304 | kworker/u2:2-events_unbound | 0.21% | 0 | 0 | 60.4 / 0.5 |
| python3 | 1106 | python3 | 0.20% | 0 | 0 | 3.9 / 0.4 |
| gkapi | 930 | gkapi | 0.20% | 0 | 0 | 6.3 / 0.5 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.16% | 0 | 2 | 89.8 / 0.0 |
| gkapi | 934 | gkapi | 0.15% | 0 | 0 | 4.0 / 1.2 |
| rinkhals-web | 1398 | rinkhals-web | 0.11% | 0 | 0 | 0.3 / 15.7 |
| rinkhals-web | 1366 | rinkhals-web | 0.11% | 0 | 0 | 0.2 / 11.2 |
| rinkhals-web | 1369 | rinkhals-web | 0.10% | 0 | 0 | 40.4 / 0.1 |
| RTW_CMD_THREAD | 1606 | RTW_CMD_THREAD | 0.10% | 0 | 0 | 51.7 / 0.5 |
| vmcu | 275 | vmcu | 0.07% | 0 | 0 | 56.4 / 0.0 |
| python | 3432 | python | 0.07% | 10 | 0 | 0.3 / 0.7 |
| init | 1 | init | 0.07% | 0 | 0 | 1.9 / 0.2 |
| gklib | 920 | gklib | 0.05% | -5 | 0 | 5.2 / 0.0 |
| gkapi | 925 | gkapi | 0.05% | 0 | 0 | 27.7 / 0.0 |
| rinkhals-web | 1370 | rinkhals-web | 0.02% | 0 | 0 | 2.9 / 0.0 |
| python | 3426 | python | 0.02% | 10 | 0 | 0.1 / 0.4 |
| moonraker.py | 2053 | python | 0.02% | 0 | 0 | 0.7 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.02% | -20 | 0 | 5.1 / 2.7 |
| kcompactd0 | 11 | kcompactd0 | 0.02% | 0 | 0 | 1.8 / 0.1 |
| exe | 1216 | exe | 0.02% | 0 | 0 | 0.7 / 0.1 |
| dropbear | 3377 | dropbear | 0.02% | 0 | 0 | 0.1 / 0.1 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1556 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 271 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 274 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 272 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 273 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 270 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 263 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2117 | udhcpc | 0.00% | 0 | 0 | 0.2 / 0.0 |
| udhcpc | 2017 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1147 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 1101 | sh | 0.00% | 0 | 0 | 0.2 / 0.0 |
| rtk_hciattach | 1510 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 265 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| queue_work1 | 260 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 259 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| python | 3434 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| python | 3431 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| python | 3428 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1531 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1522 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| lighttpd | 1177 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1146 | lighttpd | 0.00% | 0 | 0 | 0.9 / 0.0 |
| kworker/u3:1-uvcvideo | 1367 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:0-events_unbound | 1161 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:2H-mmc_complete | 87 | kworker/0:2H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:2-pm | 1429 | kworker/0:2-pm | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 262 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 261 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 251 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 908 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 907 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 899 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 926 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 922 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1275 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dropbear | 3388 | dropbear | 0.00% | 0 | 0 | 0.0 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 414 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1509 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1508 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1608 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 941 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 937 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 923 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1567 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1559 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1558 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1557 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 48 GIC-0  84 Level     dw-mci 1124.23
- 17 GIC-0  29 Level     arch_timer 626.63
- 57 GIC-0  86 Level     xhci-hcd:usb1 450.94
- 33 GIC-0  60 Level     ttyS3 135.12
- 47 GIC-0  80 Level     dw-mci 13.38
- 34 GIC-0  62 Level     ttyS5 5.51
- 37 GIC-0 121 Level     ff990000.vop 3.88

Softirqs events/s

- TASKLET 1008.03
- HI 249.68
- RCU 121.54
- TIMER 72.64
- NET_RX 67.87
- BLOCK 2.73

