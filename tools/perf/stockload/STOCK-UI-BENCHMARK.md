# Anycubic stock UI benchmark

A fresh stock UI was visible after the single authorized `.skip-once` reboot. The first safe Home-to-Filament rail tap changed the content at **389.79 ms after release** and settled at **398.02 ms**. The sampled tab region showed no press-feedback pixels within the 120 ms hold. This is one trial and supplies neither a median nor a tail estimate. [Pilot trace](results/stock-filament.jsonl)

| Metric | Fresh Anycubic stock UI | Latest custom-app panel evidence |
|---|---:|---:|
| Rail navigation, release → changed content | 389.79 ms, one Home → Filament pilot | 22.7 ms median / 186.9 ms p95 to destination, combined rail run |
| Rail navigation, release → settled | 398.02 ms, one Home → Filament pilot | 12.92 / 41.06 ms to completed scanout, isolated cached rail cuts |
| Press feedback, down → changed pixel | Unseen during the 120 ms pilot hold | 17.4 ms median, 20/24 visible with censored p95 |
| Idle UI CPU | 3.74% over 32.9 s on stock Home | 0.62% warm, 0.63% cold over 60 s |
| UI RSS | 49,952 KiB on stock Home | 38,248 KiB peak in the panel hold |
| `MemAvailable` | 104,664 KiB at the end of stock idle | 69,952 KiB minimum in the candidate arm with the paused stock UI resident |
| UI CPU while navigating | 23.27% over the single 1.46 s pilot interval | Separate workload. The current precursor table has no matching window. |

The custom-app evidence is from separate holds and includes different rail destinations and priority settings. Its final assembled-build hold remains pending. The stock and custom-app results establish side-by-side observations without a speedup estimate. The stock method sampled a body region from fb0 after release and required a 250 ms quiet tail. The custom-app table tracks scanned-out destination pixels. Scroll and further stock tabs remained unmeasured. [Custom app numbers and methods](../../report/NUMBERS.md)

The earlier resume-only attempt produced no usable stock screen. The fb0 change at about one second showed the custom app's stopped slate. It remained unchanged through the 30-second check, so that attempt injected no touches. Its 1.82% CPU and 42.71 MiB RSS describe a resumed process with unavailable navigation pixels. [Stopped slate](results/resumed-after-30s.png) · [Resume-only raw evidence](results/stock-benchmark.jsonl)

The first packaging attempt accidentally invoked the resume-only rehearsal. That attempt restored the app and released the lock before reaching any reboot request. The corrected host packer checked its entry point and issued exactly one boot request in the authorized session. [First packaging attempt](results/stock-boot-packaging-check.log) · [Boot requests](results/stock-boot.jsonl)

For the cold stock boot, the accept checks saw `standby`, zero nozzle and bed targets and an empty Moonraker queue. The preflight missed the separate ACE dryer target. The Filament page exposed a running dryer, and the subsequent MMU GET reported `drying` and a 45 °C target. Sampling stopped after the single top-level navigation tap. The recorded reads cannot establish when drying started. The new shared preflight queried the same source and refused with this dryer active. [Reusable preflight](reboot-preflight.sh)

K3SysUi's kernel start time was 29.37 s after boot. The first successful SSH check recorded uptime 48.91 s, and a usable stock Home capture was taken by 72.22 s. The exact first-frame timestamp remains unknown. [Boot uptime](results/stock-boot-post.log) · [Stock Home](results/stock-cold-home.png) · [Stock Filament](results/stock-filament.png)

Restoration used `sh app.sh start`. The same stock process was paused, one deployed `main.py` held the touch grab, and Home was verified on the active DRM buffer. The one-time marker was consumed. The lock was released without a second reboot. [Restore check](results/stock-live-restore.jsonl) · [Restored Home](results/stock-cold-restored-home.png)
