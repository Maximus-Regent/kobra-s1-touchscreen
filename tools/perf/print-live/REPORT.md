| Metric | Before | After | How measured |
| --- | ---: | ---: | --- |
| Host flush pixels/s, 1 Hz feed | 6,156 | 4,320 | Paired ABBA, 100 virtual seconds per run, partial LVGL flush rectangles |
| Host flush pixels/s, 4 Hz feed | 7,725 | 5,658 | Paired ABBA, identical synthetic telemetry and native LVGL |
| Host progress row flush pixels, 4 Hz, 100 s total | 61,758 | 11,048 | Rectangles wholly inside y 326–380, including the ACE accent recolor |
| Host CPU ms per virtual second, 1 Hz feed | 1.724–2.820 | 0.574–0.616 | Paired ABBA, Linux process CPU, Print entry through hidden-view preparation |
| Host CPU ms per virtual second, 4 Hz feed | 2.254–2.397 | 0.561–0.722 | Paired ABBA, Linux process CPU, excluding fixture payload creation |
| Host instructions for one live update | 3,227,060 | 2,437,786 | perf-lab PARTIAL `live.tick`, three Callgrind runs per build, median, −24.5% |
| Host full-screen redraws after entering Print | 0 | 0 | Measured in both host cadences |
| Panel UI CPU mean / p95 at +10 → 0 | 1.83–1.86% / 2.99% | 1.85–1.87% / 2.99–3.98% | Paired ABAB, two 90 s arms per priority, same candidate |
| Panel gklib CPU mean at +10 → 0 | 7.90–7.96% | 8.26–8.40% | Per-arm `/proc` process CPU with gklib at −5 |
| Panel flush pixels/s at +10 → 0 | 3,895–4,310 | 3,873–4,257 | Native LVGL flush rectangles in the CPU windows |
| Panel press feedback, median and p95 | Unpaired | Unmeasured | One old-build sample at 20.06 ms. The lead assigned further touch work elsewhere. |
| Panel gklib involuntary context switches | 968 / 333 | 3,390 / 3,773 | Main-thread `/proc/<pid>/status` count per arm |
| Panel C wake-probe p99 / max | 1.127–1.153 / 4.649–5.614 ms | 1.041–1.155 / 3.735–4.301 ms | 5 ms monotonic sleep loop at nice −5, 0.548–0.556% CPU |
| Panel read-only Moonraker RTT median / p95 | 206–230 / 339–363 ms | 195–227 / 374–409 ms | One allowlisted query per second, upstream timing through :7199 |

Host results use the 18:47 full KMS integration source `e88c9a5687bf4d1ab43f9f9de9ee7e306cc6c542276d6205075e83eebffa5538` with headless partial rendering. The panel bundle used one candidate based on 18:23 ordered-evdev `12b8b52602cea39c1eb0494b47e2e87b1a0ca8fc3f64e6daf13c9d00b63126de` for all four 90-second scheduling arms. The original old-versus-new panel comparison ended before it collected a matched pair. The panel pixel and CPU figures above compare priority settings for the same candidate.

## Print screen

The existing 400 ms tick limits slow-field updates to about 2.5 Hz. The print screen reuses its last telemetry snapshot between publications, checks new display values at their existing precision, and caches ETA calculations by their inputs. Nozzle and bed readings use integer degrees, speed and progress use integer percentages, and elapsed-time estimates use minutes. The live fields wait while a finger is down, and the Tune backdrop stays frozen while the dialog is open.

The progress fill keeps the motion spec’s 3 px step and exact endpoints. A width change invalidates the interval spanning the two positions of the rounded cap. The usual fill rectangle narrowed from 231–258 px to 14 px wide in the 4 Hz replay. The white marker uses its own LVGL object and the old/new marker regions. Color changes still repaint the filled segment. Temperature, layer, ETA subtitle and percent labels size to their text, with the existing right edges for right-aligned fields. A full initial host-frame comparison found 60 differing pixels, all within the progress fill’s antialiased edges.

The structural pass tracks the job, paused state, pending action, ACE slot appearance and relevant metadata. Each host replay rebuilt the visible title, filament region and feed control once at the synthetic gate switch. The spool ring is static between those visible changes. Hidden screens skip the prebuild and refresh pass while printing or paused. Explicit navigation refreshes the destination before activation. The first Menu visit can pay the Home build cost if the app starts mid-print. The 18:47 tree ships `turntable.py`; the application has yet to call it. When Home starts using it, gate auto-rotation and frame preparation on the same active-state check, including when the user opens Menu during printing.

At 4 Hz the candidate wrote 47 nozzle readings, 28 bed readings, eight layer labels, four progress percentages, two remaining-time readings and one speed subtitle in 100 virtual seconds. It also updated the top-bar clock twice. The baseline did additional work building and refreshing hidden screens. The host CPU comparison includes that work. The host clock and renderer are deterministic, with no panel rotation, touch device, network worker scheduling or KMS scanout. Treat the CPU numbers as relative host costs.

## Fixture and verification

- The fixture starts mid-print with a 2,460 s estimate, 180 layers, fractional thermal noise, three fan speeds, ACE dryer and tool transitions, and deterministic 250 ms updates. `print_duration`, byte progress and file metadata feed the app’s real ETA calculation. Fan values are available to consumers of the fake feed. The Print design displays the current slot and filament, temperatures, progress, layer, speed and ETA. [Klipper subscription cadence](https://github.com/Klipper3d/klipper/blob/master/klippy/webhooks.py) · [Moonraker status notifications](https://moonraker.readthedocs.io/en/latest/external_api/jsonrpc_notifications/)
- The moonclient track added `KOBRA_FAKE_LIVE_PRINT=1` to both shared fake proxies. In this mode legacy HTTP object queries and WebSocket snapshots and deltas use the same fixture. `check_proxy.sh` verifies both transports against an unreachable upstream and exercises filtering and cadence. All commands are handled locally by the proxy.
- `measure_host.py app --verify` drove native LVGL and verified zero flush area from unchanged rounded temperatures, a bar advance under 40 px of horizontal invalidation, reverse-progress cleanup, an unchanged Tune backdrop, and pause and resume.
- `PATCH-INTEG.diff` applies at fuzz zero to the 18:47 full KMS READY base. The app patch touches `main.py` only. The fixture, measurements and runner live in this track. Shared transport changes belong to moonclient.

## Scheduling

Keep SCHED_OTHER nice `+10` as the print baseline and keep inherited I/O priority. Sustained nice `0` raised gklib involuntary switches by 2,422 and 3,440 in the two pairs, about 5.5× pooled, and raised Moonraker p95 by 46.9 and 34.8 ms. Wake-probe p99 changed by +0.002 and −0.086 ms, wake maxima fell, and gklib CPU rose by 0.30 and 0.50 percentage points. The readable GoKlipper log had zero new timing warnings. MCU retransmits and stalled bytes stayed zero with smoothed RTT at 1 ms. `/proc/<gklib pid>/schedstat` was absent. This evidence supports rejecting sustained nice `0` during printing. Nice `+5` was unmeasured. The panel reports `mq-deadline` for eMMC, and the shell exposes no `ionice` executable. [Kernel scheduling report](../kernel/REPORT.md)

All four CPU windows had 90 one-second samples. The deadline triggered after the fourth arm’s sample and app shutdown, before the runner’s success marker. The runner verified exactly one deployed app during restoration and minimum observed MemAvailable was 70,628 KiB. The final deadline status was 130. [Panel trace](evidence/panel/runner.log)

The panel sampler verifies all five Python Moonraker workers stay at nice `+19`. The native LVGL render thread inherits the UI main priority, so the pair measures the foreground render path. The wake probe runs at nice `−5` with one calibrated interval across all arms. Its wake overshoot includes timer and scheduling latency. The sampler also captures gklib voluntary and involuntary switch counts, before and after snapshots of `mcu`, `system_stats` and `toolhead`, and timing errors appended to readable Klipper logs during each arm. The proxy serves the application synthetic state and forwards only the specific read-only diagnostic queries. These measurements cover the fake-load scenario with the real Klipper host idle. A real job adds motion planning and MCU timing demand.

The first hold restored and verified the single deployed app after the harness misclassified an LVGL renderer thread. The 2, 2.5, 3 and 4 ms wake-probe calibration results were 1.017%, 0.837%, 0.744% and 0.538% ARM CPU. The second hold captured 32 steady-state seconds on the old build at +10. The `rp.py` drag-out opened Tune after one press, so the harness stopped and verified restoration again. That hold validated the five-worker check and a 5 ms wake probe at 0.540% CPU, within the lead’s 0.6% fallback. Both holds ended before any nice 0 samples. The lead authorized a final scheduling-only retry with a fixed 5 ms wake interval and zero touch injection. [First hold trace](evidence/panel-first-hold/runner.log) · [Second hold trace](evidence/panel-second-hold/runner.log)

## Dynamic interaction priority

`PATCH-NICE.diff` applies at zero fuzz to `integ/stack/L8-pre-kms/app` with `kms-tune/PATCH-INTEG.diff` applied. The supervisor exports its existing `UI_NICE=10`. Known idle print states use nice `0` regardless of the dryer. Printing, paused, and unknown or stale status use the base priority. The interaction boost is off by default. `KOBRA_DYNAMIC_NICE=1` opts in to the tested boost. Only input or a view transition can begin a print boost. Input and rendered frames can extend it within a 550 ms tail and a 1.85 s rolling 10 s allocation. An independent watchdog handles expiry if the main loop is waiting or still drawing. The planning margins leave time for the watchdog and the priority syscall to run. Only the main TID and native tasks created during LVGL setup are selected; Python and pre-existing native tasks are excluded, and task start times guard against TID reuse.

The host tests exercised idle/active/stale states, the opt-in flag, target TIDs, independent expiry, permission-failure rollback, and continuous input. The largest simulated rolling window used 1.860 s. The exact extracted archive also ran both arms under isolated Python using the headless LVGL display, a four-second proxy start delay, first Print flush and PID readiness, real press and release paints, and a fake panel lock. [Host policy checks](evidence/host-nice-checks.log)

The panel captured one complete 70.3 s pair on the same L8+KMS-tune candidate with the boost disabled and enabled. Each arm ran seven paint-only bursts using the real Tune press and release callbacks, without evdev writes or button actions. Readiness matched a Print `REFR_READY` to the same page’s confirmed KMS completion. During each boost only the main and LVGL renderer TIDs changed, and all six Moonraker workers stayed at nice `+19`. Frame times cover `REFR_START` to `REFR_READY`. [Panel evidence](evidence/nice-panel/)

| Metric | Static +10 | +10 with opt-in boost to 0 |
| --- | ---: | ---: |
| gklib involuntary context switches | 591 | 1,494 |
| gklib voluntary context switches | 3,645 | 8,748 |
| gklib CPU mean | 8.31% | 8.16% |
| UI CPU mean / p95 with bursts | 4.89% / 12.94% | 5.05% / 9.96% |
| Moonraker upstream RTT median / p95 | 246.92 / 326.49 ms | 194.19 / 356.66 ms |
| C wake-probe p50 / p99 / max | 0.079 / 1.401 / 6.143 ms | 0.078 / 1.252 / 7.944 ms |
| UI frame p95 in matched burst windows | 21.78 ms, 135 frames | 12.14 ms, 132 frames |
| UI frame p95 among actual boosted frames | — | 11.18 ms, 127 frames |
| Peak observed boost duration per rolling 10 s | 0 s | 1.856 s |

The readable GoKlipper log had zero new timing warnings. MCU retransmits and stalled bytes stayed zero. The second pair was skipped after the harness treated a fake-proxy `BrokenPipeError` as fatal, after both first-pair sampling windows completed. The proxy now treats a disconnected peer as a closed request. The runner verified one deployed app after restoration, and the minimum observed MemAvailable was 68,456 KiB. The final patch defaults to static print priority because gklib preemptions and RTT p95 rose in the measured pair. The optional `+5` variant remains unmeasured.

dynamic boost: gklib invol. switches +903 (+153%), RTT median −52.7 ms / p95 +30.2 ms, UI p95 during boost 11.18 ms

## Opus follow-up, findings 4 and 5

`PATCH-NICE-REBASE.diff` is based on `L8-kms-idle-noflash-memgate-scaler/app`. The base manifest and reverse dry-run confirmed the scaler delta was already present. The rebased patch applies with zero fuzz and preserves NOFLASH's Moonraker readiness path. The Moonclient MMU delta also dry-applies on top.

The WebSocket subscription keeps `idle_timeout.state`, `mmu.action`, and heater targets available on every view. It subscribes to additional heater targets only after firmware advertises the heaters. The app lowers UI priority before dispatching local start, motion, heat, and filament commands. Pending starts, queued or running jobs, and a one-second status handoff after a job response keep priority at `+10`. A known idle status with all heater targets at zero can use nice `0`. Missing or stale telemetry uses `+10`. The interaction boost stays opt-in and is limited to the printing or paused state. This check uses the activity fields the firmware exposes. [Klipper status fields](https://www.klipper3d.org/Status_Reference.html) · [MMU action fields](https://moggieuk.github.io/Happy-Hare-Doc/Reference-Printer-Variables/)

The first frame now refreshes the foreground TID set and applies the current policy to each owned task. This includes native tasks launched late in startup, while the Moonraker, thumbnail and watchdog workers stay outside that set. The host audit ran the extracted archive under isolated Python with native LVGL, a loopback Moonraker connection, and real Linux `getpriority` readings. The main TID, one native LVGL TID, and two native startup test TIDs all followed the policy in 31 cases. Six Moonraker workers and one thumbnail worker stayed at `+19`, and an excluded native thread and a separate process retained their initial nice levels. The host check used a simulated display backend. [Host policy table and TID audit](evidence/nice-rebase-host.log)

## Printmode follow-up

The final L15 patch, activity table, host replay and memory breakdown are in the [Printmode report](PRINTMODE.md).
