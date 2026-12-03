# Kobra S1 screen app: code review and on-panel usability test

**Not ready to print with.** Two blockers stop the owner starting most jobs, and several safety and stuck-screen problems follow. Both earlier fixes (Wi-Fi wait, `box()` click-through) hold up.

## How I tested
- **Real mode:** I walked Home, Filament, Files (3 pages), Start, Controls and Settings on the panel. The only command sent to the printer was Light off, then on again.
- **Other states:** I ran a throwaway fake Moonraker on the printer (`127.0.0.1:7199`) that forwards reads, overlays status, and swallows every POST. That let me press Pause, Stop, Start, presets and +/− safely.
- **Log entries to ignore:** the `sent pause/cancel/start` lines and about 116 tracebacks in `/tmp/kobra-ui.log` between 12:22 and 12:36 are from that test. Nothing reached the printer. I appended one line to the log saying so.
- **Restored:** fake server and temp files removed, `app.sh start` run. Supervisor and `python main.py` are running, state is standby, targets 0, light on, backlight 255, and Home is showing.
- **On arrival:** the printer had been up 2 minutes and `/tmp/ktouch.py` was gone, so I re-copied it.
- **Not tested:** a real print, real cancel, real heating, reboot, "Anycubic screen", "Restart screen".

Paths: code is under `/home/z/kobra/project/app/`. Screenshots are under `/home/z/kobra/scratch/shots-app/`; file names below are relative to that folder.

## Findings, most severe first

### Blockers

**1. Most files cannot be started with the current ACE loadout** (usability/code, `main.py:698-738`)
- A single-colour file sliced with an ACE profile has `referenced_tools: []` and `mmu_print: 1`. The code then assumes tool 0 = slot 1 and requires slot 1's material to match.
- Slot 1 holds PETG, so the PLA files I opened (spider, 快拆工具, 陀螺) show a dimmed "Fix the filament first" with no override. Grey PLA sits in slot 2 but there is no slot picker, which the mockup `13-start-mismatch.png` has. Of the files I opened, only Benchy_PETG offered Start.
- The Files grid shows no warning for these same files (`missing()` returns None when tools is empty, `main.py:659-661`), so grid and Start screen disagree.
- `mmu.ttg_map` is ignored; slot = tool is assumed.
- Evidence: `r-start-spider.png`, `r-home-tile-text.png`, `r-start-top.png`, `r-start-petg.png`.
- Fix: add the inline slot picker (set the tool-to-gate map before start), or at least let single-colour files choose any loaded slot, plus a "Print anyway" option. Use the same check in the grid and on Start.

**2. The owner's own sliced files do not appear** (usability/code, `moon.py:86`)
- `/userdata/app/gk/printer_data/gcodes/` holds 29 `.gcode.3mf` files from Anycubic Slicer Next, the newest dated 1 Dec. Moonraker's file list returns only the 14 Anycubic `test_model/*.gcode` samples.
- Home's hero "newest file" is therefore an Anycubic demo model. `short_name()` already strips `.gcode.3mf`, so this was expected to work.
- Evidence: `r-files1.png` ("14 files").
- Fix: either list `*.gcode.3mf` from disk and confirm Rinkhals can start them, or make OrcaSlicer upload via Moonraker the supported route and say so on the empty state.

### Major

**3. The offline screen is a dead end** (usability/safety, `main.py:1010-1019`)
- "Connecting to the printer…" has no buttons at all. If Moonraker dies or hangs, the panel is stuck there with touch grabbed and the stock screen frozen.
- This also applies mid-print: there would be no Pause or Stop on the panel.
- Evidence: `p-offline.png`.
- Fix: after about 60 s add hold-to-Reboot, "Anycubic screen" and the IP address. Mid-print, keep Pause and Stop available.

**4. The print-error screen is a dead end and shows the wrong text** (code/usability, `main.py:412-413, 1021-1035`)
- When `print_stats.state` is `error`, the only exits are "Restart firmware" and a reboot into the stock screen. There is no Menu or Dismiss.
- The message prefers `webhooks.state_message`, so a failed print with message "Extruder not hot enough" displayed "Printer is ready".
- The message is built once and never refreshed. Changing to a Klippy shutdown still showed "Printer is ready".
- Line 1032 overrides the WRAP set on line 1031 with CLIP. A long single-line message is cut at the right edge, and multi-line text is cut mid-line at 180 px.
- Klippy `startup` also shows a red "PRINTER STOPPED".
- Evidence: `p-error-print.png`, `p-error-shutdown.png`, `e-longline.png`, `p-error-shutdown2.png`, `p-startup.png`.
- Fix: prefer `print_stats.message` when webhooks is ready, wrap the text, re-render when the message changes, add a Dismiss/Home button for print errors, and treat `startup` as "starting".

**5. Controls can heat by accident and are unguarded during a print** (safety, `main.py:791-798, 811-819`)
- "−" with target Off sends `M104 S200` (nozzle) or `M140 S55` (bed). I confirmed both against the fake server.
- All presets, including "Off", are live single taps while printing. One tap mid-print turns the nozzle off.
- +/− read the target from the 1 Hz poll, so quick repeated taps send the same value again (code-derived; my test of this pinned the target, so it is not proof).
- Fix: "−" at Off does nothing; keep a local pending target; lock or confirm heater changes while printing.

**6. A print can be killed by Reboot or by the supervisor** (safety, `main.py:848, 857-858`; `kobra-ui.sh:9, 40-42`)
- Settings shows Reboot (hold) fully enabled during a print, while "Anycubic screen" is correctly dimmed. Evidence: `p-settings.png`.
- The supervisor's `printing()` asks Moonraker with `wget` and no timeout. If Moonraker is down, it reads as "not printing", so three app crashes in 60 s trigger a reboot mid-print. If Moonraker hangs, the supervisor hangs with no screen.
- Fix: block Reboot while printing. In the supervisor use `wget -T 3` and treat "can't tell" as printing.

**7. Tapping a dimmed screen presses whatever is under the finger** (safety, `main.py:386-390, 465-468`)
- After 180 s the backlight drops to 70. I tapped at Pause's position on the dimmed print screen and the app sent a pause.
- Fix: swallow the first touch after a dim (full-screen clickable layer while dimmed).

**8. No feedback or error for any command; Start is unguarded** (usability, `moon.py:118-140`; `main.py:733-745, 933-942`)
- Pressing "Start print" returns to Home showing "Ready", with nothing indicating a start is in progress. Failures are only logged. Evidence: `s-after-start.png`.
- Rinkhals can reject a start with a readable reason (for example an empty gate), and that text never reaches the screen.
- Start is offered while already printing and does send a start. Evidence: `p-start-pressed-while-printing.png`.
- Pause gives no "Pausing…" state; two taps sent two pauses. When the screen re-renders, Resume appears under the same finger.
- Commands run on one queue with 30 s timeouts, so a slow start delays a following Stop or Pause.
- Fix: show a pending state ("Starting…", "Pausing…"), surface Moonraker's error text, disable Start unless idle, and send cancel/pause outside the queue.

**9. Any exception while building a screen freezes the UI permanently** (code, `main.py:423-444, 535-542`)
- With `extruder.temperature: null`, `round(None)` threw inside `render()`. The old screen stayed up with stale values and navigation did nothing.
- Every 500 ms tick retried: about 2 tracebacks per second, RSS growing about 10 kB/s from orphaned screens, and the log growing about 100 kB/min.
- The log is on tmpfs with no size limit (`main.py:19`), so this eats RAM. The supervisor never notices because the process stays alive.
- The same pattern exists for `'%d' % None` in `scr_done` and `scr_controls`.
- Evidence: `e-nulltemp.png`.
- Fix: in `render()` catch the exception, delete the half-built screen, and show a small fallback screen; exit non-zero after N failures. Coerce numbers with `or 0`. Use a rotating log.

**10. Network calls run on the UI thread** (performance, `main.py:510-514, 595, 613, 644, 684`; `moon.py:83-104`)
- `nav('files')` calls `refresh_files()` directly (two requests, 6 s timeout each). `meta()` is synchronous with an 8 s timeout, up to 6 calls per Files page.
- With 3 s Moonraker latency, a tap on Files changed nothing for more than 5 s, gave no pressed feedback, and two taps made during the freeze were lost. Evidence: `z-slow-2s.png`, `z-slow-5s.png`, `z-slow-12s.png`.
- Fix: fetch metadata and refresh files on the worker thread and re-render when the cache fills.

**11. One slow poll flips the whole UI to "Connecting…"** (code, `moon.py:59, 68-69`; code-derived, not reproduced)
- A single 4 s timeout sets `online: False` and replaces the screen.
- Rinkhals' `mqtt_print_file` blocks Moonraker's event loop for up to 30 s at print start, so this is likely right after pressing Start.
- Fix: require several consecutive failures (about 10 s) and show a small "reconnecting" indicator before replacing the screen.

**12. The print screen goes stale** (code, `main.py:452, 895-942`)
- Active filament, slot label, accent colour and "Speed N%" are built once and only rebuilt on a pause change.
- After the active slot changed from 2 to 3, the screen still showed "Grey PLA · Slot 2". After speed changed to 125% it still said "Speed 100%" until an unrelated re-render.
- If the print starts before a slot is loaded, the screen shows the slicer colour ("Blue", "ACE Pro") for the whole print.
- Evidence: `d-print-gatechanged.png`, `p-speed125.png`, `p-starting.png`.
- Fix: include gate and speed in the print-mode signature, or update those widgets in `u()`.

**13. After using Menu once, later prints never open the print screen** (code, `main.py:411, 893`)
- `self.browse` is only cleared by "Back to print" or a start from the panel. A second print (as if sent from the slicer) stayed on Home.
- Evidence: `q-3-second-print.png`.
- Fix: reset `browse` when a print ends or a new one begins.

**14. File metadata is cached forever, including failures** (code, `moon.py:95-104`; `main.py:486-488`)
- A re-sliced file with the same name keeps the old time, thumbnail and filament requirements, which feed the Start check.
- A fetch that fails once (for example while Moonraker is still extracting metadata after upload) is cached as `{}` until the app restarts.
- `files_sig` only sees the count and the first path.
- Fix: key the cache by path plus `modified`, don't cache failures, and include `modified` in the signature.

**15. Functions an owner needs at the printer are missing** (usability, versus DESIGN.md "Screens in scope")
- Filament: no load, unload or dryer; tiles only select. Evidence: `r-filament.png`.
- Controls: no move/home, extrude/retract, fans or motors off. Evidence: `r-controls.png`.
- Tune: speed only.
- Paused: no reason shown (runout and similar; `mmu.reason_for_pause` and `print_stats.message` are unused).
- No starting phases (heat, probe).
- Files: no delete, sort, folders or USB, although Home's empty text says "plug in a USB stick".
- Settings: no Wi-Fi name or signal.

**16. Untested risk: the frozen stock screen during a real print** (supervisor/architecture)
- K3SysUi is a JSON-RPC peer of the firmware (`/tmp/gkui.log`). While it is stopped it cannot answer firmware dialogs such as runout or print-finished confirmation.
- Rinkhals has a retry for start error 10101 "task still active", which suggests a second print may be refused until something acknowledges the first.
- It is also unknown whether `complete` reverts to `standby` on its own, which would make the Done screen vanish.
- This needs a supervised real print: start, pause, resume, cancel, complete, then a second start.

### Minor

**17. Hold cannot be aborted by sliding off** (`main.py:215-218`)
- I pressed Stop, slid to mid-screen at 0.3 s, kept the finger down, and cancel still fired at 1 s. The same applies to Reboot.
- Fix: clear `PRESS_LOCK` on hold buttons, or cancel when the finger leaves the button. A fill-up progress indicator would also help.

**18. Files grid readability** (`main.py:627-655, 671`)
- Names are cut to about 14 characters, so "Shark Beer Bottle …" PLA and ABS look identical. Evidence: `r-files2.png`.
- The warning is cut to "needs bl…" and its wording names the file's colour ("needs blue PLA") when the real issue is slot 1's material. Evidence: `r-files1.png`.
- "Newest first" is meaningless here: all sample files share one timestamp.
- No empty-state text. Evidence: `s-files-empty.png`.
- Pager buttons are 64×48.

**19. Print-screen title is 144 px wide** (`main.py:524`): "spider_PLA…", "陀螺_PLA_0…". Give it its own line or shorten the Nozzle/Bed labels.

**20. Light pill never updates** (`main.py:529-530`)
- The light was off but the sun icon stayed yellow 9 s later, until the next navigation. Evidence: `r-light-off2.png`.
- A quick second tap re-sends the same value, and the poll can overwrite the optimistic state.

**21. Home** (`main.py:574-616`)
- Status reads "Ready" for every non-printing state, including complete and cancelled.
- The "Print" button uses the replay icon.
- The hero image is not tappable.
- Moonraker history is empty on this printer (`count: 0`), so "last print / Print again" never appears.
- The progress line while printing is 18 px grey, against the live-readings rule.

**22. Settings** (`main.py:830-848`)
- The firmware version is truncated away: "Kobra S1 Combo · firmware …". Evidence: `r-settings.png`.
- The four info cards are filled but not tappable.
- `wifi_ip()` forks a shell on the UI thread on every render.

**23. Done screen** (`main.py:414, 974-1007`)
- Content is static: switching complete to cancelled still showed "DONE".
- `done_seen` is keyed by filename, so reprinting the same file from the slicer after dismissing skips the Done screen.

**24. Runtime budget from DESIGN.md is missed**
- Measured RSS 25.6 MB (budget 20 MB or less).
- About 4% CPU on a static print screen (238 ticks in 60 s; budget under 5%).
- nice 0 (spec says 10).
- `keep_stock_paused()` scans all of `/proc` on the UI thread twice every 5 s (`main.py:463-464`).
- Hero numerals use `tiny_ttf` at 120 px; the spec calls for pre-rendered bitmap digits.

**25. Backlight and clock** (`main.py:325, 465-468`)
- Brightness is not reset to 255 at startup, so a crash while dimmed leaves the screen dim, and touching won't restore it.
- Idle time uses `time.time()`. The boot log shows the app starting with the clock in 1970, so the NTP jump dims the screen immediately.
- Fix: write 255 at startup and use `time.monotonic()`.

**26. `app.sh`** (`app.sh:14, 28-31`)
- `start` calls `stop`, which paints "SCREEN APP STOPPED — Restart the printer". That stays up for 10 s or more on every start. Evidence: `z-restart-4s.png`.
- `kill_by_name main.py` matches any process with `main.py` in its command line.
- Fix: only paint in a real stop; use a pidfile.

**27. Supervisor edge cases** (`kobra-ui.sh:15-27, 33`)
- `wifi_up` requires a `udhcpc` process on wlan0, so a static IP means the app never starts.
- After 240 s without Wi-Fi it exits for good, even if Wi-Fi returns later.
- If K3SysUi restarts and draws before the 5 s re-pause, nothing forces a full redraw.
- The timezone is hard-coded in two places.
- `kobra-ui.out` grows without limit.

### Polish

**28. Design-rule deviations**
- Top-bar pills are 48 px high and presets are 60 px (rule: 64 px or more).
- Tune dialog buttons have the same fill as the panel, so they read as plain text, and tapping outside doesn't close it (`main.py:964-972`). Evidence: `p-tune.png`.
- A bordered tile shifts its content by 3 px (`main.py:757, 711`).
- CJK filenames render in a lighter weight than Latin ones.
- Filament shows "Feeding" for a slot that is merely loaded, and "from the spool tag" even for manually set colours.
- Thumbnails that aren't 230×110 are centre-cropped, not fitted (`main.py:297-307`, code-derived).

**29. Dead code**
- `Moon.version` and `App.modal` are never used; `modal` is always None, so its guard at `main.py:458` does nothing.
- `pause_resume`, `fan` and the dryer fields are polled but unused.

## Verified OK
- **Wi-Fi fix:** on this boot `/tmp/kobra-ui.out` shows "Wi-Fi up after 8s (192.0.2.147); taking over the screen". `wpa_supplicant` and `udhcpc` on wlan0 are running, SSH worked throughout, and the wait logic (K3SysUi up, then supplicant, DHCP client and IPv4) reads correctly.
- **`box()` click-through fix:** taps on the text, icon and corner of Pause, Stop (hold), Cancel, rail items, pills, file tiles, recent tiles and slot tiles all registered.
- **Hold timing:** a 0.4 s press on Stop does nothing; a 1 s or longer hold sends cancel once.
- **Navigation:** Files paging forward and back, Start to Cancel or the Files pill, Menu to "Back to print", Done to Print again or Home, and slot strip to Filament with the slot selected all work.
- **Missing data:** no ACE object gives four "Empty" slots without a crash; an empty file list is handled; files without metadata or thumbnails render; CJK names render and their metadata loads.
- **Threading:** `state` and `files` are swapped atomically and `_meta` is touched only by the UI thread. I found no crash-level race.
- **Guards that work:** "Anycubic screen" is disabled mid-print and re-checked in `to_stock()`; the nozzle is capped at 300 and the bed at 110.
- **Text and commands:** the 18 px text floor holds everywhere I looked. Print-control commands are standard Moonraker calls, and G-code is limited to M104, M140 and M220.
- **Supervisor:** "Restart screen" exit code 3 restarts without counting as a crash. `app.sh stop` kills the supervisor before the app, so there is no respawn.