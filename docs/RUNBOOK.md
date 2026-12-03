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

For a panel timing comparison, set `KOBRA_SURFACE_MOTION=off` in the test app's environment to cut the
surface effects. A list such as `banner,swap` enables only those effects. The default is
`sheet,dialog,banner,swap`.

These rules keep the printer safe while you work on it:

- **Use the fake Moonraker for interaction tests.** `tools/fakemoon/` forwards reads to the real Moonraker and
  swallows every POST. Against the real `:7125`, never send prints, cancels, heating, moves, homing, load or
  unload, dryer commands, deletes, G-code or reboots.
- **Never read `/proc/rknpu/*`.** On this firmware, reading the NPU voltage entry triggers a kernel NULL-pointer
  dereference. Never walk vendor `/proc`, `/sys`, debugfs or device-tree trees. Read only named, known-safe files.
- **Keep `MemAvailable` above 60 MiB.** `/tmp` is RAM, so stage large files under `/useremain/tmp/`.
- **Never lower `gklib`'s priority**, and never run UI work at or below its nice level (−5).
- **Leave Wi-Fi, K3SysUi and Rinkhals files alone.** Signal only PIDs you started, and verify them first.
- **Write whole input frames.** `ktouch.py` writes each MT-B frame in one `write()`. LVGL acts on events as it
  reads them, so split frames land on stale coordinates. Copy it to `/tmp/` again after any reboot.
- **Restore when done.** Stop your test processes, run `sh app.sh start`, and check that exactly one deployed
  `python main.py` owns the touchscreen.

## Open items

These are tracked for 1.0.

- **Final paired speed hold** on the panel with the fully assembled build. Record press p50/p95, tab cuts,
  slide and fade FPS with missed vblanks, all six Files thumbnails including the cold first visit, and ordered
  tap bursts. The tables in [PERFORMANCE.md](PERFORMANCE.md) come from the closest precursor builds.
- **Supervised real print**: start, pause, resume, stop, complete and a second start, with the stock UI paused
  throughout.
- **Real-print CPU and `gklib` service** under LEAN.
- **Files thumbnail tail.** The six-thumbnail p95 was 470.8 ms on the precursor build against an 80 ms target.
  Recheck this on the panel. Set `KOBRA_THUMB_TRACE=/useremain/tmp/<track>/thumbnail-trace.jsonl`
  on the isolated test copy. A clean exit writes the last 4,096 thumbnail events, including flash map,
  PNG decode, scale, widget publication, flush and confirmed KMS scanout.
- **Transitions at zero dropped vblanks.** The primed slide reaches 71 FPS median on the 76.22 Hz panel but still
  misses frames.
- **Boot handoff timing** measured physically, plus a cold boot on the final packs, and a one-hour panel soak for
  RSS growth.
- **Hero re-render** with the r4 studio lighting and a legible on-device screen, then rebuilt boot assets to match.
- **Deploy tooling.** Promote the tooling out of release candidate after its first real deploy and rollback.
