# Kobra S1 stock load

## Method

The printer has one ARM core, 217,880 KiB of RAM, and no swap. Each main condition uses four `/proc` snapshots across approximately 63 seconds. CPU percentages are shares of the whole core. The report uses per-process and per-thread user and system ticks, scheduler policy and nice, PSS, private memory, system and task context switches, and per-source interrupt counts. CPU spread is the range across three adjacent 21-second intervals. PSS apportions shared pages. Private dirty pages and the system's `MemAvailable` are more useful than RSS when planning the image-cache budget.

The paired windows use the same printer and panel slot. In the service trials, each small daemon is paused for its own 21-second before/after pair and resumed immediately. The USB camera trial uses full 63-second windows. These load probes add a small amount of sampling work. Short-lived children can fall between snapshots, so the tables show a supervisor's reaped child CPU separately where available. The CPU time for `ksoftirqd` can overlap system IRQ accounting.

## Observed load

The first observational window ran during the design track's panel slot. It establishes process identities and the order of magnitude. The guarded comparisons supply the baseline for intervention estimates. [Observation data](results/deployed-observation.md)

The stock-on observations preceded the lead's recovery reboot for separate kernel faults. The retirement, camera and Moonraker gain estimates come from the following clean boot and use only comparisons within that slot.

| Consumer | CPU | RSS | Role |
|---|---:|---:|---|
| Moonraker | 8.15% | 32.89 MiB | G-code and job control API, UI state, file and history APIs, ACE integration |
| `gklib` | 7.94% | 12.14 MiB | GoKlipper host and timing. The ten observed threads ran at nice −5. |
| Design track UI | 6.83% | 25.35 MiB | Other track's touchscreen test copy |
| `kworker/u3:0-uvcvideo` | 4.95% | — | High-priority USB camera work. PID 1367 was the other worker in this pool. |
| `mjpg_streamer` | 1.62% | 8.30 MiB | Continuous 1280×720 MJPEG capture from USB `/dev/video10`, serving port 8080 |
| `gkapi` | 0.41% | 9.49 MiB | Stock service owns the internal MQTT listener on 2883 and the vendor ports 71, 9883, 18086 and 18910 |
| `rinkhals-web` | 0.36% | 4.54 MiB | Rinkhals system and app-management portal on 8090 |
| mDNS responder | 0.20% | 6.84 MiB | `.local` discovery on UDP 5353. The Hostname & DNS app also runs a separate DHCP watchdog. |
| `K3SysUi` | 0.00% | 34.18 MiB | Paused stock UI. Its private dirty allocation measured 31.22 MiB and PSS measured 32.62 MiB. |

The IRQ at 57 is `xhci-hcd:usb1`; it also services non-camera USB devices. `rga2`, `rkisp_hw`, `rkcifhw`, `rkvenc`, and the NPU have separate IRQs. The `vmcu` stock vision thread measured 0.07%; `vsys`, `vpss`, `vrga`, `vrgn` and `vlog` were blocked and recorded 0.00% in this window. `RTW_XMIT_THREAD`, `RTW_RECV_THREAD`, `RTW_CMD_THREAD` and `RTWHALXT` belong to the Realtek Wi-Fi stack. No kernel worker or driver settings were changed. [Rinkhals FAQ](../../rk/docs_docs_faq.md)

The controlled stock-on window ran the normal deployed app at brightness 255 for 64.4 seconds. It used **1.57% UI CPU**, **3.25% Moonraker CPU**, **9.19% GoKlipper CPU**, **6.01% UVC worker CPU**, and **1.87% camera user-space CPU**. The camera monitor added another **1.72% in reaped children**. Its shell mostly slept while short-lived `v4l2-ctl` and state-query commands did the work. System idle was 26.76%, softirq was 0.86%, and the system recorded 3,357 context switches/s and 1,998 interrupts/s. Moonraker observed zero WebSockets and logged 50 Kobra state conversions in that window. [Controlled stock-on window](results/profile.md)

Three stock-on trials hit the shared 60 MiB floor. The harness stopped the fake-API comparison, the camera control window before touching capture, and the first retirement preflight before signalling K3SysUi. In each case the deployed app and its exclusive touch grab were verified before release. The incomplete windows are excluded from gain estimates. [First profile log](results/profile.log) · [Camera attempt log](results/camera-recovery.log) · [Retirement preflight log](results/k3-first-attempt.log)

| Smaller service | Idle CPU | RSS / PSS | Effect of stopping |
|---|---:|---:|---|
| `gkapi` | 0.47% | 9.22 / 9.22 MiB | Interrupts the local stock MQTT job path and the vendor app endpoints. This printer is in LAN mode. |
| Rinkhals Web | 0.49% | 4.70 / 4.70 MiB | Removes the Rinkhals portal and its app-management interface on port 8090. |
| mDNS responder | 0.20% | 6.84 / 4.41 MiB | Removes `.local` discovery. Stopping the entire Hostname & DNS app also disables its separate DHCP-hostname watchdog. |
| Fluidd / Mainsail | 0.02% / 0.00% | 0.72 / 0.22 and 0.68 / 0.22 MiB | Removes the selected web UI. This Mainsail instance also had a `socat` relay on port 80, using 0.37 MiB PSS. |

These footprints come from the controlled deployed-app window. A process pause can demonstrate lost functionality and idle CPU cost. It retains resident memory, so any eventual memory saving from disabling these services needs a termination measurement.

### Small-service pause and resume

In a later stock-on slot, each service got its own adjacent 21-second control and paused window with the deployed UI. A direct resume ran at the end of the window. An independent timer would resume the same PID and start time after 35 seconds if the runner stopped first. The harness resumed all five original processes. [CPU and memory deltas](results/tail.md) · [Endpoint and resume checks](results/tail.log)

| Target | Process CPU before → paused | PSS before → paused | Observed effect |
|---|---:|---:|---|
| Rinkhals Web | 0.00% → 0.00% | 6.30 → 6.30 MiB | Process paused and resumed. The port 8090 HTTP probe gave no usable baseline response, so this trial could not verify the portal loss. |
| Fluidd lighttpd | 0.00% → 0.00% | 0.70 → 0.70 MiB | HTTP 200 before pause, timed out during it, returned 200 after resume. |
| Mainsail lighttpd | 0.00% → 0.00% | 0.52 → 0.51 MiB | HTTP 200 before pause, timed out during it, returned 200 after resume. Port 80 `socat` stayed resident. |
| mDNS responder | 0.30% → 0.00% | 4.42 → 4.42 MiB | `.local` lookup lost its response and recovered after resume. The DHCP watchdog stayed running. |
| `gkapi` | 1.04% → 0.00% | 10.94 → 10.99 MiB | Idle Moonraker reads kept responding. LAN print commands rely on this daemon's MQTT path, so the trial left that path unexercised. |

The tiny CPU readings are process-level costs from that slot. `SIGSTOP` retained memory, and the measured system memory variation does not establish a RAM gain for these five actions.

## Moonraker attribution

The UI issues one `printer/objects/query` per second. It requests print state, both progress sources, temperatures and targets, speed factor, firmware state, homing and ACE. It polls chamber-light status about every five seconds. Every 30 seconds it lists G-code files, reads five history entries, scans for `.gcode.3mf` locally, and queries `ifconfig` and `iw`. Files navigation also requests refresh. Metadata is fetched on a separate worker when the UI needs it.

The camera monitor independently calls `printer/objects/query?print_stats` and enumerates video devices every five seconds while idle. `kobra.py` patches GoKlipper query results and subscription updates. Converting a print state emits a log entry. `mmu_ace.py` subscribes internally to `filament_hub` and builds the synthetic ACE fields used by the UI. Subscriptions can keep Moonraker busy even with no external WebSocket clients. At initial inspection the server reported zero external WebSockets. [Kobra component](../../rk/files_4-apps_home_rinkhals_apps_40-moonraker_kobra.py) · [ACE component](../../rk/files_4-apps_home_rinkhals_apps_40-moonraker_mmu_ace.py)

`PATCH.diff` introduces a two-second poll only when the firmware is ready, no job or dryer is active, and the heaters have zero targets and are cool. Online faults, active or paused prints, busy operations, and panel control requests use the one-second cadence. A control request wakes the polling thread. Light and network use wall-time deadlines and files retain their existing roughly 30-second timer. The five-second light target lands on the next status tick, so light checks can be about six seconds apart at idle. An externally initiated print or fault on a cool idle printer can take up to one additional second to appear. The current app does not tell `moon.py` when the screen dims. A dim-specific policy would require a small integration change in `main.py` and an immediate wake poll.

The two baseline forwards bracket the candidate. Each used the same baseline UI, warmed Home screen, local fake proxy and restored camera, with K3SysUi absent and zero reported WebSockets. The raw process samples showed all three test UIs at **nice +19** because BusyBox `renice -n` added to their inherited priority. The real app normally uses +10. The matched comparison remains useful for the poll-rate effect. The supplied runner now launches from nice 0, applies the requested increment once, and verifies the resulting value.

| 63-second arm | UI status GETs | Moonraker CPU | 21-second spread | UI CPU | Moonraker PSS |
|---|---:|---:|---:|---:|---:|
| Baseline A | 58 | 9.95% | 9.71–10.12% | 2.07% | 31.71 MiB |
| Two-second idle cadence | 31 | 7.51% | 6.89–8.36% | 1.83% | 31.69 MiB |
| Baseline A2 | 60 | 9.88% | 9.31–10.49% | 2.12% | 31.69 MiB |

The patch saved **2.37–2.44 percentage points of whole-core Moonraker CPU**, about **24% of its sampled idle load**. It also reduced Kobra state conversion log messages from 142–148 to 88. Memory remained in the same range. [Process summary](results/k3.md) · [GET and log counts](results/k3.log)

Immediately after A2, the same UI process sent 60 status queries, 12 light queries, two file lists and two history requests as before. The fake proxy served them from its recent cache without forwarding them. Real Moonraker fell from **9.88% to 4.05% CPU** and from **148 to 26** logged state conversions. This isolates **5.83 percentage points, about 59% of Moonraker CPU** in A2, to the UI's forwarded reads. The residual includes Rinkhals and GoKlipper status traffic, the camera monitor and housekeeping. The test did not separately instrument the server's internal components. The local cached arm is an attribution control and serves stale data by design. [Matched A2 and cached windows](results/k3.md) · [Endpoint counts](results/k3.log)

The fake proxy's dedicated thread used 1.29–1.31% of the core in baseline-forward arms, 0.83% in the two-second arm and 0.64% in the cached arm. Those samples belong to the harness, separate from Moonraker CPU. The paired slot had one app and one fake proxy, and the server reported zero WebSockets. Moonraker's 15.7% in the lead's earlier mixed-workload snapshot cannot be allocated with this comparison. Use the measured 5.83-point app contribution for this reproducible idle case. [Per-thread samples](results/k3.md)

For a follow-up WebSocket test, verify the initial full status and per-field delta merge, reconnect and shutdown, `mmu` and `mmu_machine` synthetic fields, layer information, and fault wakeups. Use the narrowest supported field set. A continuous subscription can increase Moonraker update frequency when temperatures fluctuate. Scope the result to a same-slot A/B against the HTTP client. Grouping every UI action around a WebSocket rewrite adds risk while the HTTP contribution is still being measured.

Potential upstream savings include moving the state-conversion INFO log to state transitions, and returning early from the MMU patcher when a non-subscription query requests neither `mmu` nor `mmu_machine`. The current patcher calls `asdict(self.ace_controller.get_status())` before filtering by requested object. That constructs the complete gate and machine status even on the request layer where the caller explicitly passes `requested=()`. These changes require a separate Rinkhals review of the subscription diff cache and print-state transitions. [Kobra query patch](../../rk/files_4-apps_home_rinkhals_apps_40-moonraker_kobra.py) · [MMU status patcher](../../rk/files_4-apps_home_rinkhals_apps_40-moonraker_mmu_ace.py)

## Dependencies and restore

- The Rinkhals camera monitor's supported **Stop** operation launches `gkcam`. An isolated capture-off trial instead pauses the monitor, gracefully terminates `mjpg_streamer`, then restarts the original executable with matching arguments and priority. A JPEG read verifies recovery. The USB and IRQ readings account for the full capture path. The installed app offers 640×480, 960×720 and 1280×720 resolutions for this camera. Its Camera 0 `Anycubic` setting hands off to stock capture. The stock Anycubic app, AI features and native timelapse use the stock camera path. Rinkhals dashboards and Moonraker clients use the configured MJPEG stream. The loaded Moonraker components included `webcam` and no `timelapse` component. [Rinkhals settings](RINKHALS-CONFIG.md)
- `gkapi` is part of the local job path. In LAN mode the installed Rinkhals Kobra component uses MQTT for print start and cancel, and `gkapi` owns the internal MQTT listener. An idle read can remain healthy even if job commands would time out. Keep this daemon for Orca and the touchscreen's Moonraker workflow. [Rinkhals MQTT docs](../../rk/docs_docs_firmware_mqtt.md)
- The Wi-Fi supplicant and both `udhcpc` processes were already children of init while stock UI was stopped. K3SysUi brings them up at boot, so the stock UI must run long enough for fresh setup. The owner subsequently approved retirement by default. The L17 delta records the same-boot Wi-Fi handoff before retirement, requires the custom app's KMS Home frame, and guards stock-screen recovery with fresh printer and ACE checks. [Retirement implementation](retirement/README.md)

### Stock UI retirement on clean boot

At standby, the lead-authorized trial matched the paused K3SysUi's command, process name and kernel start time before signalling it. RSS was **32.43 MiB**, PSS **30.90 MiB**, and unique resident memory (USS) **29.84 MiB**, including **23.85 MiB** private dirty. `MemAvailable` rose from **81,556 to 106,348 KiB**, a **24.21 MiB** immediate gain. The measured gain was close to its private dirty memory because some resident clean pages were already reclaimable. The original stock-on baseline recorded zero K3SysUi CPU. [Retirement and health log](results/k3.log)

At 300.7 seconds `MemAvailable` was 107,884 KiB, **25.71 MiB** over the pre-exit reading. Wi-Fi stayed associated with the same IPv4 address. The WLAN DHCP client and supplicant kept their PIDs, and a fresh SSH connection succeeded. Moonraker and GoKlipper stayed ready, all four ACE slots were readable, mDNS answered for the local hostname, the camera returned valid JPEG data, and the same sole deployed screen process stayed up. The five-minute window demonstrated DHCP-process continuity. A lease renewal, a Wi-Fi rejoin, and a live print were outside this trial. [Health log](results/k3.log) · [Fresh SSH check](results/k3-ssh.log)

### Camera capture on, off, and restored

Each window ran for about 63 seconds with the same dimmed deployed UI at brightness 70. K3SysUi was absent in all three windows. Stopping `mjpg_streamer` and pausing its monitor increased median `MemAvailable` by **7.66–8.23 MiB** and increased whole-system idle by **11.94–15.44 percentage points** relative to the two camera-on windows. The monitor stayed resident. Its CPU and its reaped children dropped to zero. The original capture command was relaunched, the monitor was resumed, and a JPEG response was verified. [Stockless CPU, threads and interrupt deltas](results/k3.md) · [Restore log](results/k3.log)

| Metric | Camera on | Camera off | Camera restored |
|---|---:|---:|---:|
| Whole-core idle | 42.54% | 54.48% | 39.04% |
| Median `MemAvailable` | 105.32 MiB | 112.98 MiB | 104.75 MiB |
| `mjpg_streamer` CPU | 1.79% | 0.00% | 1.82% |
| Camera monitor and reaped children | 1.56% | 0.00% | 1.69% |
| USB xHCI interrupts/s | 447.28 | 12.38 | 442.73 |
| Whole-core softirq | 0.52% | 0.41% | 9.27% |
| System context switches/s | 2,746.7 | 2,419.7 | 2,869.5 |
| Moonraker CPU | 9.61% | 7.99% | 10.69% |
| Logged state conversions | 166 | 140 | 164 |

The nice −20 UVC workers ran at 5.41% before the stop and reached 0.00% with capture off. IRQ 57 tracked USB capture strongly. Whole-core softirq varied substantially between the camera-on windows, so the measured idle change is a bracket for this slot. The independent monitor issued about 12 status reads per window. The fall in conversion messages after pausing it was consistent with the monitor traversing multiple state-patching layers. `gklib` remained running at nice −5 throughout.

For camera-on users, a Rinkhals follow-up could replace periodic video device scans with a hotplug event and query printer state only when capture needs to change. The present monitor's reaped children used about 1.5–1.7% of the core with the camera on. This work is separate from continuous stream and UVC capture costs.

### Display and interaction

In the matched stockless control, the bright test UI consumed 2.07–2.12% CPU. At brightness 70 the baseline UI used 2.17% and still issued 61 status requests in 63 seconds. Moonraker used 9.66% while dimmed, within the bright control's shorter-window spread. The present dim setting changes the backlight and leaves app polling active. The first interaction copy timed out before publishing its test PID. The later stock-on retry used the corrected launcher, verified the requested niceness, and completed both windows. [Stockless display traces](results/k3.md) · [Stock-on interaction traces](results/tail.md)

The matched interaction windows used the same warmed copy and fake proxy. The injector cycled Filament, Files, Controls and Home. In each arm it wrote 63 taps including warm-up. The proxy saw 64 status queries and 15 file-list and history requests during each 63-second sample. The idle arms saw only two file list and history reads each. Repeated Files navigation is a separate load source. Coalescing closely spaced Files refreshes while preserving manual refresh and external file discovery is a follow-up opportunity. A framebuffer latency measurement was outside this run. [Input and request counts](results/tail.log)

| Stock-on interaction metric | UI nice +10 | UI nice 0 |
|---|---:|---:|
| UI process CPU | 13.31% | 13.35% |
| UI main-thread CPU | 8.19% | 8.26% |
| Next busiest Python worker | 3.39% | 3.39% |
| Moonraker CPU | 14.70% | 14.52% |
| `gklib` CPU, at nice −5 in both | 8.01% | 8.19% |
| `gklib` involuntary switches/s | 40.7 | 127.2 |
| System context switches/s | 2,836.7 | 3,193.2 |
| Softirq CPU | 6.83% | 7.83% |
| Median `MemAvailable` | 68.04 MiB | 68.00 MiB |

The UI used nearly identical CPU at the two priorities, while GoKlipper involuntary switches tripled at nice 0. That supports retaining the current priority. Stop/restart and temporary pauses left the real printer at standby. [Matched interaction samples](results/tail.md)

The bench track's locked baseline supplies separate interaction evidence. Across its 28 measured non-idle phases, a combined **69.0 seconds**, the UI averaged **5.68%** CPU, Moonraker **8.21%**, `gklib` **7.85%** and the camera streamer **1.70%**. The framebuffer sampler itself used **8.39%**. These phases include navigation, Files, dialogs, hold and swipe gestures, and fake live updates. They represent sampled bursts with a different workload and sampler, so they are context for interaction load. The stockload gain estimates above use the dedicated adjacent windows. [Bench raw phases](../bench/results/fix1-paired/A/external.json) · [Bench method and breakdown](../bench/results/fix1-paired/A/SUMMARY.md)

### Recovery

The camera and monitor were back before the Moonraker arms. The test UI and proxy exited. On the requested stockless restart, the installed supervisor started, but its deployed `main.py` and exclusive-touch checks timed out after 155 seconds without K3SysUi. The lead performed the agreed restoring reboot. A fresh check verified K3SysUi paused, exactly one deployed `main.py` with the exclusive touch grab, a valid camera JPEG and Moonraker standby. Pair any retirement option with the supervisor change and a full boot/restart test. [Initial restore log](results/k3.log) · [Post-reboot verification](results/k3-reboot-restore.log)

The final stock-on slot verified one deployed `main.py` with its exclusive touch grab, recorded 74,012 KiB available memory, and released the lock. All five paused services resumed before the interaction pair. The final runner exited successfully and cleaned its staged copies. [Final slot log](results/tail.log)

## Recommended plan

### A — Safe to ship now

- Ship the smaller HTTP change in `PATCH.diff` for ready, cool idle operation. It saved about 2.4 points of the core in the paired test. Active and uncertain states stay at one-second cadence. A print or fault originating away from the screen can take up to one additional second to show up while the printer is cool and idle.
- Integrate default-on stock UI retirement with the same-boot startup fix and the Offline reboot removal, pending the lead's cold-boot and warm-restart panel verification. The stockless trial freed 24.2 MiB immediately and still showed 25.7 MiB extra at five minutes. [Panel verification plan](retirement/PANEL-PLAN.md)

### B — Owner choice

- Offer camera capture off when unused. This produced the largest measured CPU gain and freed another 7.7–8.2 MiB of usable memory. Turning capture off removes live view and any capture-dependent features. The installed Rinkhals app can reduce resolution or hand capture to Anycubic. Always-off and on-demand modes need a separate camera lifecycle implementation that controls both streamers.
- Keep whichever web dashboard and discovery options people use. Disabling the second dashboard frees only a fraction of a MiB in private memory. Rinkhals Web and mDNS each use several MiB of PSS; remove them only if the portal or `.local` discovery is dispensable.

### C — Don't ship

- Preserve `gklib`, `gkapi`, the Wi-Fi/DHCP processes and their kernel drivers. Keep the stock vision and USB drivers intact. The expensive UVC kernel activity went away when capture closed its device.
- Keep the UI at nice +10 for printing and unknown states. GoKlipper ran at nice −5 across its observed threads. The print-live track's separate, matched 90-second arms found sustained nice 0 increased GoKlipper involuntary switches about 5.5× pooled and increased Moonraker p95 by 34.8–46.9 ms. The real print engine was idle during that fake-load test. Keep +10 as the release default. Lowering the camera's user-space nice affects its streamer, leaving kernel UVC work and xHCI interrupts active. [Print-live scheduling report](../print-live/REPORT.md)
- Keep the WebSocket change out of this patch. Prove the reconnect path, ACE changes and end-of-print semantics in a separate measurement before adopting subscription delivery.

## Artifacts

- [PATCH.diff](PATCH.diff) applies only to `moon.py` against `perf/baseline`.
- [SUPERVISOR.diff](SUPERVISOR.diff) proposes the same-boot supervisor change.
- [RINKHALS-CONFIG.md](RINKHALS-CONFIG.md) describes the settings exposed by this installed build.
- [run.sh](run.sh), [runner.py](runner.py), [sample.py](sample.py), and [summarize.py](summarize.py) collect and interpret the paired windows. The test UI has its own `/tmp/stockload/app.pid`, log, and flash-backed thumbnail cache. All test interaction runs through localhost port 7199. The proxy forwards allowlisted GETs and handles mutation requests locally.
