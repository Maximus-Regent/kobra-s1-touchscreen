## tail/service-rinkhals-web-A — 21.1 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 72.56 MiB (72.34–72.79). Observed established Moonraker connections [(), ('local',)].

user 23.74%, nice 1.77%, system 16.53%, idle 57.53%, iowait 0.05%, irq 0.00%, softirq 0.39%, steal 0.00%. System 2717.7 context switches/s and 1492.4 interrupts/s.
Stable PID CPU sum 29.97% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 8.93% | 8.93–8.93 | 0 | 30.16 | 26.27 | 24.84 | 20.5 / 88.0 | 0.00% |  |
| gklib | 901 | 8.14% | 8.14–8.14 | -5 | 11.71 | 11.23 | 11.20 | 967.5 / 44.1 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 3.43% | 3.43–3.43 | -20 | 0.00 | — | — | 110.6 / 0.0 | 0.00% | worker_thread |
| runner.py | 2527 | 2.65% | 2.65–2.65 | 0 | 12.58 | 8.87 | 7.57 | 0.6 / 20.4 | 0.00% |  |
| main.py (deployed) | 2273 | 1.96% | 1.96–1.96 | 10 | 26.25 | 21.39 | 19.00 | 34.9 / 22.3 | 0.00% |  |
| mjpg_streamer | 1526 | 1.77% | 1.77–1.77 | 0 | 8.31 | 7.82 | 7.79 | 20.0 / 0.1 | 0.00% |  |
| kworker/0:0-events | 2514 | 0.74% | 0.74–0.74 | 0 | 0.00 | — | — | 167.5 / 58.0 | 0.00% | worker_thread |
| gkapi | 924 | 0.54% | 0.54–0.54 | 0 | 10.10 | 10.10 | 10.10 | 53.0 / 12.1 | 0.00% |  |
| mdns_responder.py | 1109 | 0.29% | 0.29–0.29 | 0 | 6.86 | 4.42 | 3.73 | 5.0 / 0.6 | 0.00% |  |
| kworker/u2:3-events_unbound | 1945 | 0.29% | 0.29–0.29 | 0 | 0.00 | — | — | 82.2 / 0.5 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1608 | 0.29% | 0.29–0.29 | 0 | 0.00 | — | — | 44.1 / 0.0 | 0.00% | down_killable |
| kworker/u2:1-events_unbound | 2048 | 0.20% | 0.20–0.20 | 0 | 0.00 | — | — | 64.1 / 0.5 | 0.00% | worker_thread |
| ksoftirqd/0 | 7 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 49.4 / 0.0 | 0.00% | smpboot_thread_fn |
| dropbear | 797 | 0.10% | 0.10–0.10 | 0 | 0.73 | — | — | 0.6 / 0.6 | 5.15% |  |
| dropbear | 2526 | 0.10% | 0.10–0.10 | 0 | 0.71 | — | — | 0.2 / 0.1 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.10% | 0.10–0.10 | 0 | 0.75 | 0.20 | 0.13 | 0.3 / 0.0 | 0.20% |  |
| RTW_CMD_THREAD | 1609 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 51.4 / 1.2 | 0.00% | down_killable |
| vmcu | 275 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 59.9 / 0.0 | 0.00% | msleep |
| mjpg_monitor.sh | 1219 | 0.05% | 0.05–0.05 | 0 | 0.81 | 0.23 | 0.16 | 0.8 / 0.0 | 1.67% |  |
| lighttpd | 1180 | 0.05% | 0.05–0.05 | 0 | 0.71 | 0.22 | 0.17 | 1.0 / 0.0 | 0.00% |  |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.3 | 2.89% |  |
| RTWHALXT | 1610 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 4.6 / 4.7 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.2 / 0.0 | 0.00% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rinkhals-web | 1369 | 0.00% | 0.00–0.00 | 0 | 6.30 | 6.30 | 6.30 | 1.9 / 0.0 | 0.00% |  |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 0.68 | 0.22 | 0.17 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:0-uvcvideo | 1328 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.1 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1379 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:2-events | 1227 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.2 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 1670 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-kblockd | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 1.0 / 0.5 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kcompactd0 | 11 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTW_XMIT_THREAD | 1607 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 9.5 / 0.2 | 0.00% | down_killable |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 7.75% | 0 | 0 | 7.2 / 81.1 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 3.43% | -20 | 0 | 110.6 / 0.0 |
| runner.py | 2527 | python | 2.65% | 0 | 0 | 0.6 / 20.4 |
| mjpg_streamer | 1534 | mjpg_streamer | 1.77% | 0 | 0 | 20.0 / 0.1 |
| gklib | 923 | gklib | 1.57% | -5 | 0 | 96.2 / 11.6 |
| gklib | 3745 | gklib | 1.47% | -5 | 0 | 77.0 / 13.7 |
| gklib | 920 | gklib | 1.32% | -5 | 0 | 135.4 / 2.1 |
| main.py (deployed) | 2273 | python | 1.18% | 10 | 0 | 32.6 / 13.8 |
| gklib | 921 | gklib | 1.18% | -5 | 0 | 128.0 / 7.8 |
| gklib | 908 | gklib | 1.13% | -5 | 0 | 369.5 / 0.7 |
| moonraker.py | 2276 | python | 0.83% | 0 | 0 | 3.0 / 6.3 |
| main.py (deployed) | 2299 | python | 0.83% | 10 | 0 | 2.3 / 8.5 |
| kworker/0:0-events | 2514 | kworker/0:0-events | 0.74% | 0 | 0 | 167.5 / 58.0 |
| gklib | 913 | gklib | 0.74% | -5 | 0 | 72.2 / 2.5 |
| gklib | 901 | gklib | 0.64% | -5 | 0 | 83.6 / 5.6 |
| moonraker.py | 1931 | python | 0.34% | 0 | 0 | 10.4 / 0.6 |
| mdns_responder.py | 1109 | python3 | 0.29% | 0 | 0 | 5.0 / 0.6 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.29% | 0 | 0 | 82.2 / 0.5 |
| gkapi | 934 | gkapi | 0.29% | 0 | 0 | 7.7 / 5.8 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.29% | 0 | 1 | 44.1 / 0.0 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.20% | 0 | 0 | 64.1 / 0.5 |
| gkapi | 924 | gkapi | 0.20% | 0 | 0 | 3.2 / 6.1 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.10% | 0 | 2 | 49.4 / 0.0 |
| gklib | 922 | gklib | 0.10% | -5 | 0 | 5.6 / 0.0 |
| gkapi | 927 | gkapi | 0.10% | 0 | 0 | 42.1 / 0.1 |
| dropbear | 797 | dropbear | 0.10% | 0 | 0 | 0.6 / 0.6 |
| dhcp_watchdog.sh | 1104 | sh | 0.10% | 0 | 0 | 0.3 / 0.0 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.10% | 0 | 0 | 51.4 / 1.2 |
| vmcu | 275 | vmcu | 0.05% | 0 | 0 | 59.9 / 0.0 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.3 |
| dropbear | 2526 | dropbear | 0.05% | 0 | 0 | 0.2 / 0.1 |
| RTWHALXT | 1610 | RTWHALXT | 0.05% | 0 | 0 | 4.6 / 4.7 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.2 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.00% | 0 | 0 | 0.2 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.00% | 0 | 0 | 1.7 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.00% | 0 | 0 | 0.8 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2300 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2297 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 0.00% | -20 | 0 | 0.1 / 0.0 |
| kworker/u2:0-events_unbound | 1379 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.00% | 0 | 0 | 0.2 / 0.0 |
| kworker/0:1-events | 1670 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:0H-kblockd | 4 | kworker/0:0H-kblockd | 0.00% | -20 | 0 | 1.0 / 0.5 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.00% | 0 | 0 | 2.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.00% | 0 | 0 | 9.5 / 0.2 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 480.92
- 57 GIC-0  86 Level     xhci-hcd:usb1 443.01
- 48 GIC-0  84 Level     dw-mci 423.03
- 33 GIC-0  60 Level     ttyS3 135.22
- 34 GIC-0  62 Level     ttyS5 5.50
- 47 GIC-0  80 Level     dw-mci 4.70

Softirqs events/s

- TASKLET 338.72
- HI 250.04
- RCU 68.94
- TIMER 66.57
- NET_RX 31.36
- BLOCK 0.47

## tail/service-rinkhals-web-B — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 72.21 MiB (72.16–72.25). Observed established Moonraker connections [()].

user 25.99%, nice 1.57%, system 19.22%, idle 52.44%, iowait 0.00%, irq 0.00%, softirq 0.78%, steal 0.00%. System 2816.5 context switches/s and 1564.8 interrupts/s.
Stable PID CPU sum 31.38% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 9.40% | 9.40–9.40 | 0 | 30.16 | 26.27 | 24.84 | 22.3 / 100.5 | 0.00% |  |
| gklib | 901 | 8.02% | 8.02–8.02 | -5 | 11.71 | 11.23 | 11.20 | 1005.0 / 88.6 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 4.93% | 4.93–4.93 | -20 | 0.00 | — | — | 169.9 / 0.0 | 0.00% | worker_thread |
| runner.py | 2527 | 2.49% | 2.49–2.49 | 0 | 12.62 | 8.91 | 7.61 | 0.6 / 25.4 | 0.00% |  |
| main.py (deployed) | 2273 | 2.07% | 2.07–2.07 | 10 | 26.25 | 21.40 | 19.01 | 35.1 / 25.5 | 0.05% |  |
| mjpg_streamer | 1526 | 1.66% | 1.66–1.66 | 0 | 8.31 | 7.82 | 7.79 | 20.0 / 0.1 | 0.00% |  |
| kworker/0:0-events | 2514 | 0.74% | 0.74–0.74 | 0 | 0.00 | — | — | 172.0 / 60.0 | 0.00% | worker_thread |
| gkapi | 924 | 0.60% | 0.60–0.60 | 0 | 10.10 | 10.10 | 10.10 | 63.9 / 11.4 | 0.00% |  |
| RTW_RECV_THREAD | 1608 | 0.28% | 0.28–0.28 | 0 | 0.00 | — | — | 46.2 / 0.0 | 0.00% | down_killable |
| mdns_responder.py | 1109 | 0.23% | 0.23–0.23 | 0 | 6.86 | 4.42 | 3.73 | 5.8 / 1.0 | 0.00% |  |
| kworker/u2:3-events_unbound | 1945 | 0.23% | 0.23–0.23 | 0 | 0.00 | — | — | 69.1 / 0.5 | 0.00% | worker_thread |
| kworker/u2:1-events_unbound | 2048 | 0.23% | 0.23–0.23 | 0 | 0.00 | — | — | 76.0 / 0.3 | 0.00% | worker_thread |
| vmcu | 275 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 59.9 / 0.0 | 0.00% | msleep |
| ksoftirqd/0 | 7 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 51.2 / 0.0 | 0.00% | smpboot_thread_fn |
| init | 1 | 0.09% | 0.09–0.09 | 0 | 0.39 | — | — | 2.0 / 0.3 | 2.72% |  |
| RTW_CMD_THREAD | 1609 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 54.9 / 1.6 | 0.00% | down_killable |
| kcompactd0 | 11 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| dropbear | 797 | 0.05% | 0.05–0.05 | 0 | 0.73 | — | — | 0.6 / 0.4 | 4.88% |  |
| RTWHALXT | 1610 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 4.9 / 5.0 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.1 / 0.0 | 0.00% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 2694 | 0.00% | 0.00–0.00 | 0 | 0.75 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rinkhals-web | 1369 | 0.00% | 0.00–0.00 | 0 | 6.30 | 6.30 | 6.30 | 0.0 / 0.0 | 0.00% |  |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mjpg_monitor.sh | 1219 | 0.00% | 0.00–0.00 | 0 | 0.81 | 0.22 | 0.16 | 0.8 / 0.0 | 1.52% |  |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 0.71 | 0.22 | 0.17 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 0.68 | 0.22 | 0.17 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u3:0-uvcvideo | 1328 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1379 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:2-events | 1227 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.1 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 1670 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-mmc_complete | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 1.0 / 0.5 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dropbear | 2526 | 0.00% | 0.00–0.00 | 0 | 0.71 | — | — | 0.2 / 0.2 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.19 | 0.13 | 0.3 / 0.0 | 0.23% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTW_XMIT_THREAD | 1607 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 9.4 / 0.1 | 0.00% | down_killable |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 8.29% | 0 | 0 | 8.1 / 92.2 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 4.93% | -20 | 0 | 169.9 / 0.0 |
| runner.py | 2527 | python | 2.53% | 0 | 0 | 0.6 / 25.4 |
| mjpg_streamer | 1534 | mjpg_streamer | 1.71% | 0 | 0 | 20.0 / 0.1 |
| gklib | 3745 | gklib | 1.52% | -5 | 0 | 115.1 / 19.6 |
| gklib | 901 | gklib | 1.34% | -5 | 0 | 107.0 / 22.7 |
| gklib | 921 | gklib | 1.29% | -5 | 0 | 110.9 / 20.2 |
| gklib | 920 | gklib | 1.29% | -5 | 0 | 135.6 / 2.0 |
| gklib | 908 | gklib | 1.15% | -5 | 0 | 410.0 / 3.1 |
| main.py (deployed) | 2273 | python | 1.06% | 10 | 0 | 32.5 / 13.5 |
| gklib | 923 | gklib | 1.01% | -5 | 0 | 74.7 / 18.1 |
| main.py (deployed) | 2299 | python | 0.97% | 10 | 0 | 2.5 / 12.0 |
| moonraker.py | 2276 | python | 0.83% | 0 | 0 | 3.2 / 7.6 |
| kworker/0:0-events | 2514 | kworker/0:0-events | 0.74% | 0 | 0 | 172.0 / 60.0 |
| gklib | 913 | gklib | 0.37% | -5 | 0 | 46.2 / 2.8 |
| moonraker.py | 1931 | python | 0.32% | 0 | 0 | 10.5 / 0.7 |
| gkapi | 934 | gkapi | 0.32% | 0 | 0 | 5.6 / 6.0 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.28% | 0 | 0 | 76.0 / 0.3 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.28% | 0 | 1 | 46.2 / 0.0 |
| mdns_responder.py | 1109 | python3 | 0.23% | 0 | 0 | 5.8 / 1.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.23% | 0 | 0 | 69.1 / 0.5 |
| gkapi | 924 | gkapi | 0.23% | 0 | 0 | 6.1 / 5.3 |
| gkapi | 927 | gkapi | 0.14% | 0 | 0 | 52.1 / 0.2 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.09% | 0 | 2 | 51.2 / 0.0 |
| init | 1 | init | 0.09% | 0 | 0 | 2.0 / 0.3 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.09% | 0 | 0 | 54.9 / 1.6 |
| vmcu | 275 | vmcu | 0.05% | 0 | 0 | 59.9 / 0.0 |
| moonraker.py | 2275 | python | 0.05% | 0 | 0 | 0.4 / 0.0 |
| main.py (deployed) | 2297 | python | 0.05% | 10 | 0 | 0.1 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.05% | 0 | 0 | 2.0 / 0.0 |
| dropbear | 797 | dropbear | 0.05% | 0 | 0 | 0.6 / 0.4 |
| dropbear | 2526 | dropbear | 0.05% | 0 | 0 | 0.2 / 0.2 |
| RTWHALXT | 1610 | RTWHALXT | 0.05% | 0 | 0 | 4.9 / 5.0 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.1 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 2694 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.00% | 0 | 0 | 0.8 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2300 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:0-events_unbound | 1379 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.00% | 0 | 0 | 0.1 / 0.0 |
| kworker/0:1-events | 1670 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:0H-mmc_complete | 4 | kworker/0:0H-mmc_complete | 0.00% | -20 | 0 | 1.0 / 0.5 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 922 | gklib | 0.00% | -5 | 0 | 5.6 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.3 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.00% | 0 | 0 | 9.4 / 0.1 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 538.63
- 57 GIC-0  86 Level     xhci-hcd:usb1 441.77
- 48 GIC-0  84 Level     dw-mci 438.87
- 33 GIC-0  60 Level     ttyS3 135.38
- 34 GIC-0  62 Level     ttyS5 5.57
- 47 GIC-0  80 Level     dw-mci 4.33

Softirqs events/s

- TASKLET 350.82
- HI 250.01
- RCU 70.53
- TIMER 66.53
- NET_RX 33.81
- BLOCK 0.48

## tail/service-fluidd-A — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 71.45 MiB (70.92–71.97). Observed established Moonraker connections [()].

user 23.88%, nice 6.52%, system 17.02%, idle 51.69%, iowait 0.00%, irq 0.00%, softirq 0.88%, steal 0.00%. System 2804.7 context switches/s and 1496.8 interrupts/s.
Stable PID CPU sum 39.97% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 11.08% | 11.08–11.08 | 0 | 30.16 | 26.27 | 24.84 | 21.9 / 112.7 | 0.00% |  |
| gklib | 901 | 8.44% | 8.44–8.44 | -5 | 11.71 | 11.23 | 11.20 | 986.2 / 62.2 | 0.00% |  |
| main.py (deployed) | 2273 | 7.70% | 7.70–7.70 | 10 | 26.34 | 21.49 | 19.10 | 94.4 / 62.7 | 0.05% |  |
| kworker/u3:0-uvcvideo | 1328 | 4.36% | 4.36–4.36 | -20 | 0.00 | — | — | 142.0 / 0.4 | 0.00% | worker_thread |
| runner.py | 2527 | 2.75% | 2.75–2.75 | 0 | 12.62 | 8.92 | 7.61 | 0.6 / 19.9 | 0.00% |  |
| mjpg_streamer | 1526 | 1.77% | 1.77–1.77 | 0 | 8.31 | 7.82 | 7.79 | 20.2 / 0.6 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 0.83% | 0.83–0.83 | -20 | 0.00 | — | — | 27.6 / 0.0 | 0.00% | worker_thread |
| gkapi | 924 | 0.78% | 0.78–0.78 | 0 | 10.11 | 10.10 | 10.10 | 63.6 / 15.8 | 0.00% |  |
| kworker/0:2-events_power_efficient | 1227 | 0.59% | 0.59–0.59 | 0 | 0.00 | — | — | 131.3 / 45.9 | 0.00% | worker_thread |
| kworker/u2:1-events_unbound | 2048 | 0.29% | 0.29–0.29 | 0 | 0.00 | — | — | 87.1 / 0.6 | 0.00% | worker_thread |
| rinkhals-web | 1369 | 0.25% | 0.25–0.25 | 0 | 6.01 | 6.00 | 6.00 | 8.0 / 6.6 | 0.00% |  |
| RTW_RECV_THREAD | 1608 | 0.25% | 0.25–0.25 | 0 | 0.00 | — | — | 37.9 / 0.0 | 0.00% | down_killable |
| kworker/u2:3-events_unbound | 1945 | 0.20% | 0.20–0.20 | 0 | 0.00 | — | — | 61.2 / 0.8 | 0.00% | worker_thread |
| mdns_responder.py | 1109 | 0.15% | 0.15–0.15 | 0 | 6.86 | 4.41 | 3.73 | 3.0 / 0.3 | 0.00% |  |
| ksoftirqd/0 | 7 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 49.1 / 0.0 | 0.00% | smpboot_thread_fn |
| RTW_CMD_THREAD | 1609 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 73.1 / 1.5 | 0.00% | down_killable |
| vmcu | 275 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 60.1 / 0.0 | 0.00% | msleep |
| mjpg_monitor.sh | 1219 | 0.05% | 0.05–0.05 | 0 | 0.81 | 0.23 | 0.16 | 0.8 / 0.0 | 1.67% |  |
| kworker/0:0-events | 2514 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 12.2 / 4.1 | 0.00% | worker_thread |
| irq/58-fts_ts | 57 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 7.3 / 0.0 | 0.00% | irq_thread |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.1 | 2.89% |  |
| dropbear | 797 | 0.05% | 0.05–0.05 | 0 | 0.73 | — | — | 0.4 / 0.5 | 3.68% |  |
| RTW_XMIT_THREAD | 1607 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 8.6 / 0.0 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.2 / 0.0 | 0.15% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 2694 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.70 | 0.64 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 0.68 | 0.22 | 0.17 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1379 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 1670 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-mmc_complete | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.8 / 0.4 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kcompactd0 | 11 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dropbear | 2526 | 0.00% | 0.00–0.00 | 0 | 0.71 | — | — | 0.2 / 0.1 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.18 | 0.13 | 0.0 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| RTWHALXT | 1610 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 3.4 / 3.6 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 9.96% | 0 | 0 | 7.4 / 104.3 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 4.41% | -20 | 0 | 142.0 / 0.4 |
| main.py (deployed) | 2273 | python | 4.02% | 10 | 0 | 59.6 / 31.3 |
| runner.py | 2527 | python | 2.75% | 0 | 0 | 0.6 / 19.9 |
| main.py (deployed) | 2297 | python | 2.01% | 10 | 0 | 28.6 / 15.8 |
| mjpg_streamer | 1534 | mjpg_streamer | 1.77% | 0 | 0 | 20.2 / 0.6 |
| gklib | 921 | gklib | 1.77% | -5 | 0 | 102.3 / 18.2 |
| gklib | 920 | gklib | 1.32% | -5 | 0 | 136.2 / 3.2 |
| gklib | 913 | gklib | 1.32% | -5 | 0 | 125.2 / 9.9 |
| gklib | 3745 | gklib | 1.32% | -5 | 0 | 113.9 / 13.8 |
| gklib | 908 | gklib | 1.23% | -5 | 0 | 385.0 / 3.0 |
| gklib | 901 | gklib | 1.13% | -5 | 0 | 111.8 / 9.1 |
| main.py (deployed) | 2299 | python | 1.03% | 10 | 0 | 3.8 / 11.0 |
| moonraker.py | 2276 | python | 0.83% | 0 | 0 | 3.0 / 7.8 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 0.83% | -20 | 0 | 27.6 / 0.0 |
| kworker/0:2-events_power_efficient | 1227 | kworker/0:2-events_power_efficient | 0.59% | 0 | 0 | 131.3 / 45.9 |
| gkapi | 924 | gkapi | 0.44% | 0 | 0 | 6.9 / 11.5 |
| moonraker.py | 1931 | python | 0.34% | 0 | 0 | 10.6 / 0.7 |
| main.py (deployed) | 2303 | python | 0.29% | 10 | 0 | 0.7 / 2.6 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.29% | 0 | 0 | 87.1 / 0.6 |
| rinkhals-web | 1399 | rinkhals-web | 0.25% | 0 | 0 | 0.1 / 6.6 |
| gkapi | 934 | gkapi | 0.25% | 0 | 0 | 5.2 / 4.1 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.25% | 0 | 1 | 37.9 / 0.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.20% | 0 | 0 | 61.2 / 0.8 |
| gklib | 923 | gklib | 0.20% | -5 | 0 | 6.3 / 4.9 |
| mdns_responder.py | 1109 | python3 | 0.15% | 0 | 0 | 3.0 / 0.3 |
| main.py (deployed) | 2300 | python | 0.15% | 10 | 0 | 1.7 / 2.1 |
| vmcu | 275 | vmcu | 0.10% | 0 | 0 | 60.1 / 0.0 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.10% | 0 | 2 | 49.1 / 0.0 |
| gklib | 922 | gklib | 0.10% | -5 | 0 | 5.5 / 0.0 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.10% | 0 | 0 | 73.1 / 1.5 |
| mjpg_monitor.sh | 1219 | exe | 0.05% | 0 | 0 | 0.8 / 0.0 |
| kworker/0:0-events | 2514 | kworker/0:0-events | 0.05% | 0 | 0 | 12.2 / 4.1 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.05% | 0 | 1 | 7.3 / 0.0 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.1 |
| gkapi | 927 | gkapi | 0.05% | 0 | 0 | 51.5 / 0.2 |
| dropbear | 797 | dropbear | 0.05% | 0 | 0 | 0.4 / 0.5 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.05% | 0 | 0 | 8.6 / 0.0 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.2 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 2694 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 0.4 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.00% | 0 | 0 | 7.4 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 0.9 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:0-events_unbound | 1379 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:1-events | 1670 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:0H-mmc_complete | 4 | kworker/0:0H-mmc_complete | 0.00% | -20 | 0 | 0.8 / 0.4 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.00% | 0 | 0 | 2.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dropbear | 2526 | dropbear | 0.00% | 0 | 0 | 0.2 / 0.1 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1610 | RTWHALXT | 0.00% | 0 | 0 | 3.4 / 3.6 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 517.64
- 57 GIC-0  86 Level     xhci-hcd:usb1 441.85
- 48 GIC-0  84 Level     dw-mci 397.55
- 33 GIC-0  60 Level     ttyS3 135.34
- 34 GIC-0  62 Level     ttyS5 5.57
- 31 GIC-0  53 Level     ff460000.i2c 3.67
- 58 rockchip_gpio_irq   1 Edge      fts_ts 3.67
- 47 GIC-0  80 Level     dw-mci 2.29

Softirqs events/s

- TASKLET 315.85
- HI 250.01
- RCU 69.93
- TIMER 65.41
- NET_RX 25.96
- BLOCK 0.38

## tail/service-fluidd-B — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 72.08 MiB (72.07–72.09). Observed established Moonraker connections [()].

user 27.49%, nice 10.56%, system 18.63%, idle 42.18%, iowait 0.00%, irq 0.00%, softirq 1.15%, steal 0.00%. System 2901.0 context switches/s and 1523.6 interrupts/s.
Stable PID CPU sum 43.60% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| main.py (deployed) | 2273 | 12.80% | 12.80–12.80 | 10 | 26.57 | 21.72 | 19.33 | 185.5 / 113.3 | 0.05% |  |
| moonraker.py | 1524 | 10.97% | 10.97–10.97 | 0 | 30.16 | 26.27 | 24.84 | 22.9 / 109.4 | 0.00% |  |
| gklib | 901 | 7.80% | 7.80–7.80 | -5 | 11.71 | 11.23 | 11.20 | 965.2 / 53.8 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 3.67% | 3.67–3.67 | -20 | 0.00 | — | — | 125.9 / 0.4 | 0.00% | worker_thread |
| runner.py | 2527 | 2.52% | 2.52–2.52 | 0 | 12.63 | 8.92 | 7.62 | 0.6 / 34.6 | 0.00% |  |
| mjpg_streamer | 1526 | 1.65% | 1.65–1.65 | 0 | 8.31 | 7.82 | 7.79 | 19.8 / 0.8 | 0.00% |  |
| kworker/u3:0-uvcvideo | 1328 | 1.28% | 1.28–1.28 | -20 | 0.00 | — | — | 43.8 / 0.2 | 0.00% | worker_thread |
| kworker/0:0-events | 2514 | 0.60% | 0.60–0.60 | 0 | 0.00 | — | — | 144.8 / 50.1 | 0.00% | worker_thread |
| gkapi | 924 | 0.50% | 0.50–0.50 | 0 | 10.11 | 10.10 | 10.10 | 48.1 / 8.1 | 0.00% |  |
| rinkhals-web | 1369 | 0.32% | 0.32–0.32 | 0 | 5.98 | 5.98 | 5.98 | 9.6 / 8.2 | 0.00% |  |
| mdns_responder.py | 1109 | 0.28% | 0.28–0.28 | 0 | 6.86 | 4.42 | 3.73 | 6.0 / 0.9 | 0.00% |  |
| kworker/u2:3-events_unbound | 1945 | 0.23% | 0.23–0.23 | 0 | 0.00 | — | — | 77.1 / 0.2 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1608 | 0.23% | 0.23–0.23 | 0 | 0.00 | — | — | 38.2 / 0.0 | 0.00% | down_killable |
| kworker/u2:1-events_unbound | 2048 | 0.18% | 0.18–0.18 | 0 | 0.00 | — | — | 66.4 / 0.1 | 0.00% | worker_thread |
| ksoftirqd/0 | 7 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 56.6 / 0.0 | 0.00% | smpboot_thread_fn |
| irq/58-fts_ts | 57 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 19.1 / 0.0 | 0.00% | irq_thread |
| RTW_CMD_THREAD | 1609 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 86.6 / 0.8 | 0.00% | down_killable |
| vmcu | 275 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 59.3 / 0.0 | 0.00% | msleep |
| udhcpc | 2330 | 0.05% | 0.05–0.05 | 0 | 0.69 | — | — | 0.3 / 0.0 | 0.14% |  |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.2 | 2.71% |  |
| dropbear | 2526 | 0.05% | 0.05–0.05 | 0 | 0.71 | — | — | 0.2 / 0.3 | 0.00% |  |
| RTW_XMIT_THREAD | 1607 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 8.2 / 0.0 | 0.00% | down_killable |
| RTWHALXT | 1610 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 2.4 / 2.8 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 2976 | 0.00% | 0.00–0.00 | 0 | 0.70 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mjpg_monitor.sh | 1219 | 0.00% | 0.00–0.00 | 0 | 0.81 | 0.22 | 0.16 | 0.8 / 0.0 | 1.51% |  |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.70 | 0.64 | 0.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 0.68 | 0.22 | 0.17 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1379 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:2-events_power_efficient | 1227 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 1670 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-mmc_complete | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.7 / 0.5 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kcompactd0 | 11 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.0 / 0.1 | 0.00% | kcompactd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dropbear | 797 | 0.00% | 0.00–0.00 | 0 | 0.73 | — | — | 0.3 / 0.7 | 2.20% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.19 | 0.13 | 0.0 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 9.82% | 0 | 0 | 7.8 / 100.6 |
| main.py (deployed) | 2273 | python | 7.43% | 10 | 0 | 103.3 / 64.9 |
| main.py (deployed) | 2297 | python | 4.04% | 10 | 0 | 76.2 / 34.7 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 3.67% | -20 | 0 | 125.9 / 0.4 |
| runner.py | 2527 | python | 2.52% | 0 | 0 | 0.6 / 34.6 |
| gklib | 901 | gklib | 1.84% | -5 | 0 | 103.6 / 17.0 |
| mjpg_streamer | 1534 | mjpg_streamer | 1.70% | 0 | 0 | 19.8 / 0.8 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 1.28% | -20 | 0 | 43.8 / 0.2 |
| gklib | 921 | gklib | 1.24% | -5 | 0 | 111.0 / 20.9 |
| gklib | 920 | gklib | 1.24% | -5 | 0 | 133.8 / 0.7 |
| gklib | 913 | gklib | 1.10% | -5 | 0 | 106.3 / 6.5 |
| gklib | 908 | gklib | 1.10% | -5 | 0 | 375.0 / 2.1 |
| main.py (deployed) | 2299 | python | 0.83% | 10 | 0 | 3.5 / 9.0 |
| moonraker.py | 2276 | python | 0.78% | 0 | 0 | 2.9 / 8.0 |
| gklib | 923 | gklib | 0.69% | -5 | 0 | 81.8 / 3.6 |
| kworker/0:0-events | 2514 | kworker/0:0-events | 0.60% | 0 | 0 | 144.8 / 50.1 |
| gklib | 3745 | gklib | 0.55% | -5 | 0 | 48.3 / 3.0 |
| main.py (deployed) | 2300 | python | 0.50% | 10 | 0 | 2.6 / 4.7 |
| rinkhals-web | 1373 | rinkhals-web | 0.28% | 0 | 0 | 0.2 / 8.2 |
| moonraker.py | 1931 | python | 0.28% | 0 | 0 | 10.9 / 0.7 |
| mdns_responder.py | 1109 | python3 | 0.28% | 0 | 0 | 6.0 / 0.9 |
| gkapi | 934 | gkapi | 0.28% | 0 | 0 | 5.3 / 6.1 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.23% | 0 | 0 | 77.1 / 0.2 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.23% | 0 | 1 | 38.2 / 0.0 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.18% | 0 | 0 | 66.4 / 0.1 |
| gkapi | 924 | gkapi | 0.18% | 0 | 0 | 4.7 / 1.9 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.09% | 0 | 2 | 56.6 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.09% | 0 | 1 | 19.1 / 0.0 |
| gkapi | 927 | gkapi | 0.09% | 0 | 0 | 38.1 / 0.1 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.09% | 0 | 0 | 86.6 / 0.8 |
| vmcu | 275 | vmcu | 0.05% | 0 | 0 | 59.3 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.05% | 0 | 0 | 0.3 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.05% | 0 | 0 | 8.9 / 0.0 |
| moonraker.py | 2275 | python | 0.05% | 0 | 0 | 1.3 / 0.0 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.2 |
| gklib | 922 | gklib | 0.05% | -5 | 0 | 5.4 / 0.0 |
| dropbear | 2526 | dropbear | 0.05% | 0 | 0 | 0.2 / 0.3 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.05% | 0 | 0 | 8.2 / 0.0 |
| RTWHALXT | 1610 | RTWHALXT | 0.05% | 0 | 0 | 2.4 / 2.8 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 2976 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.00% | 0 | 0 | 0.4 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.00% | 0 | 0 | 0.8 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:0-events_unbound | 1379 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:2-events_power_efficient | 1227 | kworker/0:2-events_power_efficient | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:1-events | 1670 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:0H-mmc_complete | 4 | kworker/0:0H-mmc_complete | 0.00% | -20 | 0 | 0.7 / 0.5 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.00% | 0 | 0 | 2.0 / 0.1 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dropbear | 797 | dropbear | 0.00% | 0 | 0 | 0.3 / 0.7 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 519.81
- 57 GIC-0  86 Level     xhci-hcd:usb1 441.36
- 48 GIC-0  84 Level     dw-mci 397.21
- 33 GIC-0  60 Level     ttyS3 135.18
- 31 GIC-0  53 Level     ff460000.i2c 9.53
- 58 rockchip_gpio_irq   1 Edge      fts_ts 9.53
- 34 GIC-0  62 Level     ttyS5 5.53
- 47 GIC-0  80 Level     dw-mci 5.19

Softirqs events/s

- TASKLET 330.57
- HI 249.98
- RCU 78.07
- TIMER 65.49
- NET_RX 30.63
- BLOCK 0.48

## tail/service-mainsail-A — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 72.07 MiB (71.95–72.20). Observed established Moonraker connections [('local',)].

user 26.20%, nice 3.45%, system 16.03%, idle 52.59%, iowait 0.00%, irq 0.00%, softirq 1.73%, steal 0.00%. System 2798.0 context switches/s and 1516.7 interrupts/s.
Stable PID CPU sum 36.56% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 11.69% | 11.69–11.69 | 0 | 30.16 | 26.27 | 24.84 | 22.0 / 123.6 | 0.00% |  |
| gklib | 901 | 7.99% | 7.99–7.99 | -5 | 12.06 | 11.58 | 11.55 | 953.3 / 36.5 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 5.23% | 5.23–5.23 | -20 | 0.00 | — | — | 169.5 / 0.1 | 0.00% | worker_thread |
| main.py (deployed) | 2273 | 3.90% | 3.90–3.90 | 10 | 26.67 | 21.82 | 19.42 | 59.0 / 38.1 | 0.00% |  |
| runner.py | 2527 | 2.71% | 2.71–2.71 | 0 | 12.63 | 8.93 | 7.62 | 0.6 / 19.6 | 0.00% |  |
| mjpg_streamer | 1526 | 1.78% | 1.78–1.78 | 0 | 8.31 | 7.82 | 7.79 | 19.8 / 0.1 | 0.00% |  |
| gkapi | 924 | 1.04% | 1.04–1.04 | 0 | 11.22 | 11.22 | 11.22 | 89.9 / 29.8 | 0.00% |  |
| kworker/0:0-events | 2514 | 0.64% | 0.64–0.64 | 0 | 0.00 | — | — | 142.5 / 50.6 | 0.00% | worker_thread |
| kworker/u2:3-events_unbound | 1945 | 0.30% | 0.30–0.30 | 0 | 0.00 | — | — | 91.0 / 0.6 | 0.00% | worker_thread |
| kworker/u2:1-events_unbound | 2048 | 0.20% | 0.20–0.20 | 0 | 0.00 | — | — | 53.0 / 0.0 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1608 | 0.20% | 0.20–0.20 | 0 | 0.00 | — | — | 38.2 / 0.0 | 0.00% | down_killable |
| mdns_responder.py | 1109 | 0.15% | 0.15–0.15 | 0 | 6.86 | 4.42 | 3.73 | 3.1 / 0.8 | 0.00% |  |
| vmcu | 275 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 59.7 / 0.0 | 0.00% | msleep |
| kworker/0:0H-mmc_complete | 4 | 0.10% | 0.10–0.10 | -20 | 0.00 | — | — | 13.0 / 5.7 | 0.00% | worker_thread |
| ksoftirqd/0 | 7 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 58.0 / 0.0 | 0.00% | smpboot_thread_fn |
| dropbear | 797 | 0.10% | 0.10–0.10 | 0 | 0.73 | — | — | 0.6 / 2.3 | 5.23% |  |
| RTW_CMD_THREAD | 1609 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 56.3 / 1.0 | 0.00% | down_killable |
| rinkhals-web | 1369 | 0.05% | 0.05–0.05 | 0 | 5.98 | 5.98 | 5.98 | 1.8 / 0.0 | 0.00% |  |
| mjpg_monitor.sh | 1219 | 0.05% | 0.05–0.05 | 0 | 0.81 | 0.23 | 0.16 | 0.8 / 0.1 | 1.68% |  |
| lighttpd | 1180 | 0.05% | 0.05–0.05 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.3 | 2.96% |  |
| RTW_XMIT_THREAD | 1607 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 9.6 / 0.1 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.3 / 0.1 | 0.15% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 2976 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.52 | 0.24 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u3:0-uvcvideo | 1328 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1379 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:2-events_power_efficient | 1227 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 1670 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kcompactd0 | 11 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.2 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dropbear | 2526 | 0.00% | 0.00–0.00 | 0 | 0.71 | — | — | 0.2 / 0.0 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.20 | 0.13 | 0.3 / 0.1 | 0.25% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| RTWHALXT | 1610 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 4.5 / 4.7 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 10.56% | 0 | 0 | 8.2 / 115.0 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 5.23% | -20 | 0 | 169.5 / 0.1 |
| runner.py | 2527 | python | 2.71% | 0 | 0 | 0.6 / 19.6 |
| main.py (deployed) | 2273 | python | 2.37% | 10 | 0 | 44.1 / 24.0 |
| mjpg_streamer | 1534 | mjpg_streamer | 1.78% | 0 | 0 | 19.8 / 0.1 |
| gklib | 901 | gklib | 1.63% | -5 | 0 | 44.6 / 16.5 |
| gklib | 923 | gklib | 1.48% | -5 | 0 | 127.4 / 8.1 |
| gklib | 920 | gklib | 1.28% | -5 | 0 | 134.6 / 1.5 |
| gklib | 913 | gklib | 1.23% | -5 | 0 | 132.5 / 7.6 |
| gklib | 908 | gklib | 1.13% | -5 | 0 | 358.1 / 1.5 |
| gklib | 3745 | gklib | 1.09% | -5 | 0 | 141.3 / 0.8 |
| main.py (deployed) | 2299 | python | 1.04% | 10 | 0 | 2.6 / 9.9 |
| moonraker.py | 2276 | python | 0.89% | 0 | 0 | 2.9 / 7.6 |
| gkapi | 924 | gkapi | 0.69% | 0 | 0 | 8.1 / 20.9 |
| kworker/0:0-events | 2514 | kworker/0:0-events | 0.64% | 0 | 0 | 142.5 / 50.6 |
| main.py (deployed) | 2297 | python | 0.49% | 10 | 0 | 12.0 / 3.9 |
| moonraker.py | 1931 | python | 0.35% | 0 | 0 | 10.4 / 1.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.35% | 0 | 0 | 91.0 / 0.6 |
| gkapi | 934 | gkapi | 0.30% | 0 | 0 | 4.1 / 8.6 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.20% | 0 | 1 | 38.2 / 0.0 |
| mdns_responder.py | 1109 | python3 | 0.15% | 0 | 0 | 3.1 / 0.8 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.15% | 0 | 0 | 53.0 / 0.0 |
| gklib | 921 | gklib | 0.15% | -5 | 0 | 9.4 / 0.4 |
| gkapi | 927 | gkapi | 0.15% | 0 | 0 | 77.6 / 0.3 |
| vmcu | 275 | vmcu | 0.10% | 0 | 0 | 59.7 / 0.0 |
| kworker/0:0H-mmc_complete | 4 | kworker/0:0H-mmc_complete | 0.10% | -20 | 0 | 13.0 / 5.7 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.10% | 0 | 2 | 58.0 / 0.0 |
| dropbear | 797 | dropbear | 0.10% | 0 | 0 | 0.6 / 2.3 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.10% | 0 | 0 | 56.3 / 1.0 |
| mjpg_monitor.sh | 1219 | exe | 0.05% | 0 | 0 | 0.8 / 0.1 |
| main.py (deployed) | 2300 | python | 0.05% | 10 | 0 | 0.1 / 0.4 |
| lighttpd | 1180 | lighttpd | 0.05% | 0 | 0 | 1.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.05% | 0 | 0 | 2.0 / 0.0 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.3 |
| gklib | 922 | gklib | 0.05% | -5 | 0 | 5.5 / 0.0 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.05% | 0 | 0 | 9.6 / 0.1 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.3 / 0.1 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 2976 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.00% | 0 | 0 | 0.2 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.00% | 0 | 0 | 1.5 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 0.4 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:0-events_unbound | 1379 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:2-events_power_efficient | 1227 | kworker/0:2-events_power_efficient | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:1-events | 1670 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 2.2 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dropbear | 2526 | dropbear | 0.00% | 0 | 0 | 0.2 / 0.0 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.3 / 0.1 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1610 | RTWHALXT | 0.00% | 0 | 0 | 4.5 / 4.7 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 513.58
- 57 GIC-0  86 Level     xhci-hcd:usb1 442.01
- 48 GIC-0  84 Level     dw-mci 399.29
- 33 GIC-0  60 Level     ttyS3 135.29
- 47 GIC-0  80 Level     dw-mci 18.90
- 34 GIC-0  62 Level     ttyS5 5.48
- 31 GIC-0  53 Level     ff460000.i2c 1.10
- 58 rockchip_gpio_irq   1 Edge      fts_ts 1.10

Softirqs events/s

- TASKLET 332.39
- HI 250.00
- RCU 72.57
- TIMER 65.81
- NET_RX 28.29
- BLOCK 5.71

## tail/service-mainsail-B — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 71.83 MiB (71.74–71.93). Observed established Moonraker connections [()].

user 26.64%, nice 1.76%, system 16.79%, idle 52.87%, iowait 0.00%, irq 0.00%, softirq 1.94%, steal 0.00%. System 2894.1 context switches/s and 1559.8 interrupts/s.
Stable PID CPU sum 32.38% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 10.04% | 10.04–10.04 | 0 | 30.16 | 26.27 | 24.84 | 22.0 / 123.6 | 0.00% |  |
| gklib | 901 | 7.86% | 7.86–7.86 | -5 | 12.06 | 11.58 | 11.55 | 993.1 / 68.0 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 4.07% | 4.07–4.07 | -20 | 0.00 | — | — | 139.6 / 0.0 | 0.00% | worker_thread |
| runner.py | 2527 | 2.54% | 2.54–2.54 | 0 | 12.63 | 8.93 | 7.62 | 0.6 / 26.3 | 0.00% |  |
| main.py (deployed) | 2273 | 2.04% | 2.04–2.04 | 10 | 26.59 | 21.73 | 19.34 | 35.7 / 23.1 | 0.00% |  |
| mjpg_streamer | 1526 | 1.67% | 1.67–1.67 | 0 | 8.31 | 7.82 | 7.79 | 19.9 / 0.4 | 0.00% |  |
| gkapi | 924 | 1.02% | 1.02–1.02 | 0 | 11.22 | 11.22 | 11.22 | 98.0 / 28.6 | 0.00% |  |
| kworker/u3:0-uvcvideo | 1328 | 0.79% | 0.79–0.79 | -20 | 0.00 | — | — | 26.9 / 0.0 | 0.00% | worker_thread |
| rinkhals-web | 1369 | 0.46% | 0.46–0.46 | 0 | 6.05 | 6.05 | 6.05 | 58.8 / 36.7 | 0.00% |  |
| kworker/0:2-events | 1227 | 0.37% | 0.37–0.37 | 0 | 0.00 | — | — | 89.6 / 32.0 | 0.00% | worker_thread |
| kworker/u2:3-events_unbound | 1945 | 0.23% | 0.23–0.23 | 0 | 0.00 | — | — | 81.9 / 0.5 | 0.00% | worker_thread |
| kworker/0:0-events_power_efficient | 2514 | 0.23% | 0.23–0.23 | 0 | 0.00 | — | — | 54.0 / 18.1 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1608 | 0.23% | 0.23–0.23 | 0 | 0.00 | — | — | 38.9 / 0.0 | 0.00% | down_killable |
| kworker/u2:1-events_unbound | 2048 | 0.19% | 0.19–0.19 | 0 | 0.00 | — | — | 62.0 / 0.5 | 0.00% | worker_thread |
| mdns_responder.py | 1109 | 0.14% | 0.14–0.14 | 0 | 6.86 | 4.42 | 3.73 | 3.6 / 0.2 | 0.00% |  |
| RTW_CMD_THREAD | 1609 | 0.14% | 0.14–0.14 | 0 | 0.00 | — | — | 64.0 / 1.6 | 0.00% | down_killable |
| ksoftirqd/0 | 7 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 61.3 / 0.0 | 0.00% | smpboot_thread_fn |
| vmcu | 275 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 60.0 / 0.0 | 0.00% | msleep |
| mjpg_monitor.sh | 1219 | 0.05% | 0.05–0.05 | 0 | 0.81 | 0.22 | 0.16 | 0.7 / 0.1 | 1.53% |  |
| kcompactd0 | 11 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 2.0 / 0.2 | 0.00% | kcompactd |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.1 | 2.73% |  |
| dropbear | 797 | 0.05% | 0.05–0.05 | 0 | 0.73 | — | — | 0.4 / 0.5 | 3.65% |  |
| RTW_XMIT_THREAD | 1607 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 11.9 / 0.0 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.1 / 0.0 | 0.00% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 3265 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.51 | 0.24 | 0.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1379 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 1670 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-kblockd | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.2 / 0.1 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.1 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dropbear | 2526 | 0.00% | 0.00–0.00 | 0 | 0.71 | — | — | 0.2 / 0.7 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.19 | 0.13 | 0.3 / 0.0 | 0.19% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| RTWHALXT | 1610 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 3.7 / 4.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 8.93% | 0 | 0 | 8.5 / 110.0 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 4.07% | -20 | 0 | 139.6 / 0.0 |
| runner.py | 2527 | python | 2.54% | 0 | 0 | 0.6 / 26.3 |
| mjpg_streamer | 1534 | mjpg_streamer | 1.67% | 0 | 0 | 19.9 / 0.4 |
| gklib | 901 | gklib | 1.53% | -5 | 0 | 113.2 / 16.6 |
| gklib | 913 | gklib | 1.39% | -5 | 0 | 117.1 / 14.2 |
| gklib | 3745 | gklib | 1.39% | -5 | 0 | 106.0 / 20.5 |
| gklib | 920 | gklib | 1.25% | -5 | 0 | 135.7 / 2.7 |
| main.py (deployed) | 2273 | python | 1.20% | 10 | 0 | 32.5 / 11.8 |
| gklib | 923 | gklib | 1.06% | -5 | 0 | 117.0 / 12.5 |
| gklib | 908 | gklib | 1.06% | -5 | 0 | 393.9 / 1.5 |
| moonraker.py | 2276 | python | 0.83% | 0 | 0 | 3.0 / 12.6 |
| main.py (deployed) | 2299 | python | 0.83% | 10 | 0 | 3.1 / 11.4 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 0.79% | -20 | 0 | 26.9 / 0.0 |
| gkapi | 924 | gkapi | 0.56% | 0 | 0 | 7.9 / 15.7 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.37% | 0 | 0 | 89.6 / 32.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.32% | 0 | 0 | 0.0 / 36.5 |
| gkapi | 934 | gkapi | 0.32% | 0 | 0 | 5.6 / 12.5 |
| moonraker.py | 1931 | python | 0.28% | 0 | 0 | 10.4 / 0.9 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.23% | 0 | 0 | 81.9 / 0.5 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.23% | 0 | 0 | 62.0 / 0.5 |
| kworker/0:0-events_power_efficient | 2514 | kworker/0:0-events_power_efficient | 0.23% | 0 | 0 | 54.0 / 18.1 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.23% | 0 | 1 | 38.9 / 0.0 |
| gkapi | 927 | gkapi | 0.19% | 0 | 0 | 84.5 / 0.4 |
| mdns_responder.py | 1109 | python3 | 0.14% | 0 | 0 | 3.6 / 0.2 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.14% | 0 | 0 | 64.0 / 1.6 |
| rinkhals-web | 1372 | rinkhals-web | 0.09% | 0 | 0 | 53.0 / 0.2 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.09% | 0 | 2 | 61.3 / 0.0 |
| vmcu | 275 | vmcu | 0.05% | 0 | 0 | 60.0 / 0.0 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.1 |
| gklib | 922 | gklib | 0.05% | -5 | 0 | 5.7 / 0.0 |
| gklib | 921 | gklib | 0.05% | -5 | 0 | 4.7 / 0.0 |
| dropbear | 797 | dropbear | 0.05% | 0 | 0 | 0.4 / 0.5 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.05% | 0 | 0 | 11.9 / 0.0 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.1 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 3265 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 4.7 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 1.0 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.00% | 0 | 0 | 0.7 / 0.1 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2300 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2297 | python | 0.00% | 10 | 0 | 0.1 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:0-events_unbound | 1379 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:1-events | 1670 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:0H-kblockd | 4 | kworker/0:0H-kblockd | 0.00% | -20 | 0 | 0.2 / 0.1 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.00% | 0 | 0 | 2.0 / 0.2 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 0.1 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dropbear | 2526 | dropbear | 0.00% | 0 | 0 | 0.2 / 0.7 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.3 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1610 | RTWHALXT | 0.00% | 0 | 0 | 3.7 / 4.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 578.62
- 57 GIC-0  86 Level     xhci-hcd:usb1 442.72
- 48 GIC-0  84 Level     dw-mci 396.14
- 33 GIC-0  60 Level     ttyS3 135.33
- 34 GIC-0  62 Level     ttyS5 5.52
- 47 GIC-0  80 Level     dw-mci 1.48

Softirqs events/s

- TASKLET 320.72
- HI 250.00
- RCU 78.10
- TIMER 66.10
- NET_RX 27.71
- BLOCK 0.10

## tail/service-mdns-A — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 70.72 MiB (70.45–71.00). Observed established Moonraker connections [('local',), ('local', 'local')].

user 25.11%, nice 5.84%, system 12.43%, idle 55.07%, iowait 0.15%, irq 0.00%, softirq 1.40%, steal 0.00%. System 2825.7 context switches/s and 1609.9 interrupts/s.
Stable PID CPU sum 37.09% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 12.38% | 12.38–12.38 | 0 | 30.15 | 26.26 | 24.83 | 22.8 / 132.5 | 0.15% |  |
| gklib | 901 | 8.39% | 8.39–8.39 | -5 | 13.38 | 12.90 | 12.87 | 990.1 / 60.4 | 0.00% |  |
| main.py (deployed) | 2273 | 6.19% | 6.19–6.19 | 10 | 28.09 | 23.24 | 20.84 | 80.5 / 52.4 | 0.10% |  |
| runner.py | 2527 | 2.85% | 2.85–2.85 | 0 | 12.63 | 8.93 | 7.62 | 0.6 / 18.3 | 0.00% |  |
| kworker/u3:0-uvcvideo | 1328 | 2.15% | 2.15–2.15 | -20 | 0.00 | — | — | 91.3 / 0.2 | 0.00% | worker_thread |
| gkapi | 924 | 1.25% | 1.25–1.25 | 0 | 10.90 | 10.90 | 10.89 | 91.4 / 25.2 | 0.00% |  |
| mjpg_streamer | 1526 | 0.75% | 0.75–0.75 | 0 | 8.31 | 7.82 | 7.79 | 12.2 / 0.2 | 0.00% |  |
| kworker/0:2-events | 1227 | 0.75% | 0.75–0.75 | 0 | 0.00 | — | — | 156.8 / 55.0 | 0.00% | worker_thread |
| rinkhals-web | 1369 | 0.35% | 0.35–0.35 | 0 | 5.94 | 5.94 | 5.94 | 11.1 / 8.6 | 0.00% |  |
| mdns_responder.py | 1109 | 0.30% | 0.30–0.30 | 0 | 6.86 | 4.42 | 3.73 | 6.4 / 0.6 | 0.00% |  |
| kworker/u2:1-events_unbound | 2048 | 0.30% | 0.30–0.30 | 0 | 0.00 | — | — | 76.9 / 0.3 | 0.00% | worker_thread |
| kworker/u2:3-events_unbound | 1945 | 0.25% | 0.25–0.25 | 0 | 0.00 | — | — | 69.4 / 1.1 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1608 | 0.25% | 0.25–0.25 | 0 | 0.00 | — | — | 42.0 / 0.0 | 0.00% | down_killable |
| kworker/u3:2-uvcvideo | 2649 | 0.15% | 0.15–0.15 | -20 | 0.00 | — | — | 8.6 / 0.1 | 0.00% | worker_thread |
| ksoftirqd/0 | 7 | 0.15% | 0.15–0.15 | 0 | 0.00 | — | — | 63.0 / 0.0 | 0.00% | smpboot_thread_fn |
| vmcu | 275 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 60.0 / 0.0 | 0.00% | msleep |
| dropbear | 797 | 0.10% | 0.10–0.10 | 0 | 0.73 | — | — | 0.4 / 0.6 | 3.74% |  |
| RTW_CMD_THREAD | 1609 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 65.1 / 1.0 | 0.00% | down_killable |
| kworker/0:0H-kblockd | 4 | 0.05% | 0.05–0.05 | -20 | 0.00 | — | — | 16.9 / 8.1 | 0.00% | worker_thread |
| kswapd0 | 47 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 0.3 / 0.4 | 0.00% | kswapd |
| kcompactd0 | 11 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 2.1 / 0.0 | 0.00% | kcompactd |
| irq/58-fts_ts | 57 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 8.3 / 0.0 | 0.00% | irq_thread |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.1 | 3.00% |  |
| dropbear | 2526 | 0.05% | 0.05–0.05 | 0 | 0.71 | — | — | 0.2 / 0.2 | 0.00% |  |
| RTWHALXT | 1610 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 3.4 / 3.6 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.1 / 0.0 | 0.20% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 3265 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mjpg_monitor.sh | 1219 | 0.00% | 0.00–0.00 | 0 | 0.81 | 0.23 | 0.16 | 0.8 / 0.0 | 1.75% |  |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.52 | 0.24 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:0-events_unbound | 1379 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 1670 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0-events_power_efficient | 2514 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.20 | 0.13 | 0.0 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTW_XMIT_THREAD | 1607 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 7.4 / 0.0 | 0.00% | down_killable |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 11.13% | 0 | 0 | 8.1 / 125.1 |
| main.py (deployed) | 2273 | python | 3.10% | 10 | 0 | 54.3 / 26.8 |
| runner.py | 2527 | python | 2.85% | 0 | 0 | 0.6 / 18.3 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 2.15% | -20 | 0 | 91.3 / 0.2 |
| main.py (deployed) | 2297 | python | 1.80% | 10 | 0 | 21.6 / 11.8 |
| gklib | 923 | gklib | 1.55% | -5 | 0 | 100.6 / 14.3 |
| gklib | 913 | gklib | 1.50% | -5 | 0 | 104.7 / 19.9 |
| gklib | 920 | gklib | 1.30% | -5 | 0 | 135.8 / 0.9 |
| gklib | 3745 | gklib | 1.30% | -5 | 0 | 144.9 / 10.1 |
| gklib | 908 | gklib | 1.25% | -5 | 0 | 390.4 / 2.9 |
| gklib | 921 | gklib | 1.15% | -5 | 0 | 90.3 / 4.9 |
| main.py (deployed) | 2299 | python | 1.05% | 10 | 0 | 3.1 / 11.8 |
| moonraker.py | 2276 | python | 0.85% | 0 | 0 | 3.0 / 7.1 |
| mjpg_streamer | 1534 | mjpg_streamer | 0.75% | 0 | 0 | 12.2 / 0.2 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.75% | 0 | 0 | 156.8 / 55.0 |
| gkapi | 924 | gkapi | 0.75% | 0 | 0 | 8.9 / 19.7 |
| gklib | 901 | gklib | 0.40% | -5 | 0 | 17.8 / 7.4 |
| moonraker.py | 1931 | python | 0.35% | 0 | 0 | 10.6 / 0.3 |
| rinkhals-web | 1373 | rinkhals-web | 0.30% | 0 | 0 | 0.4 / 8.6 |
| mdns_responder.py | 1109 | python3 | 0.30% | 0 | 0 | 6.4 / 0.6 |
| main.py (deployed) | 2300 | python | 0.25% | 10 | 0 | 1.5 / 2.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.25% | 0 | 0 | 69.4 / 1.1 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.25% | 0 | 0 | 76.9 / 0.3 |
| gkapi | 934 | gkapi | 0.25% | 0 | 0 | 3.2 / 5.2 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.25% | 0 | 1 | 42.0 / 0.0 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 0.15% | -20 | 0 | 8.6 / 0.1 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.15% | 0 | 2 | 63.0 / 0.0 |
| gkapi | 927 | gkapi | 0.15% | 0 | 0 | 79.2 / 0.3 |
| vmcu | 275 | vmcu | 0.10% | 0 | 0 | 60.0 / 0.0 |
| dropbear | 797 | dropbear | 0.10% | 0 | 0 | 0.4 / 0.6 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.10% | 0 | 0 | 65.1 / 1.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.05% | 0 | 0 | 0.5 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.05% | 0 | 0 | 9.8 / 0.0 |
| kworker/0:0H-kblockd | 4 | kworker/0:0H-kblockd | 0.05% | -20 | 0 | 16.9 / 8.1 |
| kswapd0 | 47 | kswapd0 | 0.05% | 0 | 0 | 0.3 / 0.4 |
| kcompactd0 | 11 | kcompactd0 | 0.05% | 0 | 0 | 2.1 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.05% | 0 | 1 | 8.3 / 0.0 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.1 |
| gklib | 922 | gklib | 0.05% | -5 | 0 | 5.6 / 0.0 |
| dropbear | 2526 | dropbear | 0.05% | 0 | 0 | 0.2 / 0.2 |
| RTWHALXT | 1610 | RTWHALXT | 0.05% | 0 | 0 | 3.4 / 3.6 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.1 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 3265 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.3 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 1.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.00% | 0 | 0 | 0.8 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:0-events_unbound | 1379 | kworker/u2:0-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:1-events | 1670 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:0-events_power_efficient | 2514 | kworker/0:0-events_power_efficient | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.00% | 0 | 0 | 7.4 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 533.45
- 57 GIC-0  86 Level     xhci-hcd:usb1 479.37
- 48 GIC-0  84 Level     dw-mci 420.91
- 33 GIC-0  60 Level     ttyS3 135.32
- 47 GIC-0  80 Level     dw-mci 27.02
- 34 GIC-0  62 Level     ttyS5 5.62
- 31 GIC-0  53 Level     ff460000.i2c 4.15
- 58 rockchip_gpio_irq   1 Edge      fts_ts 4.15

Softirqs events/s

- TASKLET 362.64
- HI 250.00
- RCU 75.33
- TIMER 65.70
- NET_RX 31.54
- BLOCK 8.10

## tail/service-mdns-B — 21.1 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 70.27 MiB (70.17–70.38). Observed established Moonraker connections [()].

user 26.06%, nice 2.13%, system 12.49%, idle 58.70%, iowait 0.00%, irq 0.00%, softirq 0.61%, steal 0.00%. System 2665.1 context switches/s and 1590.9 interrupts/s.
Stable PID CPU sum 28.90% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 10.93% | 10.93–10.93 | 0 | 30.17 | 26.28 | 24.85 | 22.4 / 111.8 | 0.00% |  |
| gklib | 901 | 7.95% | 7.95–7.95 | -5 | 13.38 | 12.90 | 12.87 | 967.0 / 53.6 | 0.00% |  |
| runner.py | 2527 | 2.55% | 2.55–2.55 | 0 | 12.63 | 8.93 | 7.62 | 0.6 / 20.5 | 0.00% |  |
| main.py (deployed) | 2273 | 2.13% | 2.13–2.13 | 10 | 28.11 | 23.25 | 20.86 | 35.3 / 20.2 | 0.05% |  |
| kworker/u3:0-uvcvideo | 1328 | 1.56% | 1.56–1.56 | -20 | 0.00 | — | — | 80.0 / 0.0 | 0.00% | worker_thread |
| gkapi | 924 | 1.14% | 1.14–1.14 | 0 | 10.90 | 10.90 | 10.89 | 92.9 / 22.3 | 0.00% |  |
| kworker/0:2-events | 1227 | 0.71% | 0.71–0.71 | 0 | 0.00 | — | — | 174.1 / 55.9 | 0.00% | worker_thread |
| mjpg_streamer | 1526 | 0.52% | 0.52–0.52 | 0 | 8.31 | 7.82 | 7.79 | 10.0 / 0.0 | 0.00% |  |
| kworker/u2:1-events_unbound | 2048 | 0.28% | 0.28–0.28 | 0 | 0.00 | — | — | 79.3 / 0.6 | 0.00% | worker_thread |
| rinkhals-web | 1369 | 0.24% | 0.24–0.24 | 0 | 6.06 | 6.06 | 6.06 | 4.5 / 4.8 | 0.00% |  |
| RTW_RECV_THREAD | 1608 | 0.24% | 0.24–0.24 | 0 | 0.00 | — | — | 45.4 / 0.0 | 0.00% | down_killable |
| kworker/u2:3-events_unbound | 1945 | 0.14% | 0.14–0.14 | 0 | 0.00 | — | — | 48.3 / 0.0 | 0.00% | worker_thread |
| RTW_CMD_THREAD | 1609 | 0.14% | 0.14–0.14 | 0 | 0.00 | — | — | 75.0 / 1.0 | 0.00% | down_killable |
| ksoftirqd/0 | 7 | 0.09% | 0.09–0.09 | 0 | 0.00 | — | — | 47.8 / 0.0 | 0.00% | smpboot_thread_fn |
| vmcu | 275 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 60.0 / 0.0 | 0.00% | msleep |
| mjpg_monitor.sh | 1219 | 0.05% | 0.05–0.05 | 0 | 0.81 | 0.22 | 0.16 | 0.8 / 0.0 | 1.56% |  |
| kworker/0:0H-kblockd | 4 | 0.05% | 0.05–0.05 | -20 | 0.00 | — | — | 1.1 / 0.6 | 0.00% | worker_thread |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.3 | 2.74% |  |
| dropbear | 797 | 0.05% | 0.05–0.05 | 0 | 0.73 | — | — | 0.4 / 0.9 | 3.69% |  |
| RTW_XMIT_THREAD | 1607 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 9.3 / 0.0 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.2 / 0.0 | 0.09% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 3542 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mdns_responder.py | 1109 | 0.00% | 0.00–0.00 | 0 | 6.86 | 4.42 | 3.73 | 0.0 / 0.0 | 0.00% |  |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.51 | 0.24 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0-events_power_efficient | 2514 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.1 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.1 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kcompactd0 | 11 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dropbear | 2526 | 0.00% | 0.00–0.00 | 0 | 0.71 | — | — | 0.2 / 0.2 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.19 | 0.13 | 0.0 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| RTWHALXT | 1610 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 3.6 / 3.8 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 9.70% | 0 | 0 | 8.4 / 104.0 |
| runner.py | 2527 | python | 2.55% | 0 | 0 | 0.6 / 20.5 |
| gklib | 923 | gklib | 1.61% | -5 | 0 | 114.2 / 20.2 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 1.56% | -20 | 0 | 80.0 / 0.0 |
| gklib | 901 | gklib | 1.47% | -5 | 0 | 81.2 / 13.8 |
| gklib | 920 | gklib | 1.28% | -5 | 0 | 135.7 / 0.6 |
| gklib | 3745 | gklib | 1.23% | -5 | 0 | 109.6 / 11.0 |
| main.py (deployed) | 2273 | python | 1.09% | 10 | 0 | 32.5 / 10.4 |
| gklib | 921 | gklib | 1.09% | -5 | 0 | 144.7 / 6.4 |
| gklib | 908 | gklib | 1.09% | -5 | 0 | 371.5 / 1.7 |
| main.py (deployed) | 2299 | python | 0.99% | 10 | 0 | 2.8 / 9.7 |
| moonraker.py | 2276 | python | 0.80% | 0 | 0 | 3.2 / 6.8 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.71% | 0 | 0 | 174.1 / 55.9 |
| gkapi | 924 | gkapi | 0.61% | 0 | 0 | 8.0 / 13.9 |
| mjpg_streamer | 1534 | mjpg_streamer | 0.52% | 0 | 0 | 10.0 / 0.0 |
| moonraker.py | 1931 | python | 0.33% | 0 | 0 | 10.4 / 1.0 |
| gkapi | 934 | gkapi | 0.33% | 0 | 0 | 4.4 / 8.3 |
| rinkhals-web | 1399 | rinkhals-web | 0.24% | 0 | 0 | 0.4 / 4.8 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.24% | 0 | 0 | 79.3 / 0.6 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.24% | 0 | 1 | 45.4 / 0.0 |
| gkapi | 927 | gkapi | 0.19% | 0 | 0 | 80.5 / 0.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.14% | 0 | 0 | 48.3 / 0.0 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.14% | 0 | 0 | 75.0 / 1.0 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.09% | 0 | 2 | 47.8 / 0.0 |
| gklib | 922 | gklib | 0.09% | -5 | 0 | 5.6 / 0.0 |
| vmcu | 275 | vmcu | 0.05% | 0 | 0 | 60.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.05% | 0 | 0 | 0.8 / 0.0 |
| kworker/0:0H-kblockd | 4 | kworker/0:0H-kblockd | 0.05% | -20 | 0 | 1.1 / 0.6 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.3 |
| gklib | 913 | gklib | 0.05% | -5 | 0 | 4.6 / 0.0 |
| dropbear | 797 | dropbear | 0.05% | 0 | 0 | 0.4 / 0.9 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.05% | 0 | 0 | 9.3 / 0.0 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.2 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 3542 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 0.1 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.00% | 0 | 0 | 3.9 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 0.4 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mdns_responder.py | 1109 | python3 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2300 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2297 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:0-events_power_efficient | 2514 | kworker/0:0-events_power_efficient | 0.00% | 0 | 0 | 0.1 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.1 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.00% | 0 | 0 | 2.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dropbear | 2526 | dropbear | 0.00% | 0 | 0 | 0.2 / 0.2 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1610 | RTWHALXT | 0.00% | 0 | 0 | 3.6 / 3.8 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 505.59
- 57 GIC-0  86 Level     xhci-hcd:usb1 481.80
- 48 GIC-0  84 Level     dw-mci 457.97
- 33 GIC-0  60 Level     ttyS3 135.39
- 34 GIC-0  62 Level     ttyS5 5.55
- 47 GIC-0  80 Level     dw-mci 3.99

Softirqs events/s

- TASKLET 366.58
- HI 249.99
- RCU 66.51
- TIMER 66.27
- NET_RX 33.47
- BLOCK 0.57

## tail/service-gkapi-A — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 70.23 MiB (70.20–70.25). Observed established Moonraker connections [()].

user 24.93%, nice 2.24%, system 10.00%, idle 61.49%, iowait 0.00%, irq 0.00%, softirq 1.34%, steal 0.00%. System 2572.1 context switches/s and 1523.3 interrupts/s.
Stable PID CPU sum 28.71% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 11.14% | 11.14–11.14 | 0 | 30.17 | 26.28 | 24.85 | 21.4 / 111.7 | 0.00% |  |
| gklib | 901 | 8.06% | 8.06–8.06 | -5 | 13.38 | 12.90 | 12.87 | 958.5 / 38.6 | 0.00% |  |
| runner.py | 2527 | 2.74% | 2.74–2.74 | 0 | 12.63 | 8.93 | 7.62 | 0.6 / 16.5 | 0.00% |  |
| main.py (deployed) | 2273 | 1.99% | 1.99–1.99 | 10 | 28.11 | 23.25 | 20.86 | 34.7 / 18.0 | 0.00% |  |
| kworker/u3:0-uvcvideo | 1328 | 1.19% | 1.19–1.19 | -20 | 0.00 | — | — | 79.9 / 0.0 | 0.00% | worker_thread |
| gkapi | 924 | 1.04% | 1.04–1.04 | 0 | 10.94 | 10.94 | 10.94 | 85.7 / 25.0 | 0.00% |  |
| mjpg_streamer | 1526 | 0.40% | 0.40–0.40 | 0 | 8.31 | 7.82 | 7.79 | 10.0 / 0.1 | 0.00% |  |
| kworker/0:1-events_power_efficient | 3636 | 0.40% | 0.40–0.40 | 0 | 0.00 | — | — | 80.5 / 28.8 | 0.00% | worker_thread |
| kworker/0:2-events | 1227 | 0.30% | 0.30–0.30 | 0 | 0.00 | — | — | 67.4 / 21.4 | 0.00% | worker_thread |
| kworker/u2:1-events_unbound | 2048 | 0.25% | 0.25–0.25 | 0 | 0.00 | — | — | 77.2 / 0.0 | 0.00% | worker_thread |
| RTW_RECV_THREAD | 1608 | 0.25% | 0.25–0.25 | 0 | 0.00 | — | — | 39.3 / 0.0 | 0.00% | down_killable |
| mdns_responder.py | 1109 | 0.20% | 0.20–0.20 | 0 | 6.86 | 4.42 | 3.73 | 4.8 / 0.1 | 0.00% |  |
| kworker/u2:0-events_unbound | 3657 | 0.20% | 0.20–0.20 | 0 | 0.00 | — | — | 66.9 / 0.0 | 0.00% | worker_thread |
| vmcu | 275 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 59.8 / 0.0 | 0.00% | msleep |
| ksoftirqd/0 | 7 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 46.5 / 0.0 | 0.00% | smpboot_thread_fn |
| RTW_CMD_THREAD | 1609 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 57.5 / 0.5 | 0.00% | down_killable |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.1 | 2.94% |  |
| dropbear | 797 | 0.05% | 0.05–0.05 | 0 | 0.73 | — | — | 0.6 / 0.5 | 5.27% |  |
| dropbear | 2526 | 0.05% | 0.05–0.05 | 0 | 0.71 | — | — | 0.2 / 0.0 | 0.00% |  |
| RTW_XMIT_THREAD | 1607 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 13.6 / 0.1 | 0.00% | down_killable |
| RTWHALXT | 1610 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 4.7 / 4.9 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.3 / 0.0 | 0.20% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 3542 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rinkhals-web | 1369 | 0.00% | 0.00–0.00 | 0 | 6.06 | 6.06 | 6.06 | 0.6 / 0.0 | 0.00% |  |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mjpg_monitor.sh | 1219 | 0.00% | 0.00–0.00 | 0 | 0.81 | 0.23 | 0.16 | 0.8 / 0.0 | 1.69% |  |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.52 | 0.24 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:3-events_unbound | 1945 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-kblockd | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 1.1 / 0.4 | 0.00% | worker_thread |
| kworker/0:0-events_power_efficient | 2514 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kcompactd0 | 11 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.20 | 0.13 | 0.3 / 0.0 | 0.25% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 10.00% | 0 | 0 | 7.8 / 102.7 |
| runner.py | 2527 | python | 2.69% | 0 | 0 | 0.6 / 16.5 |
| gklib | 901 | gklib | 1.44% | -5 | 0 | 128.9 / 8.3 |
| gklib | 921 | gklib | 1.34% | -5 | 0 | 96.2 / 16.1 |
| gklib | 920 | gklib | 1.24% | -5 | 0 | 134.9 / 0.1 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 1.19% | -20 | 0 | 79.9 / 0.0 |
| gklib | 908 | gklib | 1.14% | -5 | 0 | 362.7 / 1.5 |
| gklib | 3745 | gklib | 1.14% | -5 | 0 | 128.6 / 2.9 |
| main.py (deployed) | 2273 | python | 1.09% | 10 | 0 | 32.2 / 10.0 |
| gklib | 923 | gklib | 0.90% | -5 | 0 | 53.3 / 5.7 |
| moonraker.py | 2276 | python | 0.85% | 0 | 0 | 3.2 / 8.5 |
| main.py (deployed) | 2299 | python | 0.80% | 10 | 0 | 2.4 / 8.0 |
| gklib | 913 | gklib | 0.75% | -5 | 0 | 48.4 / 3.9 |
| gkapi | 924 | gkapi | 0.60% | 0 | 0 | 6.3 / 16.1 |
| kworker/0:1-events_power_efficient | 3636 | kworker/0:1-events_power_efficient | 0.40% | 0 | 0 | 80.5 / 28.8 |
| moonraker.py | 1931 | python | 0.35% | 0 | 0 | 10.5 / 0.6 |
| mjpg_streamer | 1534 | mjpg_streamer | 0.35% | 0 | 0 | 10.0 / 0.1 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.30% | 0 | 0 | 67.4 / 21.4 |
| gkapi | 934 | gkapi | 0.30% | 0 | 0 | 4.1 / 8.9 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.25% | 0 | 0 | 77.2 / 0.0 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.25% | 0 | 1 | 39.3 / 0.0 |
| mdns_responder.py | 1109 | python3 | 0.20% | 0 | 0 | 4.8 / 0.1 |
| kworker/u2:0-events_unbound | 3657 | kworker/u2:0-events_unbound | 0.20% | 0 | 0 | 66.9 / 0.0 |
| gkapi | 927 | gkapi | 0.15% | 0 | 0 | 75.2 / 0.0 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.10% | 0 | 2 | 46.5 / 0.0 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.10% | 0 | 0 | 57.5 / 0.5 |
| vmcu | 275 | vmcu | 0.05% | 0 | 0 | 59.8 / 0.0 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.1 |
| gklib | 922 | gklib | 0.05% | -5 | 0 | 5.5 / 0.0 |
| dropbear | 797 | dropbear | 0.05% | 0 | 0 | 0.6 / 0.5 |
| dropbear | 2526 | dropbear | 0.05% | 0 | 0 | 0.2 / 0.0 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.05% | 0 | 0 | 13.6 / 0.1 |
| RTWHALXT | 1610 | RTWHALXT | 0.05% | 0 | 0 | 4.7 / 4.9 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.3 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 3542 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.00% | 0 | 0 | 0.2 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1372 | rinkhals-web | 0.00% | 0 | 0 | 0.4 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.00% | 0 | 0 | 0.8 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2300 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2297 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:0H-kblockd | 4 | kworker/0:0H-kblockd | 0.00% | -20 | 0 | 1.1 / 0.4 |
| kworker/0:0-events_power_efficient | 2514 | kworker/0:0-events_power_efficient | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.00% | 0 | 0 | 2.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.3 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 57 GIC-0  86 Level     xhci-hcd:usb1 497.95
- 17 GIC-0  29 Level     arch_timer 484.66
- 48 GIC-0  84 Level     dw-mci 398.47
- 33 GIC-0  60 Level     ttyS3 135.33
- 34 GIC-0  62 Level     ttyS5 5.52
- 47 GIC-0  80 Level     dw-mci 1.19

Softirqs events/s

- TASKLET 324.85
- HI 250.04
- RCU 67.33
- TIMER 66.14
- NET_RX 30.09
- BLOCK 0.38

## tail/service-gkapi-B — 21.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 71.00 MiB (70.30–71.70). Observed established Moonraker connections [()].

user 23.97%, nice 2.38%, system 10.00%, idle 61.72%, iowait 0.05%, irq 0.00%, softirq 1.89%, steal 0.00%. System 2647.9 context switches/s and 1595.3 interrupts/s.
Stable PID CPU sum 27.32% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 11.11% | 11.11–11.11 | 0 | 30.17 | 26.28 | 24.85 | 22.6 / 98.6 | 0.00% |  |
| gklib | 901 | 7.57% | 7.57–7.57 | -5 | 13.38 | 12.90 | 12.87 | 949.1 / 32.1 | 0.00% |  |
| runner.py | 2527 | 2.62% | 2.62–2.62 | 0 | 12.63 | 8.93 | 7.62 | 0.6 / 18.0 | 0.00% |  |
| main.py (deployed) | 2273 | 2.13% | 2.13–2.13 | 10 | 26.66 | 21.81 | 19.41 | 35.3 / 18.1 | 0.00% |  |
| kworker/0:2-events | 1227 | 0.82% | 0.82–0.82 | 0 | 0.00 | — | — | 188.6 / 64.7 | 0.00% | worker_thread |
| rinkhals-web | 1369 | 0.58% | 0.58–0.58 | 0 | 6.16 | 6.16 | 6.16 | 57.2 / 36.0 | 0.00% |  |
| kworker/u3:0-uvcvideo | 1328 | 0.53% | 0.53–0.53 | -20 | 0.00 | — | — | 58.4 / 0.0 | 0.00% | worker_thread |
| mdns_responder.py | 1109 | 0.44% | 0.44–0.44 | 0 | 6.86 | 4.42 | 3.73 | 9.2 / 1.4 | 0.00% |  |
| kworker/u2:1-events_unbound | 2048 | 0.29% | 0.29–0.29 | 0 | 0.00 | — | — | 91.4 / 1.0 | 0.05% | worker_thread |
| RTW_RECV_THREAD | 1608 | 0.24% | 0.24–0.24 | 0 | 0.00 | — | — | 49.9 / 0.0 | 0.00% | down_killable |
| kworker/u3:2-uvcvideo | 2649 | 0.19% | 0.19–0.19 | -20 | 0.00 | — | — | 22.4 / 0.0 | 0.00% | worker_thread |
| mjpg_streamer | 1526 | 0.15% | 0.15–0.15 | 0 | 8.31 | 7.82 | 7.79 | 10.0 / 0.0 | 0.00% |  |
| kworker/u2:0-events_unbound | 3657 | 0.15% | 0.15–0.15 | 0 | 0.00 | — | — | 55.4 / 1.2 | 0.00% | worker_thread |
| ksoftirqd/0 | 7 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 61.2 / 0.0 | 0.00% | smpboot_thread_fn |
| RTW_CMD_THREAD | 1609 | 0.10% | 0.10–0.10 | 0 | 0.00 | — | — | 75.5 / 0.8 | 0.00% | down_killable |
| vmcu | 275 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 59.9 / 0.0 | 0.00% | msleep |
| init | 1 | 0.05% | 0.05–0.05 | 0 | 0.39 | — | — | 2.0 / 0.0 | 2.81% |  |
| dropbear | 797 | 0.05% | 0.05–0.05 | 0 | 0.73 | — | — | 0.4 / 0.4 | 3.78% |  |
| dropbear | 2526 | 0.05% | 0.05–0.05 | 0 | 0.71 | — | — | 0.2 / 0.1 | 0.00% |  |
| RTW_XMIT_THREAD | 1607 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 9.7 / 0.0 | 0.00% | down_killable |
| RTWHALXT | 1610 | 0.05% | 0.05–0.05 | 0 | 0.00 | — | — | 3.7 / 3.7 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.3 / 0.0 | 0.10% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 3834 | 0.00% | 0.00–0.00 | 0 | 0.75 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mjpg_monitor.sh | 1219 | 0.00% | 0.00–0.00 | 0 | 0.81 | 0.22 | 0.16 | 0.8 / 0.0 | 1.60% |  |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.51 | 0.24 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:3-events_unbound | 1945 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 3636 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-mmc_complete | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 2.3 / 1.0 | 0.00% | worker_thread |
| kworker/0:0-events_power_efficient | 2514 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| kswapd0 | 47 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kswapd |
| ksmd | 12 | 0.00% | 0.00–0.00 | 5 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | ksm_scan_thread |
| krfcommd | 60 | 0.00% | 0.00–0.00 | -10 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rfcomm_run |
| kobra-ui.sh | 2196 | 0.00% | 0.00–0.00 | 0 | 0.76 | — | — | 0.0 / 0.0 | 0.00% |  |
| kdevtmpfs | 8 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | devtmpfsd |
| kcompactd0 | 11 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 2.0 / 0.1 | 0.00% | kcompactd |
| kblockd | 40 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| jbd2/mmcblk0p16 | 158 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p14 | 150 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| jbd2/mmcblk0p12 | 136 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kjournald2 |
| irq/58-fts_ts | 57 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/56-rockchip | 50 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/44-ffa70000 | 192 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| gkapi | 924 | 0.00% | 0.00–0.00 | 0 | 10.99 | 10.99 | 10.99 | 0.0 / 0.0 | 0.00% |  |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.18 | 0.13 | 0.3 / 0.0 | 0.24% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.52 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 9.95% | 0 | 0 | 8.5 / 89.9 |
| runner.py | 2527 | python | 2.62% | 0 | 0 | 0.6 / 18.0 |
| gklib | 3745 | gklib | 1.55% | -5 | 0 | 69.3 / 12.8 |
| gklib | 913 | gklib | 1.36% | -5 | 0 | 116.8 / 8.7 |
| gklib | 920 | gklib | 1.16% | -5 | 0 | 136.0 / 1.1 |
| main.py (deployed) | 2273 | python | 1.12% | 10 | 0 | 32.5 / 9.7 |
| gklib | 921 | gklib | 1.12% | -5 | 0 | 139.7 / 0.9 |
| gklib | 901 | gklib | 1.12% | -5 | 0 | 126.2 / 7.9 |
| gklib | 908 | gklib | 1.07% | -5 | 0 | 350.8 / 0.7 |
| main.py (deployed) | 2299 | python | 0.97% | 10 | 0 | 2.7 / 8.5 |
| moonraker.py | 2276 | python | 0.87% | 0 | 0 | 3.0 / 7.9 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.82% | 0 | 0 | 188.6 / 64.7 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 0.53% | -20 | 0 | 58.4 / 0.0 |
| mdns_responder.py | 1109 | python3 | 0.44% | 0 | 0 | 9.2 / 1.4 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.34% | 0 | 0 | 91.4 / 1.0 |
| moonraker.py | 1931 | python | 0.29% | 0 | 0 | 10.6 / 0.8 |
| rinkhals-web | 1471 | rinkhals-web | 0.24% | 0 | 0 | 2.2 / 19.5 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.24% | 0 | 1 | 49.9 / 0.0 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 0.19% | -20 | 0 | 22.4 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.15% | 0 | 0 | 0.3 / 16.3 |
| mjpg_streamer | 1534 | mjpg_streamer | 0.15% | 0 | 0 | 10.0 / 0.0 |
| kworker/u2:0-events_unbound | 3657 | kworker/u2:0-events_unbound | 0.15% | 0 | 0 | 55.4 / 1.2 |
| rinkhals-web | 1372 | rinkhals-web | 0.10% | 0 | 0 | 52.4 / 0.1 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.10% | 0 | 2 | 61.2 / 0.0 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.10% | 0 | 0 | 75.5 / 0.8 |
| vmcu | 275 | vmcu | 0.05% | 0 | 0 | 59.9 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.05% | 0 | 0 | 2.3 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.05% | 0 | 0 | 2.0 / 0.1 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.0 |
| gklib | 923 | gklib | 0.05% | -5 | 0 | 4.6 / 0.0 |
| gklib | 922 | gklib | 0.05% | -5 | 0 | 5.6 / 0.0 |
| dropbear | 797 | dropbear | 0.05% | 0 | 0 | 0.4 / 0.4 |
| dropbear | 2526 | dropbear | 0.05% | 0 | 0 | 0.2 / 0.1 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.05% | 0 | 0 | 9.7 / 0.0 |
| RTWHALXT | 1610 | RTWHALXT | 0.05% | 0 | 0 | 3.7 / 3.7 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.3 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 3834 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| moonraker.py | 2275 | python | 0.00% | 0 | 0 | 0.4 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.00% | 0 | 0 | 0.8 / 0.0 |
| main.py (deployed) | 2303 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2302 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2301 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2300 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (deployed) | 2297 | python | 0.00% | 10 | 0 | 0.1 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:1-events | 3636 | kworker/0:1-events | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:0H-mmc_complete | 4 | kworker/0:0H-mmc_complete | 0.00% | -20 | 0 | 2.3 / 1.0 |
| kworker/0:0-events_power_efficient | 2514 | kworker/0:0-events_power_efficient | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kswapd0 | 47 | kswapd0 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| ksmd | 12 | ksmd | 0.00% | 5 | 0 | 0.0 / 0.0 |
| krfcommd | 60 | krfcommd | 0.00% | -10 | 0 | 0.0 / 0.0 |
| kobra-ui.sh | 2196 | kobra-ui.sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kdevtmpfs | 8 | kdevtmpfs | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kblockd | 40 | kblockd | 0.00% | -20 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p16 | 158 | jbd2/mmcblk0p16 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p14 | 150 | jbd2/mmcblk0p14 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| jbd2/mmcblk0p12 | 136 | jbd2/mmcblk0p12 | 0.00% | 0 | 0 | 0.0 / 0.0 |
| irq/58-fts_ts | 57 | irq/58-fts_ts | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/56-rockchip | 50 | irq/56-rockchip | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/44-ffa70000 | 192 | irq/44-ffa70000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 934 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 927 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 924 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.3 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 57 GIC-0  86 Level     xhci-hcd:usb1 511.93
- 48 GIC-0  84 Level     dw-mci 481.60
- 17 GIC-0  29 Level     arch_timer 456.74
- 33 GIC-0  60 Level     ttyS3 135.23
- 34 GIC-0  62 Level     ttyS5 5.52
- 47 GIC-0  80 Level     dw-mci 4.43

Softirqs events/s

- TASKLET 397.36
- HI 250.04
- RCU 78.95
- TIMER 66.19
- NET_RX 40.00
- BLOCK 1.00

## tail/baseline-interactive-nice-10 — 63.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 68.04 MiB (66.70–68.51). Observed established Moonraker connections [()].

user 25.97%, nice 10.95%, system 10.87%, idle 45.35%, iowait 0.02%, irq 0.00%, softirq 6.83%, steal 0.00%. System 2836.7 context switches/s and 1629.5 interrupts/s.
Stable PID CPU sum 45.44% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 14.70% | 14.41–15.03 | 0 | 30.17 | 26.15 | 24.80 | 25.3 / 146.2 | 0.00% |  |
| main.py (test) | 3998 | 13.31% | 12.77–13.99 | 10 | 26.91 | 21.97 | 19.70 | 188.5 / 97.9 | 0.02% |  |
| gklib | 901 | 8.01% | 7.79–8.26 | -5 | 13.35 | 12.87 | 12.84 | 960.6 / 40.7 | 0.00% |  |
| runner.py | 2527 | 4.56% | 4.40–4.68 | 0 | 12.90 | 9.08 | 7.88 | 7.1 / 33.0 | 0.00% |  |
| gkapi | 924 | 1.07% | 0.99–1.12 | 0 | 11.66 | 11.66 | 11.66 | 82.5 / 29.2 | 0.00% |  |
| kworker/0:2-events | 1227 | 0.58% | 0.30–0.94 | 0 | 0.00 | — | — | 119.7 / 44.1 | 0.00% | worker_thread |
| kworker/u3:0-uvcvideo | 1328 | 0.57% | 0.20–0.75 | -20 | 0.00 | — | — | 61.2 / 0.0 | 0.00% | worker_thread |
| kworker/u2:1-events_unbound | 2048 | 0.32% | 0.28–0.39 | 0 | 0.00 | — | — | 86.3 / 0.7 | 0.00% | worker_thread |
| touch.py | 4061 | 0.27% | 0.23–0.30 | 0 | 6.04 | 3.56 | 3.02 | 1.8 / 1.2 | 0.00% |  |
| rinkhals-web | 1369 | 0.27% | 0.00–0.49 | 0 | 6.42 | 6.42 | 6.41 | 24.4 / 18.2 | 0.00% |  |
| RTW_RECV_THREAD | 1608 | 0.26% | 0.25–0.28 | 0 | 0.00 | — | — | 44.0 / 0.0 | 0.00% | down_killable |
| mdns_responder.py | 1109 | 0.24% | 0.15–0.42 | 0 | 6.86 | 4.30 | 3.73 | 5.4 / 0.5 | 0.00% |  |
| kworker/u2:0-events_unbound | 3657 | 0.19% | 0.15–0.23 | 0 | 0.00 | — | — | 59.5 / 0.3 | 0.00% | worker_thread |
| kworker/u3:2-uvcvideo | 2649 | 0.18% | 0.00–0.54 | -20 | 0.00 | — | — | 18.6 / 0.0 | 0.00% | worker_thread |
| kworker/0:1-events | 3636 | 0.18% | 0.00–0.39 | 0 | 0.00 | — | — | 41.0 / 13.9 | 0.00% | worker_thread |
| mjpg_streamer | 1526 | 0.16% | 0.15–0.19 | 0 | 8.31 | 7.82 | 7.79 | 10.0 / 0.0 | 0.00% |  |
| ksoftirqd/0 | 7 | 0.13% | 0.10–0.15 | 0 | 0.00 | — | — | 69.7 / 0.0 | 0.00% | smpboot_thread_fn |
| RTW_CMD_THREAD | 1609 | 0.11% | 0.10–0.14 | 0 | 0.00 | — | — | 66.0 / 0.7 | 0.00% | down_killable |
| vmcu | 275 | 0.06% | 0.05–0.10 | 0 | 0.00 | — | — | 59.9 / 0.0 | 0.00% | msleep |
| init | 1 | 0.06% | 0.05–0.10 | 0 | 0.39 | — | — | 2.0 / 0.1 | 2.83% |  |
| dropbear | 797 | 0.05% | 0.00–0.09 | 0 | 0.73 | — | — | 0.4 / 0.6 | 3.34% |  |
| mjpg_monitor.sh | 1219 | 0.03% | 0.00–0.05 | 0 | 0.81 | 0.25 | 0.16 | 0.8 / 0.0 | 1.62% |  |
| RTW_XMIT_THREAD | 1607 | 0.03% | 0.00–0.05 | 0 | 0.00 | — | — | 8.4 / 0.0 | 0.00% | down_killable |
| lighttpd | 1180 | 0.02% | 0.00–0.05 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| kcompactd0 | 11 | 0.02% | 0.00–0.05 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| dropbear | 2526 | 0.02% | 0.00–0.05 | 0 | 0.71 | — | — | 0.2 / 0.1 | 0.00% |  |
| RTWHALXT | 1610 | 0.02% | 0.00–0.05 | 0 | 0.00 | — | — | 3.2 / 3.4 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.2 / 0.0 | 0.11% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| sh | 3834 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.52 | 0.24 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:1-uvcvideo | 3860 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:3-events_unbound | 1945 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0H-mmc_complete | 4 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 1.1 / 0.6 | 0.00% | worker_thread |
| kworker/0:0-events_power_efficient | 2514 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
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
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.00% | 0.00–0.00 | 0 | 0.75 | 0.22 | 0.13 | 0.2 / 0.0 | 0.16% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.58 | 31.51 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 13.48% | 0 | 0 | 9.2 / 138.7 |
| main.py (test) | 3998 | python | 8.19% | 10 | 0 | 103.8 / 57.3 |
| main.py (test) | 4025 | python | 3.39% | 10 | 0 | 75.9 / 24.6 |
| runner.py | 2527 | python | 2.75% | 0 | 0 | 0.8 / 19.8 |
| runner.py | 3997 | python | 1.81% | 0 | 0 | 6.3 / 13.2 |
| gklib | 923 | gklib | 1.52% | -5 | 0 | 93.7 / 14.3 |
| gklib | 921 | gklib | 1.41% | -5 | 0 | 127.2 / 6.3 |
| gklib | 913 | gklib | 1.32% | -5 | 0 | 78.3 / 13.6 |
| gklib | 920 | gklib | 1.29% | -5 | 0 | 135.6 / 0.7 |
| gklib | 908 | gklib | 1.13% | -5 | 0 | 363.2 / 0.9 |
| gklib | 901 | gklib | 0.97% | -5 | 0 | 139.2 / 4.2 |
| main.py (test) | 4028 | python | 0.89% | 10 | 0 | 4.6 / 7.9 |
| moonraker.py | 2276 | python | 0.84% | 0 | 0 | 3.0 / 7.0 |
| main.py (test) | 4027 | python | 0.84% | 10 | 0 | 4.2 / 8.2 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.58% | 0 | 0 | 119.7 / 44.1 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 0.57% | -20 | 0 | 61.2 / 0.0 |
| gkapi | 934 | gkapi | 0.47% | 0 | 0 | 5.6 / 14.3 |
| gkapi | 924 | gkapi | 0.45% | 0 | 0 | 6.3 / 14.7 |
| moonraker.py | 1931 | python | 0.34% | 0 | 0 | 10.9 / 0.5 |
| gklib | 3745 | gklib | 0.32% | -5 | 0 | 17.9 / 0.8 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.31% | 0 | 0 | 86.3 / 0.7 |
| touch.py | 4061 | python | 0.27% | 0 | 0 | 1.8 / 1.2 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.26% | 0 | 1 | 44.0 / 0.0 |
| mdns_responder.py | 1109 | python3 | 0.24% | 0 | 0 | 5.4 / 0.5 |
| rinkhals-web | 1471 | rinkhals-web | 0.23% | 0 | 0 | 0.3 / 18.1 |
| kworker/u2:0-events_unbound | 3657 | kworker/u2:0-events_unbound | 0.19% | 0 | 0 | 59.5 / 0.3 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 0.18% | -20 | 0 | 18.6 / 0.0 |
| kworker/0:1-events | 3636 | kworker/0:1-events | 0.18% | 0 | 0 | 41.0 / 13.9 |
| gkapi | 927 | gkapi | 0.18% | 0 | 0 | 70.6 / 0.2 |
| mjpg_streamer | 1534 | mjpg_streamer | 0.16% | 0 | 0 | 10.0 / 0.0 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.13% | 0 | 2 | 69.7 / 0.0 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.11% | 0 | 0 | 66.0 / 0.7 |
| vmcu | 275 | vmcu | 0.06% | 0 | 0 | 59.9 / 0.0 |
| init | 1 | init | 0.06% | 0 | 0 | 2.0 / 0.1 |
| rinkhals-web | 1372 | rinkhals-web | 0.05% | 0 | 0 | 22.3 / 0.1 |
| gklib | 922 | gklib | 0.05% | -5 | 0 | 5.5 / 0.0 |
| dropbear | 797 | dropbear | 0.05% | 0 | 0 | 0.4 / 0.6 |
| moonraker.py | 2275 | python | 0.03% | 0 | 0 | 2.1 / 0.0 |
| mjpg_monitor.sh | 1219 | exe | 0.03% | 0 | 0 | 0.8 / 0.0 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.03% | 0 | 0 | 8.4 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.02% | 0 | 0 | 1.0 / 0.0 |
| kcompactd0 | 11 | kcompactd0 | 0.02% | 0 | 0 | 2.0 / 0.0 |
| dropbear | 2526 | dropbear | 0.02% | 0 | 0 | 0.2 / 0.1 |
| RTWHALXT | 1610 | RTWHALXT | 0.02% | 0 | 0 | 3.2 / 3.4 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.2 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| sh | 3834 | sh | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.00% | 0 | 0 | 0.3 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 1.5 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (test) | 4031 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (test) | 4030 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| main.py (test) | 4029 | python | 0.00% | 10 | 0 | 0.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:1-uvcvideo | 3860 | kworker/u3:1-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:0H-mmc_complete | 4 | kworker/0:0H-mmc_complete | 0.00% | -20 | 0 | 1.1 / 0.6 |
| kworker/0:0-events_power_efficient | 2514 | kworker/0:0-events_power_efficient | 0.00% | 0 | 0 | 0.0 / 0.0 |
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
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| dhcp_watchdog.sh | 1104 | sh | 0.00% | 0 | 0 | 0.2 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 542.60
- 57 GIC-0  86 Level     xhci-hcd:usb1 511.77
- 48 GIC-0  84 Level     dw-mci 427.08
- 33 GIC-0  60 Level     ttyS3 135.30
- 47 GIC-0  80 Level     dw-mci 7.19
- 34 GIC-0  62 Level     ttyS5 5.54

Softirqs events/s

- TASKLET 350.35
- HI 250.01
- RCU 88.08
- TIMER 67.31
- NET_RX 46.24
- BLOCK 0.60

## tail/baseline-interactive-nice-0 — 63.0 s

Brightness 255. Panel owner values [('stockload',)]. MemAvailable median 68.00 MiB (67.70–68.31). Observed established Moonraker connections [(), ('local',)].

user 36.28%, nice 0.00%, system 11.71%, idle 44.19%, iowait 0.00%, irq 0.00%, softirq 7.83%, steal 0.00%. System 3193.2 context switches/s and 1684.8 interrupts/s.
Stable PID CPU sum 45.37% (interrupt accounting may overlap; excludes changed PIDs).

| Process | PID | CPU | 21 s spread | Nice | RSS MiB | PSS MiB | Private MiB | Context switches/s V / I | Reaped child CPU | Kernel wchan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| moonraker.py | 1524 | 14.52% | 14.33–14.74 | 0 | 30.17 | 26.18 | 24.91 | 24.3 / 137.7 | 0.00% |  |
| main.py (test) | 678 | 13.35% | 13.14–13.72 | 0 | 28.48 | 23.46 | 21.17 | 186.9 / 229.4 | 0.03% |  |
| gklib | 901 | 8.19% | 8.16–8.23 | -5 | 13.34 | 12.86 | 12.83 | 1062.1 / 127.2 | 0.00% |  |
| runner.py | 2527 | 4.55% | 4.49–4.65 | 0 | 12.93 | 9.08 | 7.91 | 6.1 / 40.1 | 0.00% |  |
| gkapi | 924 | 1.07% | 0.98–1.17 | 0 | 11.75 | 11.75 | 11.75 | 88.1 / 29.9 | 0.00% |  |
| kworker/u3:0-uvcvideo | 1328 | 0.73% | 0.70–0.78 | -20 | 0.00 | — | — | 80.4 / 0.0 | 0.00% | worker_thread |
| kworker/0:2-events | 1227 | 0.65% | 0.51–0.82 | 0 | 0.00 | — | — | 147.0 / 50.3 | 0.00% | worker_thread |
| kworker/u2:1-events_unbound | 2048 | 0.35% | 0.29–0.42 | 0 | 0.00 | — | — | 98.4 / 17.4 | 0.00% | worker_thread |
| touch.py | 750 | 0.27% | 0.24–0.29 | 0 | 5.96 | 3.54 | 3.02 | 1.8 / 2.1 | 0.00% |  |
| rinkhals-web | 1369 | 0.26% | 0.00–0.44 | 0 | 6.44 | 6.44 | 6.44 | 17.7 / 12.4 | 0.00% |  |
| RTW_RECV_THREAD | 1608 | 0.24% | 0.19–0.29 | 0 | 0.00 | — | — | 41.9 / 0.0 | 0.00% | down_killable |
| mdns_responder.py | 1109 | 0.22% | 0.09–0.39 | 0 | 6.86 | 4.30 | 3.73 | 4.9 / 0.4 | 0.00% |  |
| kworker/u2:0-events_unbound | 3657 | 0.18% | 0.09–0.24 | 0 | 0.00 | — | — | 62.9 / 5.7 | 0.00% | worker_thread |
| mjpg_streamer | 1526 | 0.14% | 0.14–0.15 | 0 | 8.31 | 7.82 | 7.79 | 10.0 / 0.0 | 0.00% |  |
| ksoftirqd/0 | 7 | 0.13% | 0.10–0.15 | 0 | 0.00 | — | — | 71.4 / 0.0 | 0.00% | smpboot_thread_fn |
| RTW_CMD_THREAD | 1609 | 0.11% | 0.09–0.15 | 0 | 0.00 | — | — | 60.4 / 1.3 | 0.00% | down_killable |
| vmcu | 275 | 0.06% | 0.05–0.10 | 0 | 0.00 | — | — | 60.2 / 0.0 | 0.00% | msleep |
| dropbear | 797 | 0.06% | 0.05–0.10 | 0 | 0.73 | — | — | 0.5 / 0.6 | 4.12% |  |
| kworker/0:1-events | 3636 | 0.05% | 0.00–0.14 | 0 | 0.00 | — | — | 10.9 / 3.5 | 0.00% | worker_thread |
| init | 1 | 0.05% | 0.00–0.09 | 0 | 0.39 | — | — | 2.0 / 0.1 | 2.83% |  |
| mjpg_monitor.sh | 1219 | 0.03% | 0.00–0.05 | 0 | 0.81 | 0.25 | 0.16 | 0.7 / 0.0 | 1.45% |  |
| RTW_XMIT_THREAD | 1607 | 0.03% | 0.00–0.05 | 0 | 0.00 | — | — | 8.6 / 0.1 | 0.00% | down_killable |
| kworker/0:0H-mmc_complete | 4 | 0.02% | 0.00–0.05 | -20 | 0.00 | — | — | 0.9 / 0.4 | 0.00% | worker_thread |
| kswapd0 | 47 | 0.02% | 0.00–0.05 | 0 | 0.00 | — | — | 0.0 / 0.1 | 0.00% | kswapd |
| kcompactd0 | 11 | 0.02% | 0.00–0.05 | 0 | 0.00 | — | — | 2.0 / 0.0 | 0.00% | kcompactd |
| dropbear | 2526 | 0.02% | 0.00–0.05 | 0 | 0.71 | — | — | 0.2 / 0.1 | 0.00% |  |
| dhcp_watchdog.sh | 1104 | 0.02% | 0.00–0.05 | 0 | 0.75 | 0.20 | 0.13 | 0.2 / 0.0 | 0.14% |  |
| RTWHALXT | 1610 | 0.02% | 0.00–0.05 | 0 | 0.00 | — | — | 3.9 / 4.2 | 0.00% | down_killable |
| xprtiod | 46 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| writeback | 10 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| wpa_supplicant | 1540 | 0.00% | 0.00–0.00 | 0 | 0.62 | — | — | 0.1 / 0.0 | 0.00% |  |
| watchdogd | 42 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| vsys | 270 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrgn | 273 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vrga | 271 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vpss | 272 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vlog | 269 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down |
| vcodec_thread_0 | 259 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| udhcpc | 2330 | 0.00% | 0.00–0.00 | 0 | 0.69 | — | — | 0.2 / 0.0 | 0.10% |  |
| udhcpc | 2154 | 0.00% | 0.00–0.00 | 0 | 0.51 | — | — | 0.0 / 0.0 | 0.00% |  |
| udevd | 75 | 0.00% | 0.00–0.00 | 0 | 0.67 | — | — | 0.0 / 0.0 | 0.00% |  |
| stmmac_wq | 53 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| socat | 1150 | 0.00% | 0.00–0.00 | 0 | 1.23 | 0.37 | 0.21 | 0.0 / 0.0 | 0.00% |  |
| rtk_hciattach | 1514 | 0.00% | 0.00–0.00 | 0 | 0.56 | — | — | 0.0 / 0.0 | 0.00% |  |
| rpciod | 44 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| rknpu_power_off | 262 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| queue_work1 | 255 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| queue_work0 | 253 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| oom_reaper | 9 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | oom_reaper |
| nfsiod | 48 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mmc_complete | 63 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| mm_percpu_wq | 6 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| lighttpd | 1180 | 0.00% | 0.00–0.00 | 0 | 1.18 | 0.47 | 0.20 | 1.0 / 0.0 | 0.00% |  |
| lighttpd | 1149 | 0.00% | 0.00–0.00 | 0 | 1.19 | 0.51 | 0.24 | 1.0 / 0.0 | 0.00% |  |
| kworker/u3:2-uvcvideo | 2649 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/u2:3-events_unbound | 1945 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:3H-mmc_complete | 91 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kworker/0:0-events_power_efficient | 2514 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | worker_thread |
| kthreadd | 2 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% |  |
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
| irq/43-ffa60000 | 258 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/42-ffa50000 | 256 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| irq/36-rga2 | 250 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | irq_thread |
| hwrng | 52 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | hwrng_fillfn |
| fts_wq | 56 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 166 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 159 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 151 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| ext4-rsv-conver | 137 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| exe | 1278 | 0.00% | 0.00–0.00 | 0 | 0.79 | — | — | 0.0 / 0.0 | 0.00% |  |
| devfreq_wq | 41 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| cfg80211 | 408 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| card0-crtc0 | 62 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | kthread_worker_fn |
| bttimerwork | 1513 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| btfwwork | 1512 | 0.00% | 0.00–0.00 | -20 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | rescuer_thread |
| RTWHALXT | 1611 | 0.00% | 0.00–0.00 | 0 | 0.00 | — | — | 0.0 / 0.0 | 0.00% | down_killable |
| K3SysUi | 925 | 0.00% | 0.00–0.00 | 0 | 34.12 | 32.56 | 31.48 | 0.0 / 0.0 | 0.00% |  |

| Process | TID | Thread | CPU | Nice | Sched policy | Context switches/s V / I |
|---|---:|---|---:|---:|---:|---:|
| moonraker.py | 1524 | python | 13.29% | 0 | 0 | 7.6 / 130.5 |
| main.py (test) | 678 | python | 8.26% | 0 | 0 | 120.6 / 107.5 |
| main.py (test) | 697 | python | 3.39% | 0 | 0 | 60.5 / 105.9 |
| runner.py | 2527 | python | 2.72% | 0 | 0 | 0.6 / 20.1 |
| runner.py | 3997 | python | 1.84% | 0 | 0 | 5.5 / 20.1 |
| gklib | 913 | gklib | 1.52% | -5 | 0 | 93.9 / 25.2 |
| gklib | 920 | gklib | 1.29% | -5 | 0 | 144.0 / 2.6 |
| gklib | 901 | gklib | 1.28% | -5 | 0 | 93.9 / 28.0 |
| gklib | 908 | gklib | 1.26% | -5 | 0 | 447.0 / 17.6 |
| gklib | 923 | gklib | 1.13% | -5 | 0 | 120.4 / 19.9 |
| gklib | 3745 | gklib | 0.91% | -5 | 0 | 79.3 / 20.5 |
| main.py (test) | 700 | python | 0.86% | 0 | 0 | 1.7 / 6.4 |
| moonraker.py | 2276 | python | 0.83% | 0 | 0 | 3.4 / 6.6 |
| main.py (test) | 699 | python | 0.83% | 0 | 0 | 4.2 / 9.6 |
| kworker/u3:0-uvcvideo | 1328 | kworker/u3:0-uvcvideo | 0.73% | -20 | 0 | 80.4 / 0.0 |
| gklib | 921 | gklib | 0.72% | -5 | 0 | 76.8 / 13.3 |
| kworker/0:2-events | 1227 | kworker/0:2-events | 0.65% | 0 | 0 | 147.0 / 50.3 |
| gkapi | 924 | gkapi | 0.65% | 0 | 0 | 8.5 / 21.5 |
| moonraker.py | 1931 | python | 0.35% | 0 | 0 | 11.1 / 0.5 |
| kworker/u2:1-events_unbound | 2048 | kworker/u2:1-events_unbound | 0.35% | 0 | 0 | 98.4 / 17.4 |
| touch.py | 750 | python | 0.27% | 0 | 0 | 1.8 / 2.1 |
| gkapi | 934 | gkapi | 0.24% | 0 | 0 | 3.1 / 8.3 |
| RTW_RECV_THREAD | 1608 | RTW_RECV_THREAD | 0.24% | 0 | 1 | 41.9 / 0.0 |
| rinkhals-web | 1399 | rinkhals-web | 0.22% | 0 | 0 | 0.2 / 12.3 |
| mdns_responder.py | 1109 | python3 | 0.22% | 0 | 0 | 4.9 / 0.4 |
| kworker/u2:0-events_unbound | 3657 | kworker/u2:0-events_unbound | 0.18% | 0 | 0 | 62.9 / 5.7 |
| gkapi | 927 | gkapi | 0.18% | 0 | 0 | 76.5 / 0.1 |
| mjpg_streamer | 1534 | mjpg_streamer | 0.14% | 0 | 0 | 10.0 / 0.0 |
| ksoftirqd/0 | 7 | ksoftirqd/0 | 0.13% | 0 | 2 | 71.4 / 0.0 |
| RTW_CMD_THREAD | 1609 | RTW_CMD_THREAD | 0.11% | 0 | 0 | 60.4 / 1.3 |
| vmcu | 275 | vmcu | 0.08% | 0 | 0 | 60.2 / 0.0 |
| moonraker.py | 2275 | python | 0.06% | 0 | 0 | 2.1 / 0.0 |
| gklib | 922 | gklib | 0.06% | -5 | 0 | 6.7 / 0.0 |
| dropbear | 797 | dropbear | 0.06% | 0 | 0 | 0.5 / 0.6 |
| rinkhals-web | 1372 | rinkhals-web | 0.05% | 0 | 0 | 16.3 / 0.0 |
| kworker/0:1-events | 3636 | kworker/0:1-events | 0.05% | 0 | 0 | 10.9 / 3.5 |
| init | 1 | init | 0.05% | 0 | 0 | 2.0 / 0.1 |
| mjpg_monitor.sh | 1219 | exe | 0.03% | 0 | 0 | 0.7 / 0.0 |
| RTW_XMIT_THREAD | 1607 | RTW_XMIT_THREAD | 0.03% | 0 | 0 | 8.6 / 0.1 |
| kworker/0:0H-mmc_complete | 4 | kworker/0:0H-mmc_complete | 0.02% | -20 | 0 | 0.9 / 0.4 |
| kswapd0 | 47 | kswapd0 | 0.02% | 0 | 0 | 0.0 / 0.1 |
| kcompactd0 | 11 | kcompactd0 | 0.02% | 0 | 0 | 2.0 / 0.0 |
| dropbear | 2526 | dropbear | 0.02% | 0 | 0 | 0.2 / 0.1 |
| dhcp_watchdog.sh | 1104 | sh | 0.02% | 0 | 0 | 0.2 / 0.0 |
| RTWHALXT | 1610 | RTWHALXT | 0.02% | 0 | 0 | 3.9 / 4.2 |
| xprtiod | 46 | xprtiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| writeback | 10 | writeback | 0.00% | -20 | 0 | 0.0 / 0.0 |
| wpa_supplicant | 1540 | wpa_supplicant | 0.00% | 0 | 0 | 0.1 / 0.0 |
| watchdogd | 42 | watchdogd | 0.00% | 0 | 1 | 0.0 / 0.0 |
| vsys | 270 | vsys | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrgn | 273 | vrgn | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vrga | 271 | vrga | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vpss | 272 | vpss | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vlog | 269 | vlog | 0.00% | 0 | 0 | 0.0 / 0.0 |
| vcodec_thread_0 | 259 | vcodec_thread_0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| udhcpc | 2330 | udhcpc | 0.00% | 0 | 0 | 0.2 / 0.0 |
| udhcpc | 2154 | udhcpc | 0.00% | 0 | 0 | 0.0 / 0.0 |
| udevd | 75 | udevd | 0.00% | 0 | 0 | 0.0 / 0.0 |
| stmmac_wq | 53 | stmmac_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| socat | 1150 | socat | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rtk_hciattach | 1514 | rtk_hciattach | 0.00% | 0 | 0 | 0.0 / 0.0 |
| rpciod | 44 | rpciod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rknpu_power_off | 262 | rknpu_power_off | 0.00% | -20 | 0 | 0.0 / 0.0 |
| rinkhals-web | 1471 | rinkhals-web | 0.00% | 0 | 0 | 0.3 / 0.0 |
| rinkhals-web | 1373 | rinkhals-web | 0.00% | 0 | 0 | 1.0 / 0.0 |
| rinkhals-web | 1369 | rinkhals-web | 0.00% | 0 | 0 | 0.0 / 0.0 |
| queue_work1 | 255 | queue_work1 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| queue_work0 | 253 | queue_work0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| oom_reaper | 9 | oom_reaper | 0.00% | 0 | 0 | 0.0 / 0.0 |
| nfsiod | 48 | nfsiod | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mmc_complete | 63 | mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mm_percpu_wq | 6 | mm_percpu_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1535 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| mjpg_streamer | 1526 | mjpg_streamer | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (test) | 703 | python | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (test) | 702 | python | 0.00% | 0 | 0 | 0.0 / 0.0 |
| main.py (test) | 701 | python | 0.00% | 0 | 0 | 0.0 / 0.0 |
| lighttpd | 1180 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| lighttpd | 1149 | lighttpd | 0.00% | 0 | 0 | 1.0 / 0.0 |
| kworker/u3:2-uvcvideo | 2649 | kworker/u3:2-uvcvideo | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/u2:3-events_unbound | 1945 | kworker/u2:3-events_unbound | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kworker/0:3H-mmc_complete | 91 | kworker/0:3H-mmc_complete | 0.00% | -20 | 0 | 0.0 / 0.0 |
| kworker/0:0-events_power_efficient | 2514 | kworker/0:0-events_power_efficient | 0.00% | 0 | 0 | 0.0 / 0.0 |
| kthreadd | 2 | kthreadd | 0.00% | 0 | 0 | 0.0 / 0.0 |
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
| irq/43-ffa60000 | 258 | irq/43-ffa60000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/42-ffa50000 | 256 | irq/42-ffa50000 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| irq/36-rga2 | 250 | irq/36-rga2 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| hwrng | 52 | hwrng | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gklib | 912 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 911 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 910 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gklib | 909 | gklib | 0.00% | -5 | 0 | 0.0 / 0.0 |
| gkapi | 933 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 932 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 931 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 929 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| gkapi | 928 | gkapi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| fts_wq | 56 | fts_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 166 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 159 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 151 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| ext4-rsv-conver | 137 | ext4-rsv-conver | 0.00% | -20 | 0 | 0.0 / 0.0 |
| exe | 1278 | exe | 0.00% | 0 | 0 | 0.0 / 0.0 |
| devfreq_wq | 41 | devfreq_wq | 0.00% | -20 | 0 | 0.0 / 0.0 |
| cfg80211 | 408 | cfg80211 | 0.00% | -20 | 0 | 0.0 / 0.0 |
| card0-crtc0 | 62 | card0-crtc0 | 0.00% | 0 | 1 | 0.0 / 0.0 |
| bttimerwork | 1513 | bttimerwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| btfwwork | 1512 | btfwwork | 0.00% | -20 | 0 | 0.0 / 0.0 |
| RTWHALXT | 1611 | RTWHALXT | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 944 | PwmPlayerThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 940 | QEvdevTouchScre | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 925 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1562 | QGpioWatcher | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1543 | K3SysUi | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1542 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |
| K3SysUi | 1541 | QThread | 0.00% | 0 | 0 | 0.0 / 0.0 |

Interrupts events/s

- 17 GIC-0  29 Level     arch_timer 607.45
- 57 GIC-0  86 Level     xhci-hcd:usb1 511.61
- 48 GIC-0  84 Level     dw-mci 421.48
- 33 GIC-0  60 Level     ttyS3 135.31
- 34 GIC-0  62 Level     ttyS5 5.56
- 47 GIC-0  80 Level     dw-mci 3.43

Softirqs events/s

- TASKLET 334.29
- HI 249.98
- RCU 87.85
- TIMER 67.07
- NET_RX 43.81
- BLOCK 0.44

