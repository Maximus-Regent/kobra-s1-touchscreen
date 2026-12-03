## profile/deployed — 64.4 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 68.28 MiB (63.03–68.77). Observed established Moonraker connections [()].

user 46.19%, nice 2.99%, system 23.17%, idle 26.76%, iowait 0.02%, irq 0.00%, softirq 0.86%, steal 0.00%. System 3357.3 context switches/s and 1997.6 interrupts/s.
Stable PID CPU sum 30.84% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| gklib | 899 | 9.19% | 8.06–11.16 | -5 | 11.74 | 11.31 | 11.29 | 1078.6 / 55.1 | 0.00% |  |
| kworker/u3:0-uvcvideo | 3303 | 6.01% | 5.11–7.59 | -20 | 0.00 | — | — | 206.7 / 0.0 | 0.00% | worker_thread |
| moonraker.py | 1520 | 3.25% | 2.56–4.20 | 0 | 32.96 | 29.12 | 27.68 | 12.3 / 37.5 | 0.00% |  |
| runner.py | 2918 | 2.76% | 2.68–2.85 | 15 | 12.60 | 8.72 | 7.52 | 0.6 / 36.9 | 0.00% |  |
| mjpg_streamer | 1522 | 1.87% | 1.63–2.26 | 0 | 8.33 | 7.84 | 7.82 | 22.4 / 0.2 | 0.00% |  |
| main.py (deployed) | 2648 | 1.57% | 1.30–1.81 | 10 | 27.57 | 22.74 | 20.35 | 41.5 / 15.5 | 0.05% |  |
| kworker/0:2-events_power_efficient | 1095 | 1.43% | 0.54–2.82 | 0 | 0.00 | — | — | 228.1 / 112.6 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1605 | 0.75% | 0.34–1.05 | 0 | 0.00 | — | — | 125.1 / 0.0 | 0.00% | down_killable |
| kworker/0:1-events | 1011 | 0.64% | 0.00–1.85 | 0 | 0.00 | — | — | 91.4 / 50.2 | 0.00% | worker_thread |
| rinkhals-web | 1366 | 0.49% | 0.39–0.67 | 0 | 4.70 | 4.70 | 4.70 | 53.0 / 34.7 | 0.00% |  |
| gkapi | 922 | 0.47% | 0.33–0.54 | 0 | 9.22 | 9.22 | 9.21 | 47.1 / 2.5 | 0.00% |  |
| dropbear | 795 | 0.36% | 0.19–0.59 | 0 | 0.73 | — | — | 2.8 / 3.9 | 45.28% |  |
| RTW_XMIT_THREAD | 1604 | 0.36% | 0.10–0.53 | 0 | 0.00 | — | — | 117.5 / 1.1 | 0.00% | down_killable |
| kworker/u2:0-events_unbound | 1228 | 0.34% | 0.29–0.41 | 0 | 0.00 | — | — | 98.3 / 1.0 | 0.00% | worker_thread |
| RTWHALXT | 1607 | 0.33% | 0.10–0.53 | 0 | 0.00 | — | — | 63.2 / 56.5 | 0.00% | down_killable |
| kworker/u2:1-events_unbound | 301 | 0.25% | 0.14–0.32 | 0 | 0.00 | — | — | 65.7 / 0.5 | 0.00% | worker_thread |
| mdns_responder.py | 1106 | 0.20% | 0.14–0.24 | 0 | 6.84 | 4.41 | 3.73 | 4.5 / 0.6 | 0.00% |  |
| ksoftirqd/0 | 7 | 0.16% | 0.14–0.18 | 0 | 0.00 | — | — | 94.0 / 0.0 | 0.00% | smpboot_thread_fn |
| RTW_CMD_THREAD | 1606 | 0.11% | 0.10–0.14 | 0 | 0.00 | — | — | 64.9 / 0.8 | 0.00% | down_killable |
| vmcu | 275 | 0.08% | 0.05–0.10 | 0 | 0.00 | — | — | 66.7 / 0.0 | 0.00% | msleep |
| kworker/0:3H-mmc_complete | 91 | 0.05% | 0.05–0.05 | -20 | 0.00 | — | — | 6.5 / 3.3 | 0.00% | worker_thread |
| kswapd0 | 47 | 0.05% | 0.00–0.09 | 0 | 0.00 | — | — | 0.2 / 2.1 | 0.00% | kswapd |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.66 | — | — | 2.0 / 0.2 | 5.16% |  |
| kcompactd0 | 11 | 0.03% | 0.00–0.05 | 0 | 0.00 | — | — | 2.1 / 0.2 | 0.00% | kcompactd |
| mjpg_monitor.sh | 1216 | 0.02% | 0.00–0.05 | 0 | 0.76 | 0.23 | 0.16 | 0.9 / 0.0 | 1.72% |  |
| lighttpd | 1177 | 0.02% | 0.00–0.05 | 0 | 0.72 | 0.22 | 0.17 | 1.1 / 0.0 | 0.00% |  |
| dropbear | 2905 | 0.02% | 0.00–0.05 | 0 | 0.71 | — | — | 0.2 / 0.2 | 0.00% |  |
| dhcp_watchdog.sh | 1101 | 0.02% | 0.00–0.05 | 0 | 0.82 | 0.20 | 0.13 | 0.2 / 0.0 | 0.14% |  |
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
| udhcpc | 2117 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.2 / 0.0 | 0.14% |  |
| udhcpc | 2017 | 0.00% | 0.00–0.00 | 0 | 0.50 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 1.09 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1147 | 0.00% | 0.00–0.00 | 0 | 1.17 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1510 | 0.00% | 0.00–0.00 | 0 | 0.64 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 265 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 260 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1146 | 0.00% | 0.00–0.00 | 0 | 0.68 | 0.22 | 0.17 | 1.1 / 0.0 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2194 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:2-events_unbound | 3304 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:2H-mmc_complete | 87 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0-events | 1456 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2524 | 0.00% | 0.00–0.00 | 0 | 0.75 | — | — | 0.0 / 0.0 | 0.00% |  |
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
| dropbear | 1930 | 0.00% | 0.00–0.00 | 0 | 0.71 | — | — | 0.2 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 414 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1509 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1508 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1608 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 923 | 0.00% | 0.00–0.00 | 0 | 34.18 | 32.63 | 31.57 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| kworker/u3:0-uvcvideo | 3303 | kworker/u3:0-uvcvideo | 5.99% | -20 | 0 | 206.7 / 0.0 |
| runner.py | 2918 | python | 2.76% | 15 | 0 | 0.6 / 36.9 |
| moonraker.py | 1520 | python | 2.20% | 0 | 0 | 4.6 / 26.7 |
| mjpg_streamer | 1530 | mjpg_streamer | 1.87% | 0 | 0 | 22.4 / 0.2 |
| gklib | 918 | gklib | 1.60% | -5 | 0 | 152.1 / 2.9 |
| gklib | 1551 | gklib | 1.49% | -5 | 0 | 123.3 / 13.5 |
| gklib | 911 | gklib | 1.47% | -5 | 0 | 126.2 / 12.7 |
| kworker/0:2-events_power_efficient | 1095 | kworker/0:2-events_power_efficient | 1.43% | 0 | 0 | 228.1 / 112.6 |
| gklib | 906 | gklib | 1.32% | -5 | 0 | 414.7 / 2.1 |
| gklib | 919 | gklib | 1.16% | -5 | 0 | 87.1 / 11.1 |
| main.py (deployed) | 2648 | python | 1.14% | 10 | 0 | 38.9 / 11.1 |
| gklib | 921 | gklib | 1.05% | -5 | 0 | 91.2 / 6.4 |
| gklib | 910 | gklib | 1.00% | -5 | 0 | 78.0 / 6.3 |
| RTW_RECV_THREAD | 1605 | RTW_RECV_THREAD | 0.75% | 0 | 1 | 125.1 / 0.0 |
| kworker/0:1-events | 1011 | kworker/0:1-events | 0.64% | 0 | 0 | 91.4 / 50.2 |
| moonraker.py | 2054 | python | 0.50% | 0 | 0 | 2.4 / 5.5 |
| moonraker.py | 2811 | python | 0.49% | 0 | 0 | 2.4 / 5.0 |
| main.py (deployed) | 2765 | python | 0.39% | 10 | 0 | 2.1 / 4.3 |
| dropbear | 795 | dropbear | 0.36% | 0 | 0 | 2.8 / 3.9 |
| RTW_XMIT_THREAD | 1604 | RTW_XMIT_THREAD | 0.36% | 0 | 0 | 117.5 / 1.1 |
| kworker/u2:0-events_unbound | 1228 | kworker/u2:0-events_unbound | 0.34% | 0 | 0 | 98.3 / 1.0 |
| RTWHALXT | 1607 | RTWHALXT | 0.33% | 0 | 0 | 63.2 / 56.5 |
| rinkhals-web | 1366 | rinkhals-web | 0.27% | 0 | 0 | 0.3 / 30.5 |
| kworker/u2:1-events_unbound | 301 | kworker/u2:1-events_unbound | 0.25% | 0 | 0 | 65.7 / 0.5 |
| gkapi | 930 | gkapi | 0.24% | 0 | 0 | 7.3 / 1.3 |
| mdns_responder.py | 1106 | python3 | 0.20% | 0 | 0 | 4.5 / 0.6 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.16% | 0 | 2 | 94.0 / 0.0 |
| gkapi | 934 | gkapi | 0.16% | 0 | 0 | 4.9 / 1.1 |
| rinkhals-web | 1370 | rinkhals-web | 0.11% | 0 | 0 | 1.1 / 3.9 |
| rinkhals-web | 1369 | rinkhals-web | 0.11% | 0 | 0 | 48.5 / 0.3 |
| RTW_CMD_THREAD | 1606 | RTW_CMD_THREAD | 0.11% | 0 | 0 | 64.9 / 0.8 |
| moonraker.py | 1798 | python | 0.09% | 0 | 0 | 2.9 / 0.2 |
| gkapi | 925 | gkapi | 0.09% | 0 | 0 | 34.8 / 0.2 |
| vmcu | 275 | vmcu | 0.08% | 0 | 0 | 66.7 / 0.0 |
| gklib | 920 | gklib | 0.06% | -5 | 0 | 6.2 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.05% | -20 | 0 | 6.5 / 3.3 |
| kswapd0 | 47 | kswapd0 | 0.05% | 0 | 0 | 0.2 / 2.1 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.2 |
| main.py (deployed) | 2743 | python | 0.03% | 10 | 0 | 0.5 / 0.2 |
| kcompactd0 | 11 | kcompactd0 | 0.03% | 0 | 0 | 2.1 / 0.2 |
| rinkhals-web | 1398 | rinkhals-web | 0.02% | 0 | 0 | 3.0 / 0.0 |
| mjpg_monitor.sh | 1216 | exe | 0.02% | 0 | 0 | 0.9 / 0.0 |
| lighttpd | 1177 | lighttpd | 0.02% | 0 | 0 | 1.1 / 0.0 |
| dhcp_watchdog.sh | 1101 | sh | 0.02% | 0 | 0 | 0.2 / 0.0 |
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
| rtk_hciattach | 1510 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 265 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| queue_work1 | 260 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 259 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2053 | python | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1531 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1522 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2770 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2769 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2767 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2766 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1146 | lighttpd | 0.00% | 0 | 0 | 1.1 / 0.0 |
| kworker/u3:2-uvcvideo | 2194 | kworker/u3:2-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:2-events_unbound | 3304 | kworker/u2:2-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:2H-mmc_complete | 87 | kworker/0:2H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:0-events | 1456 | kworker/0:0-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2524 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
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
| dropbear | 2905 | dropbear | 0.00% | 0 | 0 | 0.2 / 0.2 |
| dropbear | 1930 | dropbear | 0.00% | 0 | 0 | 0.2 / 0.0 |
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

- 48 GIC-0  84 Level     dw-mci 805.52
- 17 GIC-0  29 Level     arch_timer 575.83
- 57 GIC-0  86 Level     xhci-hcd:usb1 441.58
- 33 GIC-0  60 Level     ttyS3 135.31
- 47 GIC-0  80 Level     dw-mci 35.51
- 34 GIC-0  62 Level     ttyS5 5.56

Softirqs events/s

- TASKLET 686.88
- HI 249.99
- RCU 116.59
- NET_RX 73.97
- TIMER 69.02
- BLOCK 3.18

## profile/A-forward — incomplete, 0.0 s
