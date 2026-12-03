| Metric | Before | After | How measured |
| --- | --- | --- | --- |
| Moonraker CPU, Home | 8.33–8.57% | 2.67% | Paired panel, old Home bracket vs WebSocket, 30 seconds per arm |
| UI CPU, Home | 2.17–2.20% | 1.13% | Same hold, UI at nice +10 |
| gklib CPU, Home | 7.87–7.90% | 7.67% | Same hold, K3SysUi paused and camera on |
| Fake proxy CPU, Home | 1.70–1.73% | 0.90% | Same hold, separate proxy process |
| Moonraker CPU, print status | 8.43% | 2.60% | Paired panel, fake mid-print overlay and real idle upstream |
| UI CPU, print status | 2.13% | 1.23% | Same hold, UI at nice +10 |
| gklib CPU, print status | 8.03% | 7.73% | Same hold, real printer in standby |
| Fake proxy CPU, print status | 1.80% | 1.17% | Same hold, separate proxy process |
| Forwarded HTTP GETs, each 30-second Home or print arm | 38 | 0 | Same hold, proxy counters after startup and screen settling |
| Moonraker CPU with status forwards paused | 8.33–8.57% | 3.27% | Same old Home PID and cadence, proxy serves cached status |
| Moonraker CPU with every UI forward paused | 8.33–8.57% | 2.33% | Same old Home PID and cadence, proxy serves cached replies |

CPU percentages are shares of one core. Full interval means, 1-second median and p95, counts, and raw samples are available together. [Summary](results/panel-summary.md) · [Raw samples](results/panel.jsonl)

Home UI CPU reached 1.13%, just above the 1% speed target on the frozen measurement base. The fake print-status run exercised a stationary screen while the real printer idled. Live-print and final L4 panel CPU remain unmeasured.

## Moonraker attribution

The old Home UI sent 30 broad status, six light, one file-list, and one history GET per 30-second arm. Suppressing just the status forwards saved **5.07–5.30 percentage points** of whole-core Moonraker CPU, about **51–53 ms per broad status GET** including the Kobra and ACE processing it invokes. Suppressing all forwards saved **6.00–6.23 points**, roughly **72–73%** of the measured old Home Moonraker load. The added light, file, and history category accounted for about **0.93 points** as a group. The old app kept its PID and request cadence through both controls, so this difference comes from the forwarded work. [Same-PID controls and request rates](results/panel-summary.md)

Each WebSocket window reported exactly one Moonraker connection, the proxy's subscription. Its Home cost was 0.34 points above the all-cache Moonraker residual. This is a same-hold comparison and includes background variation between arms. The proxy itself used 1.70–1.73% on old Home, 0.97% with all old reads cached, and 0.90% on WebSocket Home. Moonraker, the proxy, and the UI together freed **7.53–7.77 points on Home** and **7.36 on fake print status**. [Process summary](results/panel-summary.md)

No external WebSocket was observed in the HTTP arms. The historical stock-on check measured the idle Mainsail and Fluidd services individually at 0–0.02%. The camera process used 1.70–1.73% in these arms, the camera monitor and its reaped children used 1.40–1.80%, and gkapi used 0.33–0.50%. These process totals are separate from Moonraker. Its **2.33% all-cache residual** combines the camera monitor's five-second print-state queries, shared GoKlipper and ACE bridge work, and Moonraker timers and housekeeping. The camera stayed on and the bridges stayed running, so separate Moonraker CPU shares for those sources remain unmeasured. [Current process metrics](results/panel-summary.md) · [Historical service sample](../stockload/results/profile.md)

## Client and proxy changes

- The UI keeps one WebSocket connection to `/websocket`. The worker selects fields per visible screen, applies per-field deltas to copy-on-write snapshots, and publishes nothing for unchanged status. The existing UI tick reads one latest snapshot. An optional `Moon(notify=...)` callback can wake the event-driven UI loop from worker threads. Print and firmware state remain subscribed on every screen, with job duration and both progress sources added when a job is active.
- The worker pings every five seconds, allows three seconds for a matching pong, and reconnects after 0.5, 1, 2, 4, and then 8 seconds. Once online, the first failed attempt marks the state stale and the third makes it offline. A successful subscription clears the error. Socket I/O and JSON decoding stay off the LVGL thread.
- Files and history reconcile at connection and reconnect. On L4, the catalog worker applies individual G-code file notifications through Files' revision-aware API, refreshes history independently, and falls back to a full reconciliation on an unsupported notification or queue overflow. The local 30-second scan continues to discover Anycubic `.gcode.3mf` files without a Moonraker request. The light uses an initial read, power notifications, and optimistic updates that roll back if the command fails. Existing command and metadata workers still use HTTP on demand.
- The real panel Python is 3.11.6 with `_json`, `socket`, `ssl`, and `select`. Its app interpreter has no `websocket`, `websockets`, `wsproto`, or `tornado`. The app includes a small stdlib WebSocket transport implementing text messages, fragmentation, the upgrade, and control frames for this API. [Moonraker subscriptions](https://moonraker.readthedocs.io/en/latest/external_api/printer/#subscribe-to-printer-object-status-updates) · [Moonraker notifications](https://moonraker.readthedocs.io/en/latest/external_api/jsonrpc_notifications/)
- The three fake servers preserve HTTP request handling and add a read-only WebSocket relay for status plus a synthetic fixture mode. Only `printer.objects.subscribe` is sent upstream on the socket. `server.connection.identify` is answered locally. The `live_print` config or `KOBRA_FAKE_LIVE_PRINT=1` selects the Print Live fixture for both HTTP reads and subscriptions. Stage `fakemoon_ws.py` and `moonwire.py` beside copied fake servers, with `live_fixture.py` when enabling isolated print. Host record/replay uses the previously recorded legacy broad status snapshot when the tunnel is down.

## Attribution from stockload evidence

The previous same-PID cached control removes the HTTP forwarding while the original UI still decodes and displays the replies. It attributed **5.83 percentage points of the single core**, about **59% of Moonraker's 9.88%**, to this UI's forwards. Halving mostly the broad status query stream saved **2.37–2.44 points** across the bracket, roughly **52–57 ms of incremental Moonraker CPU per broad status GET**. This is an estimate from changing the request rate and includes downstream Kobra and ACE processing. Endpoint CPU was not instrumented individually. These are historical measurements from the stockload session. [Report](../stockload/REPORT.md) · [CPU arms](../stockload/results/k3.md) · [Request counts](../stockload/results/k3.log)

The historical camera-off interval moved Moonraker from 9.61% to 7.99%, with 10.69% after restoration. That change combined camera monitor queries, USB capture, and interrupt load. [Camera comparison](../stockload/results/k3.md)

## Panel procedure

The runner takes one FIFO turn and stops or restores only the supervised screen app. It checks the paused stock UI and 60 MiB memory floor, uses stock LVGL for both arms, verifies one touch owner and nice +10, and samples 30 one-second intervals per arm. The old Home app stays running across the status-only and all-read cache controls. Print is a static fake mid-print overlay while the real printer remains in standby. Real Moonraker receives only subscriptions and GETs. The fake proxy process is measured independently and the camera stays on. [Panel runner](run-panel.sh) · [CPU sampler](panel.py)

The first hold ended before sampling because the runner checked :7199 after a fixed one-second wait. It verified the deployed app and released the lock. The lead authorized one replacement hold. The revised runner checks HTTP 200 and the staged proxy PID every 250 ms for up to 20 seconds. It also waits for actual app, screen, and touch readiness. A local dry run with a delayed proxy verified all seven arms, the timeout path, and restoration. [Initial error](results/panel-initial/panel.err) · [Initial restoration](results/panel-initial/panel.jsonl) · [Dry-run output](results/panel-dry-run.log)

The replacement hold completed every arm in about 5 minutes 39 seconds including restoration. The minimum sampled MemAvailable was **68,444 KiB (66.8 MiB)**. After the measurements, the runner's 20-second restore check expired. A separate check then verified the sole deployed `python main.py` at PID 1491, its supervisor, the paused K3SysUi, and its exclusive touchscreen grab. The lock and temporary printer copies were removed. Print validation used a static overlay while the real printer remained in standby, so the CPU results cover the print-status screen at idle. [Restore timeout](results/panel.err) · [Verified restoration and release](results/restore-verified.log)

## Report-only server changes

1. Move Kobra's print-state conversion log to transitions or DEBUG. Skip building full ACE gate and dryer structures for ordinary queries that request neither object. Preserve the subscription cache and keep the internal `filament_hub` subscription, since ACE needs it. [Kobra patcher](../../rk/files_4-apps_home_rinkhals_apps_40-moonraker_kobra.py) · [ACE patcher](../../rk/files_4-apps_home_rinkhals_apps_40-moonraker_mmu_ace.py)
2. Consider waking the camera monitor from a narrow print-state notification and a device event, retaining a slower reconciliation timeout for capture recovery. Measure this with capture kept on so the monitor contribution can be priced independently. Lower capture resolution is a separate way to reduce USB load if image quality is acceptable. [Camera measurements](../stockload/results/k3.md) · [Installed settings](../stockload/RINKHALS-CONFIG.md)
3. Keep gkapi running for local MQTT print start/cancel. The installed five-minute GC interval provides little reason to change timing without profiling one of its runs. An unused dashboard can be turned off for footprint, while external browser sessions should be measured separately as active consumers. [Installed Moonraker configuration](../../rk/files_4-apps_home_rinkhals_apps_40-moonraker_moonraker.conf) · [Stockload dependency evidence](../stockload/REPORT.md)

## Integration and verification

- `PATCH-INTEG.diff` applies from `scratch/integ/stack/L4-files/app` at the hashes in `results/patch-base.sha256`. L4 includes the 18:47 full KMS pipeline, Touch-feel, Hotpath, Idle and Files-fast. Include `moonwire.py` in the app package and staged copies. `export.sh` applies the patch to a fresh copy and compares all three output files.
- The panel pair uses the 18:10 Render and Motion integration snapshot with the stock LVGL display path. Its two arms use the same frozen hashes in `results/panel-base.sha256`. The final L4 patch has separate headless UI, wake-pipe, catalog and protocol checks.
- `main.py` cross-track hunks select telemetry on visible view changes and defer relative heater changes and filament actions until their target arrives. WebSocket status and catalog publication use the existing Idle wake pipe, which coalesces updates before the UI reads the snapshot. The catalog worker uses Files' `apply_file_change` and preserves its metadata handlers. The bench cross-track hunk stages the two shared proxy modules for remote copies.
- Host tests cover filtered subscription replies, attribute deltas, ping/pong, legacy HTTP, stale/offline/reconnect, and the retained LVGL Home, Files, heat, move, print, pause, offline, reconnect, and Done flows. The independent Sol child review was unavailable within the implementation-subagent boundary.
