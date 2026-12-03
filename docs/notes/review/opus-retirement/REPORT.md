# K3SysUi retirement: safety review (Opus, report-only)

**Target (retargeted by the lead mid-review):** `retirement/RETIREMENT-L17.diff` on `integ/stack/L17.1-touch-grab`, archive `L17-stock-retirement.tar.gz`.
**Verdict: SHIP-WITH-FIXES.** No blocker. Fix I1–I3 and the PANEL-PLAN items (I4, I5) before the panel hold. Do not ship the L14 archive.

## What I checked

| Check | Result |
|---|---|
| L17 archive SHA256 | `7fff0bf5…3f57774` **matches** the hash the lead gave. |
| L17 archive manifest (`SHA256SUMS`, 530 entries) | 0 failures. |
| L17 archive vs `retirement/app-l17/` source | All 6 changed files are byte-identical (`app.sh`, `kobra-ui.sh`, `main.py`, `moon.py`, `reboot_guard.py`, `stock_ui.py`). |
| L17 archive vs L17.1 base | Exactly those 6 files differ or are new. Nothing else in the app tree changed. |
| `sh -n` on both shell scripts | OK. BusyBox isn't installed on the WSL host, so the BusyBox-specific syntax check was not run. |
| Host rehearsal `verify.py` (sha256 `ab07b59c…`) run against an extracted copy in `/tmp` | **Passes** all 11 scenarios: cold and warm backlight-missing, fbdev, healthy takeover, warm restart, warm backlight missing during a print, crash loop while printing, standby fallback. |
| L14 archive `fdbf5d08…2ced` | Hash matches, manifest OK. Its `reboot_guard.py` is **older than the source**: it lacks the `remain_time` hub-dryer check. The current `verify.py` **fails** on it (`unsafe state accepted: … 'remain_time': 5`). The L14 "Exact archive rehearsal passed" log can't be reproduced, because `verify.py` was edited in place afterwards. **Do not ship the L14 archive.** |

I didn't run `verify-retirement.sh`: it `mv`s a rebuilt archive and diff into `retirement/`, which would overwrite the artifacts under review (see nit X2).

## Findings

Severities: **blocker**, **important**, **minor**, **nit**. Line numbers refer to the L17 archive (`app/…`).

### I1 — important — PLAUSIBLE — retirement does not check print state
`app/stock_ui.py:105-142`, `app/kobra-ui.sh:203-211`.
`retire()` only requires Klipper ready, Home scanned out, and Wi-Fi up. It never reads `print_stats`. The earlier `SUPERVISOR.diff` allowed retirement only in `standby|complete|cancelled`; this version dropped that.
- **Scenario:** at cold boot a print is already running (Anycubic power-loss resume, or an Orca LAN job sent right after boot). The owner taps Home during the print, the Home frame scans out, and `stock_ui.py` SIGKILLs K3SysUi mid-print.
- **Risk:** this closes K3's live TCP client to gkapi `:18086` (the gklib↔UI proxy) while a job is running. Nobody has tested what gkapi does on a UI disconnect during a print. The only evidence is 5 idle minutes.
- **Fix:** in `retire()`, query `print_stats.state`, which costs nothing extra next to the existing `/server/info` GET. Retire only in `standby|complete|cancelled`; otherwise return False and keep K3 paused, so the memory gain simply waits for idle. Add a rehearsal case where the state is `printing` and stock stays T.

### I2 — important — CONFIRMED (code) — no on-screen route to the stock screen when Moonraker or Klipper stays unhealthy
`app/main.py:4508-4511` (Offline), `scr_error`, `app/reboot_guard.py:85`.
The N1 fix rightly removed both reboot holds: Offline "Stock screen"/"Reboot" and the firmware-error "Stock screen". The only remaining route is Settings → Stock screen, and it needs `online` plus a guard that passes `webhooks.state == 'ready'`.
- **Scenario:** Rinkhals Moonraker won't start, or Klipper is in a persistent error after an update. Every boot, K3 starts, the Wi-Fi gate passes, and our UI pauses K3 and shows Offline or the firmware error. K3 isn't retired, since `klippy_state` isn't ready, but it can't redraw after a pause (VERIFIED in STOCK-UI-BENCHMARK). Power cycling repeats the same thing. The stock UI talks to gkapi/gklib and might still work, but the owner can't reach it without SSH.
- **Fix (keeps N1: no reboot and no printer command from Offline):** on long-Offline and on the firmware-error screen, add a hold "Stock screen at next power-on". It only creates `.skip-once` (fsync) and shows "Turn the printer off and on when it is safe". Supervisor alternative: if Moonraker has been unreachable for more than 10 minutes since boot and K3 is still paused, skip the UI on the next boot automatically (write `.skip-once` only, never reboot).

### I3 — important — PLAUSIBLE — the crash-loop fallback now refuses `complete`/`cancelled`
`app/kobra-ui.sh:228-230` → `reboot_guard.py:126` (`fallback` → `standby_only=True`) → `:81`.
The base fallback allowed any non-printing state Moonraker reported (base `kobra-ui.sh:30`). Now only `standby` is accepted. Klipper keeps `print_stats` at `complete`/`cancelled` until the next job or reset, and Rinkhals `kobra.py:880-914` re-emits `complete`.
- **Scenario:** right after a print finishes, the UI starts crash-looping (for example OOM while rendering thumbnails). Stock is already retired, the guard refuses every 30 s, and the screen stays dark until the owner power-cycles. The fresh boot is `standby`, and that costs one more automatic reboot.
- **Fix:** let the fallback accept `standby|complete|cancelled`. The heater-target, dryer, queue and `idle_timeout` checks already make an idle-after-print reboot safe. Also add an extruder *temperature* limit (see M4).

### I4 — important — CONFIRMED — the panel plan's rollback isn't concrete and can't work on the same boot
`PANEL-PLAN.md:3`, `:19`. Base `L17.1-touch-grab/app/kobra-ui.sh:142-145`.
"Keep a copy of the exact installed app" names no path, checksum or command, and says when to roll back. More importantly, **the base supervisor waits forever for K3SysUi** (`while [ -z "$(k3)" ]`, no exit). Once retirement has happened on a boot, restoring the base app and running `app.sh start` gives **no screen until a reboot**. The plan forbids that reboot without a new authorization.
- **Fix:** write the rollback down:
  1. Before staging: `tar czf /useremain/kobra-ui-pre-L17.tgz -C <apps> 90-kobra-ui` and record its sha256.
  2. Triggers: no lit Home within 120 s of boot, or any check that fails.
  3. Rollback on the same boot: restore the tarball **and** create `.skip-once`, then do one pre-authorized, preflight-guarded reboot through `reboot_guard.py reboot stock`. Before retirement only, `.keep-stock-ui` plus `app.sh start` is enough.
  4. Rehearse this sequence on the host.

### I5 — important — CONFIRMED — the fallback can reboot on its own during the "one authorized reboot" hold
`app/kobra-ui.sh:180`, `:229`; `PANEL-PLAN.md:19`.
If the new build crash-loops (3 exits in 120 s) or `panel-light` fails on a warm start at standby, the supervisor calls `reboot_guard.py reboot fallback` and reboots into stock without anyone acting. The plan says only one reboot is authorized, and that one is accounted for.
- **Fix:** do one of these:
  - pre-authorize exactly one fallback reboot in the hold, and add "check for an unexpected boot-ID change" to every step; or
  - add an app-dir flag (for example `.no-auto-reboot`) that turns the fallback into "log and keep retrying", set it for the hold, and remove it at the end.

### M1 — minor — PLAUSIBLE — the retirement poll spawns CPython every 2 s indefinitely while retirement is refused
`app/kobra-ui.sh:203-211`.
Once `KOBRA_UI_READY` exists and Wi-Fi is up, every 2 s the loop runs `python stock_ui.py …`. That's a CPython 3.11 cold start, and it imports `urllib.request` (which pulls in `http.client`, `email` and `ssl`) at the supervisor's nice 0. This repeats until retirement succeeds or the app exits.
- **Scenario:** any lasting refusal, for example Klipper drops out of `ready` after Home was shown, `udhcpc` is not a PPID-1 child after a network event, or a second `main.py` appears in the app dir. On one A7 core, each spawn costs maybe 0.3–1 s of CPU. That's unmeasured, but it could be a double-digit share of the core, competing with gklib (nice −5).
- **Fix:** back off the retirement poll (2 → 60 s, cap the number of attempts per app run), run it at `nice 19`, and do the cheap `/proc` worker check in shell before starting Python.

### M2 — minor — PLAUSIBLE — warm backlight failure plus guard refusal never relaunches the UI
`app/kobra-ui.sh:174-184`.
Rehearsal case "warm backlight missing during a print: retried without rebooting" loops `panel-light` → guard refuses → `continue`, and never reaches `main.py`. With stock retired, the owner has no screen for the rest of the print, even though the panel is very likely lit (the kernel class keeps its state).
- **Fix:** on the warm path, treat a `panel-light` failure as advisory: log it and launch the UI anyway. Keep the "leave live stock in charge" exit for the cold path, which is correct.

### M3 — minor — PLAUSIBLE — a reboot that returns 0 but doesn't happen strands the screen
`app/kobra-ui.sh:181`, `:230`.
After a successful `reboot_guard`, the supervisor `exit 0`s with the app dead and K3 retired or paused. If BusyBox `reboot` returns 0 but init stalls (a hung unmount), the panel stays stale indefinitely, and the `.skip-once` that was created then fires at some later, unexpected reboot.
- **Fix:** after a successful guard, wait up to 120 s. If still alive, remove the marker this run created and `continue` the loop.

### M4 — minor — PLAUSIBLE — guarded reboots ignore nozzle *temperature* and have a TOCTOU window in the panel plan
`app/reboot_guard.py:64-92`, `reboot-preflight.sh`.
- Targets are checked, temperatures aren't. A fallback or Settings reboot right after a cancel can leave a 200 °C hotend with its fan off, which risks heat creep. **Fix:** also require `extruder.temperature < 60`.
- The plan runs the host preflight and then a separate plain `reboot`. **Fix:** reboot on the device with `python reboot_guard.py reboot normal $$; true`, which re-checks after sync. The trailing `; true` stops BusyBox `sh -c` from exec-ing Python; otherwise the guard's parent-PID check fails closed.

### M5 — minor — PLAUSIBLE — no ACE integration means no guarded reboot
`app/reboot_guard.py:61`.
If `filament_hub` isn't listed and `mmu_machine` is absent (the Rinkhals ACE plugin is disabled or broken), every guarded reboot is refused permanently: Settings Stock screen, Settings Reboot, and the fallback.
- **Fix:** if neither ACE object is advertised in `/printer/objects/list`, accept "no ACE" with a log line. Only refuse when an advertised object is missing or malformed.

### M6 — minor — CONFIRMED — `app.sh stop` after retirement shows a misleading slate
`app/app.sh:82-87`.
The comment and slate assume a paused K3 that a restart can bring back. After retirement there's no stock process, so stopping the app from the Rinkhals web App Manager leaves a static slate until reboot.
- **Fix:** when `$runtime/kobra-ui.wifi-boot` matches the boot ID, show a slate that says "Restart the printer for the Anycubic screen".

### M7 — minor — PLAUSIBLE — K3SysUi respawn and parent reaction are unobserved beyond 300 s
`app/stock_ui.py:134-141`, `app/main.py:2635-2638`.
`kobra.py` documents an `appCheck.sh` respawner for gklib. Nobody has checked whether it also watches K3SysUi; the FD snapshot couldn't read K3's parent. If K3 respawns, `main.py` re-pauses it, but only on a 30 s scan. Until then a fresh K3 can draw over us, take touch input, or redo its Wi-Fi bring-up.
- **Fix:** before the SIGKILL, have `stock_ui.py` log K3's PPID and the parent's cmdline (read-only). In the panel hold, check after ≥10 min that no K3SysUi exists.

### X1 — nit — CONFIRMED — artifact drift
The L14 archive and the reviewed source diverged after packaging (the `remain_time` change). `verify.py` was edited in place, so earlier rehearsal logs can't be replayed. **Fix:** put `sha256(verify.py)` and the base manifest hash in each `host-rehearsal*.log`. Never edit a reviewed overlay without rebuilding.

### X2 — nit — `verify-retirement.sh` overwrites the evidence it's meant to prove
It always `mv`s into `retirement/`. Add a `--check` mode that builds in a temp dir and compares the result to the existing archive's hash.

## Priority 1: can the owner end up with no usable screen and no recovery?

| Failure | What happens (L17) | Usable screen? | Recovery path |
|---|---|---|---|
| Our UI crash-loops at standby | 3 exits in 120 s → guarded reboot with `.skip-once` → stock boot. The next boot runs the custom UI again. | Yes, after one auto reboot | Bounded: one reboot per boot. **No reboot loop**, because the `.skip-once` boot doesn't start our app (`app.sh start`). CONFIRMED (code and rehearsal). |
| Crash-loop while printing, paused, or after a print (`complete`) | Guard refuses; retries back off to 30 s | **No** for the rest of that state (same as base for printing; a regression for `complete`, see I3) | Power cycle once idle. |
| Moonraker down | UI shows Offline; K3 stays paused, not retired | **Stuck on Offline** | SSH only (I2). |
| Wi-Fi absent at boot, **no** enabled network | `wifi_gate` fails, so the live stock UI stays in charge (`kobra-ui.sh:43-48`) | Yes (stock) | Stock Wi-Fi setup. CONFIRMED (code). |
| Wi-Fi absent at boot, configured network unreachable | Gate passes as `connecting`; our UI takes over (it's online through local Moonraker) | Yes (custom) | Settings → Stock screen (guarded reboot) → stock Wi-Fi setup. See the Wi-Fi section. |
| KMS/DRM unavailable | fbdev UI; no Home marker, so stock is never retired | Yes | CONFIRMED (rehearsal). |
| Partial deploy: `main.py` or `stock_ui.py` broken | Import error → crash loop → fallback | Yes, after a reboot at standby | — |
| Partial deploy: `reboot_guard.py` missing | Endless crash loop, no fallback | **No** | Power cycle doesn't help. Needs SSH. Stage atomically (dir + rename). |
| `.skip-once` stuck | `app.sh start` removes it on each start; a stale marker only causes one stock boot | Yes | CONFIRMED (code). |
| `panel-light` fails at cold boot | Supervisor exits; live stock stays in charge | Yes (stock) | CONFIRMED (rehearsal). |
| `panel-light` fails on a warm start while printing | Loops without launching the UI | **No** | M2. |
| Same-boot restart after retirement | Same-boot boot-ID marker → UI relaunches without K3 or Wi-Fi gating | Yes | CONFIRMED (rehearsal). The marker lives in `/tmp` and is tied to the boot ID, so it can't go stale across boots. |

## Priority 2: what we lose when K3SysUi doesn't run

The key point: **K3SysUi still runs on every cold boot** under this change. The supervisor waits for it and for the Wi-Fi gate, and only kills it after our Home frame is up. Its boot-time duties still happen.

Its **runtime** duties were already gone in the current deployment, because a SIGSTOPped process runs no code. The idle profile shows 0.00% K3 CPU. So killing it instead of pausing only changes four things:
1. It closes K3's FDs (including the gkapi TCP client).
2. It frees about 24–26 MiB.
3. It notifies K3's parent (respawn or reaction is unknown).
4. It removes stock as an in-place fallback, which was already unusable after a pause.

| K3SysUi duty | Status | Lost by retirement vs today's pause? | Evidence |
|---|---|---|---|
| Stock UI, settings, account and LAN/cloud toggle, Rinkhals touch App Manager | Lost | No (already lost under pause) | VERIFIED: K3 is SIGSTOPped today; `rinkhals-ui.py:151-166` quits without K3. Recovery is Settings → Stock screen. |
| Wi-Fi provisioning and first association at boot | Kept | No | VERIFIED (code): K3 runs until the Wi-Fi gate passes. |
| Wi-Fi rejoin or DHCP renewal after retirement | Workers kept (PPID 1) | No | Liveness VERIFIED (5-min trial). Renewal and rejoin are **UNKNOWN**, not observed. Anything K3 did through its route netlink socket was already stopped by the pause. |
| Panel backlight | Not K3's | No | VERIFIED (lead's DT read): the backlight is pwmchip1 ch0 through the kernel class. K3's `ff350000` pwm0 is disabled. Closing sysfs FDs doesn't change PWM or GPIO state. L17 sets the class to 255 and unblanks it. |
| GPIO104 (input, reads 1) | Unknown role | No | **UNKNOWN** (maybe a door, lid or sensor input). Whatever K3 did with it was already stopped by the pause. |
| PWM `ff350000` pwm0 (disabled, 3 µs period) | Unknown role | No | **UNKNOWN** (beeper, fan, …). Already not driven under pause. |
| Beeper and alert sounds, on-screen fault popups | Lost | No | **UNKNOWN** whether any audible alarm needs K3. Already lost under pause. |
| gkapi UI client (TCP 18086, gklib↔UI proxy) | Closed instead of frozen | **Yes** | **UNKNOWN**: how gkapi reacts to a disconnect is unobserved beyond 5 idle minutes. Print start and cancel through MQTT with K3 dead weren't exercised. Watch the first real print (I1 limits this to idle). |
| Print-job pipeline (Moonraker/Orca → gkapi/gklib) | Kept | Likely no | Idle reads VERIFIED; an actual job with K3 killed is **UNKNOWN**. |
| ACE and dryer control, dryer timeout | Kept | No | VERIFIED: status continuity; drying observed at 45 °C with K3 stopped; duration is passed to `MMU_DRYER_START`. |
| Camera and camera LED | Kept | No | VERIFIED: K3 had no video FD; JPEG served while K3 was absent. |
| Chamber LED | Kept | No | GoKlipper `led/set_led` (doc); not exercised. |
| Hardware watchdog feeding | Not K3's | No | VERIFIED: the FD snapshot has no `/dev/watchdog`. |
| OTA firmware prompts and time sync | Lost | No | **UNKNOWN**; already lost under pause. Arguably safer for Rinkhals. |
| Settings persistence | Untouched | Negligible | Killing a T-state process is equivalent to the pause it already sits in, followed by a power cut. |
| Respawn or reaction by K3's parent | — | **Yes** | **UNKNOWN** beyond 300 s (M7). |

## Priority 3: footprint, signals and commands

- **Writes outside the app dir:** only `$runtime` (`/tmp`) files (pid, ready marker, boot marker, log) and `/tmp/kobra-ui-app.pid`. In the app dir it writes only `.skip-once`. It doesn't touch Rinkhals files, K3 binaries, Wi-Fi config or `/etc`. CONFIRMED.
- **Signals:**
  - SIGSTOP goes only to PIDs whose `comm` is K3SysUi (`kobra-ui.sh:60-69`, `main.py:2635+`).
  - SIGKILL goes only after re-checking state T, the same start time, `comm`, and that the supervisor is still the parent, immediately before each kill (`stock_ui.py:134-141`). CONFIRMED.
  - `app.sh` kill targets are checked by cmdline and cwd (unchanged).
- **Printer commands:** the diff adds none. Reboots go only through `reboot_guard.py`:
  - from the Settings holds (online and not printing), or
  - from the supervisor's crash-loop and backlight fallbacks (standby, empty queue, zero heater and dryer targets, re-checked after the marker sync).
- **N1:** Offline renders only "Retry connection", which just sets a thread event (`moon.py` `retry_connection`), and a static Wi-Fi row. The firmware-error screen keeps only "Restart firmware", an explicit button. **No Offline action can reboot or send a printer command.** CONFIRMED (code and the `verify.py` AST test).

## Wi-Fi changes after retirement (lead's question)

- **Joining a new or changed network:** our UI stays online through local Moonraker even without Wi-Fi. Settings → Stock screen (hold) runs the guard and reboots with `.skip-once`; the stock UI comes up and its Wi-Fi setup works.
  - To get back to the custom UI: power-cycle, or start the app from the Rinkhals touch App Manager inside stock (the gate re-pauses K3 once associated).
  - **Gaps:**
    - (a) The "(Wi-Fi setup) · restarts printer" label the lead asked for **isn't in L17 yet** (`main.py:4070` still says "Stock screen · Hold · restarts").
    - (b) The route needs Klipper `ready`, ACE status, zero targets, and a non-printing state. A Klipper error at boot blocks it (I2).
    - (c) An unreachable configured network still passes the gate as `connecting`, so the owner sees the custom UI with no hint. Suggest a Settings or Home hint when wlan0 has had no IPv4 for over 2 min: "Not connected · Stock screen to change Wi-Fi".
- **Brief drops on the same network:** handled by the PPID-1 `wpa_supplicant` and `udhcpc`, exactly as under today's pause. A real rejoin or renewal hasn't been observed; record one naturally, as the plan says.
- **First setup or no configured network:** stock stays in charge until association. CONFIRMED.
- **Offline doesn't reboot**, matching the lead's rule. I2's fix keeps that: it writes a marker only.

## Priority 4: PANEL-PLAN.md (L17 version)

- **≤15 min with one reboot:** realistic. Stock reached Home around 72 s after boot. Safe if I5 is resolved, since an unplanned fallback reboot is possible now.
- **Preflight** (`reboot-preflight.sh --standby` → on-device `panel-standby`):
  - It aborts correctly. `set -euo pipefail` plus ssh propagates Python's exit 1. It requires `standby`, an empty and ready queue, idle `idle_timeout`, `webhooks` ready, every discovered heater target at 0, MMU and hub dryers stopped with zero target and remaining time, unit count agreement, and MemAvailable > 60 MiB. Missing or malformed data fails it. CONFIRMED (code; rehearsal fixtures for chamber, ACE and dryer).
  - Gaps: no temperature check, and the host preflight and reboot are separate (M4).
- **Rollback:** not concrete and not tested, and it can't work on the same boot (I4).
- **No prints, heating, moves or dryer changes:** CONFIRMED. The plan only reads, reboots once, and uses the app restart.
- **Lit-panel evidence:** now required (`PANEL-PLAN.md:9`, `:11`, `:23`). Good. Make it **gating**, not "pending": the chamber camera almost certainly can't see the touchscreen, so plan for the owner to look.
  - Also add one dim → touch-to-wake cycle after retirement, which exercises the class backlight with K3 gone.
  - Also add the K3-respawn and boot-ID checks at the end of the hold (M7, I5).

## Priority 5: is the gain real?

- **Memory: real and measured, n = 1.**
  - MemAvailable rose 24.21 MiB immediately and stood 25.71 MiB higher at 300 s. That fits K3's USS of 29.84 MiB and private dirty of 23.85 MiB. With no swap, a paused process's dirty pages can't be reclaimed, so the gain is structural.
  - It matters: the stock-on minimum observed was 69.95 MiB against a 60 MiB floor, and three trials hit the floor.
  - The plan's 30 s and 60 s readings will give a second sample.
- **CPU: no gain.** A paused K3 already used 0.00%. The change adds a little supervisor CPU: one Python spawn per launch for `panel-light`, plus the retirement poll (M1).

## Backlight (lead's question, reframed)

L17's `initialize_backlight()` (`stock_ui.py:13-26`):
- reads brightness, actual brightness and `bl_power`, and logs them;
- requires `max_brightness == 255`;
- writes `brightness=255` and `bl_power=0` only when they differ;
- verifies the readback is `(255, 255, 0)`.

It doesn't touch K3's PWM or GPIO handles, and it runs before every UI launch. That's correct and idempotent. On `pwm_bl`, `actual_brightness` reports the stored brightness, so a spurious mismatch is unlikely.

Cold-path failure → exit and leave live stock in charge: correct. Warm-path failure: see M2.

The black-panel-at-cold-boot risk is **not a blocker**: K3 still runs at boot, its handles aren't the backlight, and killing it can't change the class state. sysfs readback can't prove the panel actually emits light, so the owner's visual check stays required.

## Housekeeping and an incident

My first extraction of the **L14** archive went into the WSL home dir (`/home/z/app`, `/home/z/SHA256SUMS`) because of a quoting bug in my command. Both paths had birth times from that moment, and the tree held no files outside the archive, so nothing pre-existing was overwritten. I moved them to `/tmp/l14-review` and then deleted my `/tmp` review copies. Nothing in the repo or under `scratch/` was modified.
