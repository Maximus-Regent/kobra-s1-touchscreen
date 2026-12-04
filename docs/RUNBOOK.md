# Runbook

Day-to-day operation, configuration, recovery and hardware-testing rules for the app on the printer.

| | |
|---|---|
| App directory | `/useremain/home/rinkhals/apps/90-kobra-ui/` |
| Start / stop | `sh app.sh start` / `sh app.sh stop` (from the app directory) |
| Logs | `/tmp/kobra-ui.out` (supervisor + stdout), `/tmp/kobra-ui.log` (app). Rotated `.1` files sit beside them. |
| Moonraker | `http://127.0.0.1:7125` |
| Shell | BusyBox: `timeout -t N cmd`, integer `sleep`, no `pidof`, `pkill` or `rmdir` |

## Stock screen

- **One boot into the Anycubic screen:** with the printer idle, long-press **Settings → Stock screen**. The app
  writes `.skip-once`, syncs and reboots. The next app-manager start consumes the marker, and the boot after
  that brings the custom app back.
- **Without the UI:** create an empty `.skip-once` in the app directory, `sync`, and reboot while idle.
- **Keep the stock screen:** disable *Kobra screen* in the Rinkhals Apps manager and reboot. Enable it again to
  return. `deploy/stock-screen.sh --dry-run` prints the equivalent commands.
- **Out of band:** an empty `.disable-rinkhals` file at the root of a FAT32/MBR USB stick bypasses Rinkhals
  entirely on the next boot.

K3SysUi can't repaint after it has been paused, so the only way back to it is a reboot. Never send it `SIGCONT`
or kill it by hand.

## Configuration

Set these variables in the app's launch environment. The packaged defaults are right for normal use.

| Variable | Default | Effect |
|---|---|---|
| `KOBRA_PRINTMODE` | on | `0` disables the RICH/LEAN visual and cache policy. Activity-based priority still protects prints. |
| `KOBRA_ADAPTIVE_RAM` | on | `0` uses the fixed memory budget instead of the adaptive one |
| `KOBRA_DYNAMIC_NICE` | off | `1` allows brief nice-0 boosts during a print (about 1.85 s per 10 s budget) |
| `KOBRA_TRANSITION` | `slide` | `slide`, `fade` or `cut` |
| `KOBRA_FADE` | unset | `cut` replaces a selected fade with a cached cut |
| `KOBRA_INSTANT_NAV` | `1` | `0` disables rail snapshots and cached transitions |
| `KOBRA_HERO_TINT_WORKER` | `1` | `0` disables background tint-cache generation (the live tint still works) |
| `KOBRA_HERO_INTRO` | `spin` | `spin` or `reveal`. Any other value disables the intro. |
| `KOBRA_LVGL_STOCK` | unset | Stock Rinkhals LVGL is used unless a full tuned package is staged under `artifacts/tuned/lvgl/`. `1` forces stock even then. |
| `KOBRA_MOONRAKER` | `http://127.0.0.1:7125` | Test copies **must** use the fake at `http://127.0.0.1:7199` |
| `KOBRA_DIM_AFTER` | `180` | Seconds of inactivity before dimming |
| `KOBRA_CJK_FONT` | the printer's Noto Sans Hans | CJK fallback font for file names |
| `KOBRA_ICON_FMT` | `A8` | Icon pack format |
| `KOBRA_HERO_DIR`, `KOBRA_ACE_DIR`, `KOBRA_CACHE` | under the app dir | Override the asset and cache paths |
| `KOBRA_DEBUG`, `KOBRA_DEMO`, `KOBRA_TAB`, `KOBRA_FILE` | unset | Diagnostics, demo states (`printing`, `paused`), and the start tab and file for development |
| `KOBRA_PERF`, `KOBRA_PERF_PATH`, `KOBRA_PROFILE_STARTUP`, `KOBRA_PROFILE_WAKE`, `KOBRA_INSTANT_NAV_TRACE` | off | Instrumentation |

The supervisor sets `UI_NICE=10` (and `UI_NICE_START`) and `TZ`, and it appends the vendor library directory to
the Python child's `LD_LIBRARY_PATH`. `kms-tunables.sh` exposes four system-wide kernel tunables:
`KOBRA_VM_COMPACTION_OFF`, `KOBRA_DRM_VBLANK_200`, `KOBRA_NETDEV_BUDGET_USECS_2000` and `KOBRA_NETDEV_BUDGET_64`.
All are off by default, and the supervisor restores the previous values on exit. Keep them off.

## Troubleshooting

| Symptom | What to check |
|---|---|
| App never starts | `.enabled` exists, and no `.skip-once` was just consumed. Read both logs. No `Wi-Fi gate passed` means the stock Wi-Fi setup or K3SysUi is missing. The 240 s wait message is diagnostic only, and the supervisor keeps waiting. Past the gate, look for an import error, missing assets or repeated crashes. Force stock LVGL if tuned was selected, and roll back if it stays broken. |
| Black, dim or frozen screen | A dimmed screen wakes on the first tap, and that tap is consumed. Otherwise, check the logs for KMS or fallback errors and make sure exactly one `python main.py` runs. Restart with `KOBRA_INSTANT_NAV=0` to rule out snapshots. A supervised stop restores fbcon and brightness. |
| Offline | Brief disconnects show a warm Home for ~3 s first. If Offline persists, check `KOBRA_MOONRAKER`, WebSocket or subscription errors in the log, and Klippy readiness. Let the reconnect backoff run. |
| Missing thumbnails | Wait on the visible Files page. Check that the file has a PNG preview in its metadata or 3MF, and look for `File not found` or scaler symbol errors. The vendor `libswscale`/`libavutil` must be present under `/ac_lib/lib/third_lib`. |
| High idle CPU | Measure a settled Home for 60 s using only the app's PIDs. Look for reconnect churn, a demo or trace flag, or decode work on a hidden Files page. |
| Low memory | `grep MemAvailable /proc/meminfo`. Expect shedding below 44 MiB (adaptive) or 66 MiB (fixed). Try `KOBRA_INSTANT_NAV=0` or `KOBRA_HERO_TINT_WORKER=0`, one at a time. |

## Testing on the hardware

### Reserve the panel

Arrange access before connecting. Prepare the host tests, candidate and timing runner first. Hold the panel
for hardware-only checks, and run paired candidates with the same sampler and fixture.

1. Queue one line per session in `/tmp/panel.next` as `<session> <unix-timestamp>`. Wait for your line to
   reach the front. Poll at most once every 45 s, using one SSH call per check to read the owner and the first
   queue line.
2. When the queue is clear or your line is first, acquire the lock with `mkdir /tmp/panel.lock` and write
   `<session> <pid> <unix-timestamp>` to `/tmp/panel.lock/owner`. Remove only your own queue entry after
   claiming the lock. To recover a stale lock, confirm the owner record has stayed unchanged for more than
   20 minutes and the deployed app is running. Record the old owner line and recheck it before reclaiming.
3. Keep the takeover within 8 minutes. Stage the candidate under `/useremain/tmp/<session>/` and give it
   separate PID and log paths. Verify standby with `python -I -B reboot_guard.py panel-standby` and
   check the reboot hold before stopping the deployed app. If any printer
   activity starts, end the test and restore the screen immediately.
4. Stop the test processes, run `sh app.sh start` from the deployed app directory, and verify that exactly
   one deployed `python main.py` owns the touchscreen and Home is lit. Release your lock after that check.

### Check or refresh the reboot hold

Work from the deployed app directory while the printer is idle and the deployed app still owns the screen.
The guard's hold commands are documented in the merged retirement layer
[#18](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/18).

1. Run `python -I -B reboot_guard.py hold-check` before each takeover. The hold lasts 45 minutes from arming.
   Use the recorded arm time to determine the time remaining. The command reports whether the hold is active.
2. If a hold has less than 15 minutes left, defer the takeover until it can be refreshed after expiry.
   Only refresh a hold you armed. If someone else armed it, coordinate with them before taking the panel.
3. To arm or refresh a hold, use one SSH call. Run `python -I -B reboot_guard.py hold-check` first.
   If it reports a missing or expired hold, remove the flag only if it is your own expired `.no-auto-reboot`.
   Once the flag is absent, run `python -I -B reboot_guard.py hold-arm` and repeat `hold-check`. Start the
   takeover only with a confirmed active hold and enough time remaining.
4. Log each arm and refresh, then leave the final hold to expire on its own.

### During the test

For a panel timing comparison, set `KOBRA_SURFACE_MOTION=off` in the test app's environment to cut the
surface effects. A list such as `banner,swap` enables only those effects. The default is
`sheet,dialog,banner,swap`.

- **Use the fake Moonraker for interaction tests.** `tools/fakemoon/` forwards reads to the real Moonraker and
  swallows every POST. Point the candidate at the fake on port 7199. Use the real service on port 7125
  for reads only. Never send prints, cancels, heating, moves, homing, load or unload, dryer commands,
  deletes, G-code or reboots.
- **Never read `/proc/rknpu/*`.** On this firmware, reading the NPU voltage entry triggers a kernel NULL-pointer
  dereference. Never walk vendor `/proc`, `/sys`, debugfs or device-tree trees. Read only named, known-safe files.
- **Keep `MemAvailable` above 60 MiB.** `/tmp` is RAM, so stage large files under `/useremain/tmp/`.
- **Protect print service scheduling.** Leave Klipper and `gklib` priorities alone. Keep UI work below
  `gklib` in priority and avoid real-time scheduling (`SCHED_FIFO` and `SCHED_RR`).
- **Keep the deployed app intact.** Leave install and retirement markers, Wi-Fi, K3SysUi and Rinkhals
  files alone. Signal only test PIDs you started and verified. Avoid `reboot`, `poweroff`, `shutdown` and
  `halt` during hardware tests. BusyBox can execute its own applets even when a PATH stub exists.
- **Write whole input frames.** `ktouch.py` writes each MT-B frame in one `write()`. LVGL acts on events as it
  reads them, so split frames land on stale coordinates. Copy it to `/tmp/` again after any reboot.

## Open items

These are tracked for 1.0.

- **Panel follow-up.** The Wave 3 snapshot recorded regressions in Files drag cadence, hero scrub latency,
  startup time and simulated Print RSS. Panel rechecks against the sweep workload are pending for
  Files drag [#43](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/43),
  hero scrub [#53](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/53),
  and startup and Print RSS [#42](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/42).
  Buffered short taps and fade cadence still need dedicated runs.
  [Wave 3 panel results](PERFORMANCE.md#wave-3-panel-results)
- **Supervised real print**: start, pause, resume, stop, complete and a second start, with the stock UI paused
  throughout.
- **Real-print CPU and `gklib` service** under LEAN.
- **Files thumbnail tail.** The Wave 3 cold first-page trace missed the target. Use
  `KOBRA_THUMB_TRACE` on an isolated test copy to trace decode, publication, flush and confirmed KMS scanout.
  [Wave 3 panel results](PERFORMANCE.md#wave-3-panel-results)
- **Boot handoff timing.** The sweep verified the static fallback handoff to KMS Home. The animated reveal
  and a one-hour panel soak for RSS growth remain open.
- **Deploy tooling.** Promote the tooling out of release candidate after its first real deploy and rollback.
