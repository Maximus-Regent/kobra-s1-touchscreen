| Arm | moon | ui | gklib | fake | gkapi | camera | camera_monitor | Min available KiB | WebSockets |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| old-home | 8.57% (7.00/21.00) | 2.17% (2.00/3.00) | 7.90% (8.00/9.00) | 1.73% (2.00/3.00) | 0.47% (0.00/1.00) | 1.73% (2.00/2.00) | 1.80% (0.00/9.00) | 68704 | 0 |
| cached-status | 3.27% (2.00/8.00) | 2.17% (2.00/3.00) | 7.77% (8.00/10.01) | 1.17% (1.00/2.00) | 0.33% (0.00/1.00) | 1.73% (2.00/2.00) | 1.70% (0.00/9.00) | 69640 | 0 |
| cached-all | 2.33% (1.50/6.03) | 2.20% (2.00/3.00) | 7.63% (7.48/8.03) | 0.97% (1.00/2.00) | 0.40% (0.00/1.00) | 1.73% (2.00/2.00) | 1.67% (0.00/9.00) | 68816 | 0 |
| old-home-repeat | 8.33% (7.00/13.00) | 2.20% (2.00/4.00) | 7.87% (8.00/8.01) | 1.70% (2.00/3.00) | 0.50% (0.50/1.00) | 1.73% (2.00/2.00) | 1.73% (0.00/9.00) | 68444 | 0 |
| new-home | 2.67% (2.00/7.00) | 1.13% (1.00/2.00) | 7.67% (8.00/9.00) | 0.90% (1.00/1.00) | 0.40% (0.00/1.00) | 1.70% (2.00/2.00) | 1.73% (0.00/9.00) | 69204 | 1 |
| new-print | 2.60% (2.00/7.00) | 1.23% (1.00/2.00) | 7.73% (8.00/10.00) | 1.17% (1.00/2.00) | 0.37% (0.00/1.00) | 1.73% (2.00/2.00) | 1.40% (0.00/9.00) | 68668 | 1 |
| old-print | 8.43% (8.00/12.00) | 2.13% (2.00/3.00) | 8.03% (8.00/10.00) | 1.80% (2.00/3.00) | 0.47% (0.00/1.00) | 1.73% (2.00/2.00) | 1.67% (0.00/8.00) | 68972 | 0 |

old-home {'forward /printer/objects/query': 30, 'forward /machine/device_power/devices': 6, 'forward /server/files/list': 1, 'forward /server/history/list': 1}
cached-status {'forward /printer/objects/query': 0, 'forward /machine/device_power/devices': 6, 'forward /server/files/list': 1, 'forward /server/history/list': 1, 'cached /printer/objects/query': 30}
cached-all {'forward /printer/objects/query': 0, 'forward /machine/device_power/devices': 0, 'forward /server/files/list': 0, 'forward /server/history/list': 0, 'cached /printer/objects/query': 30, 'cached /machine/device_power/devices': 6, 'cached /server/files/list': 1, 'cached /server/history/list': 1}
old-home-repeat {'forward /printer/objects/query': 30, 'forward /machine/device_power/devices': 6, 'forward /server/files/list': 1, 'forward /server/history/list': 1, 'cached /printer/objects/query': 0, 'cached /machine/device_power/devices': 0, 'cached /server/files/list': 0, 'cached /server/history/list': 0}
new-home {'forward /printer/objects/query': 0, 'forward /machine/device_power/devices': 0, 'forward /server/files/list': 0, 'forward /server/history/list': 0, 'cached /printer/objects/query': 0, 'cached /machine/device_power/devices': 0, 'cached /server/files/list': 0, 'cached /server/history/list': 0}
new-print {'forward /printer/objects/query': 0, 'forward /machine/device_power/devices': 0, 'forward /server/files/list': 0, 'forward /server/history/list': 0, 'cached /printer/objects/query': 0, 'cached /machine/device_power/devices': 0, 'cached /server/files/list': 0, 'cached /server/history/list': 0, 'local /server/files/metadata': 0}
old-print {'forward /printer/objects/query': 30, 'forward /machine/device_power/devices': 6, 'forward /server/files/list': 1, 'forward /server/history/list': 1, 'cached /printer/objects/query': 0, 'cached /machine/device_power/devices': 0, 'cached /server/files/list': 0, 'cached /server/history/list': 0, 'local /server/files/metadata': 0}
Runner readiness timed out. Separate verification:
deployed PID 1491
Released moonclient 1796257734 with one deployed app and verified exclusive touch grab
old-home: 53.0 ms CPU per broad status GET, 6.23 Moonraker CPU points from all forwards
old-home-repeat: 50.7 ms CPU per broad status GET, 6.00 Moonraker CPU points from all forwards
