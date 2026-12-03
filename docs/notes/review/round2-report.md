# Kobra S1 screen app v2: round-2 review

**Much better, with no confirmed blocker, but I would not run a real print yet.** Four new major problems remain, and starting a `.gcode.3mf` on the real machine is still unverified. Of the 29 round-1 findings, 19 are fixed, 9 partially fixed, and 1 (the supervised real print) is still open.

## How I tested
- **Real mode:** walked Home, Filament, Files, Start (including the slot picker), Controls (both tabs) and Settings. The only command sent was Light off then on.
- **Fake mode:** everything else, with POSTs swallowed by the proxy. I never completed a hold-to-delete.
- **Instrumented run:** for one finding I ran the unmodified deployed app under a logging wrapper (`/tmp/r2run.py`, since removed) in fake mode.
- **Restored:** `kobra-ui.sh` and `python main.py` are running against :7125, `/tmp/fake.json` and the fakemoon process are gone, and the final screenshot shows Home. State is standby, targets 0, light on, backlight 255, with 29 `.gcode.3mf` and 14 sample files intact.
- **Left different:** I deleted `/tmp/fakemoon.py` from the printer, so re-copy it before using `kfake.sh` again. `/tmp/ktouch.py` is still there.
- **Not tested:** a real print (start, pause, resume, cancel, complete), whether Rinkhals accepts a `.gcode.3mf` start, real load/unload/dry/jog/home, reboot, "Anycubic screen", "Restart screen", and a completed delete.

Code is under `/home/z/kobra/project/app/`. Screenshots are under `/home/z/kobra/scratch/shots-app/`; file names below are relative to that folder.

## 1. Round-1 verification

| # | Finding | Status | Evidence |
|---|---|---|---|
| 1 | Files can't start with current ACE loadout | Fixed | Black PLA file auto-maps to Slot 3; picker and hold "Start anyway" work; grid and Start agree (`r2-start-plinth.png`, `r2-picker.png`, `r2-start-mismatch.png`). See N1. |
| 2 | Owner's `.gcode.3mf` files missing | Fixed (listing only) | 43 files, newest first (`r2-files1.png`). The actual start is unverified. |
| 3 | Offline screen dead end | Fixed | Buttons and IP appear after 45 s (`r2-off-55s.png`, `r2-off-print.png`). A stuck `startup` never gets them (N14). |
| 4 | Error screen dead end / wrong text | Fixed | Print error shows `print_stats.message` with OK and Files; shutdown text wraps and updates live; `startup` shows "Starting up…" (`r2-err-print.png`, `r2-err-shutdown.png`, `r2-startup.png`). |
| 5 | Accidental heating / unguarded mid-print | Fixed | "−" at Off sends nothing; +/+/+/− sent 200, 205, 210, 205; presets dimmed and inert while printing (`r2-pr-controls.png`). |
| 6 | Reboot or supervisor can kill a print | Fixed | Reboot and Anycubic screen dimmed while printing (`r2-pr-settings.png`); `kobra-ui.sh:17,22` uses `wget -T 3` and treats unknown as printing. |
| 7 | Dimmed-screen tap presses through | Fixed | Wake tap and a 1.6 s wake-hold on Stop sent nothing; the next tap paused. |
| 8 | No feedback / errors; Start unguarded | Fixed | "Starting…", "Pausing…", "Stopping…" states; Moonraker's error text in a toast; Start replaced by "Printer busy"; double-tap Pause sent one pause (`r2-s-starting.png`, `r2-s-error2.png`, `r2-p-pausing.png`). |
| 9 | Render exception freezes UI | Fixed | Nulls everywhere caused no exception; a forced exception gave the fallback screen with one log entry (`r2-fallback2.png`); log rotates. |
| 10 | Network on UI thread | Fixed | With Moonraker hung, a rail tap navigated within 1 s. |
| 11 | One slow poll means "Connecting…" | Fixed | Offline only after 3 failures (about 13 s). No "reconnecting" hint in between; `stale` is set but never read (`moon.py:229`). |
| 12 | Print screen stale | Fixed | Gate change 3 to 2 updated spool, label and button (`r2-tune-vanish.png`). |
| 13 | After Menu, later prints don't open print screen | Fixed | Second print opened the print screen (`r2-second-print.png`). |
| 14 | Metadata cached forever | Fixed | Keyed by `modified`; failures retried after 20 s (`moon.py:303-323`). See N4. |
| 15 | Missing owner functions | Partial | Added: load, unload, dry, home, jog, motors off, pause reason, starting phase, delete, sort, Wi-Fi name/signal. Still missing: extrude/retract, fans, Tune beyond speed, folders, USB. |
| 16 | Frozen stock UI during a real print | Not tested | Out of scope again; still the largest unknown. |
| 17 | Hold can't be aborted | Fixed | Slide-off at 0.4 s gave PRESS_LOST and no cancel; fill animation visible (`r2-hold.png`). |
| 18 | Files grid readability | Partial | Sort, wording ("No ABS loaded") and empty state fixed. Names are still one line of about 16 characters, so pairs look identical (`r2-files-az.png`, `r2-files-az-p5.png`); pager is 64×60. |
| 19 | Print title 144 px | Fixed | 388 px wide. |
| 20 | Light pill never updates | Fixed | Icon went white within 1 s of off and stayed correct; two quick taps sent off then on. |
| 21 | Home details | Fixed | Status variants, play icon, tappable hero, 20 px progress line (`r2-home-stopped.png`, `r2-home-printing.png`, `r2-err-ok.png`). History is still empty on this printer. |
| 22 | Settings | Fixed | Firmware 2.7.2.7 shown; cards outlined, not filled; no shell fork on render (`r2-settings.png`). |
| 23 | Done screen | Fixed | Keyed by print sequence; same file printed twice showed Done twice (`r2-done1.png`, `r2-done2.png`). |
| 24 | Runtime budget | Partial | CPU 2.4% over 60 s, nice 10, K3SysUi pid cached. RSS is 25–27 MB against a 20 MB budget; hero numerals still tiny_ttf at 120 px. |
| 25 | Backlight and clock | Fixed | 255 written at start; `time.monotonic()` used. |
| 26 | `app.sh` | Fixed | `start` no longer paints "stopped"; pidfiles with cmdline check. |
| 27 | Supervisor edge cases | Partial | Static IP works, waits for Wi-Fi indefinitely, K3 redraw invalidates, `.out` rotates. TZ still hard-coded (`kobra-ui.sh:9`). |
| 28 | Design-rule deviations | Partial | Presets 64 px, Tune buttons filled, outside tap closes, outline no longer shifts content, thumbnails fitted, "In toolhead" when idle. Still: pills and tabs 48–52 px visual, CJK names in a lighter weight (`r2-start-4col.png`). |
| 29 | Dead code | Partial | `version` and `modal` gone. Left: `stale`, and polled but unused `is_active`, `file_path`, `display_status.message`, `mmu.tool`, `mmu.action`. |

## 2. New findings, most severe first

### Major

**N1. Multi-colour files silently collapse onto shared slots** (usability/code, `main.py:925-931, 1134-1140`). Confirmed on panel.
- The 4-colour, 14 h, 357-swap sample "陀螺" shows four green ticks and a white "Start print" with Blue, Green and Yellow all on Slot 2 (grey). Start sent `MMU_TTG_MAP MAP=1,1,2,1`.
- `plan()` falls back to an already-used slot when no unused matching slot exists, and still reports "ok".
- Evidence: `r2-start-4col.png`.
- Fix: add a "shared" status when a tool lands on a slot another tool already uses. Show it as a warning ("3 colours share Slot 2") and make Start a hold, as for a material mismatch.

**N2. Load/Unload leave the nozzle hot and report "done" even on failure** (code/safety, `main.py:1255-1262`, `moon.py:337-338, 367-369`). The posted script is confirmed in fake mode; the consequence is code-derived from Rinkhals' source.
- The app posts `MMU_LOAD GATE=1\nM104 S0` as one script. Rinkhals' handler (`kobra.py` `handle_gcode`) splits it on whitespace, treats `M104` and `S0` as arguments of `MMU_LOAD`, and never forwards them.
- Rinkhals heats with `M104 S&lt;gate temp&gt;` and never turns it off (`mmu_ace.py` `_ensure_extruder_temp`). So after a Load or Unload from cold the nozzle stays at 170–240° indefinitely, unless GoKlipper cools it itself, which I did not verify.
- `_on_gcode_mmu_load`, `_on_gcode_mmu_unload` and the dryer handlers catch their own errors and return success. The toast therefore says "Load slot 2: done" or "Dryer on" after a heating timeout or feed failure.
- Evidence: `/tmp/fake-posts.log` lines; `r2-f-load.png`.
- Fix: send `M104 S0` as a separate command after the load returns. Confirm success from state (`mmu.gate`, `dryer_status`) before showing "done".

**N3. A print not started from the panel can show the wrong file name and time left** (code, `main.py:1429-1434`). The code path is confirmed on panel with a synthetic filename.
- `started_file` is never cleared. `cur_file()` falls back to it whenever `print_stats.filename` contains `.3mf_temp` and isn't in the file list.
- After starting 陀螺 from the panel (fake), a "print" of `0916-2222-02_right…gcode.3mf_temp/plate_1.gcode` showed "陀螺" and "13h 23m left".
- After an app restart mid-print the fallback is empty, so the title would be "plate 1" with no estimate (code-derived).
- This depends on the firmware reporting `.3mf_temp` names, which the code assumes; I couldn't observe a real one.
- Evidence: `r2-stale-name.png`.
- Fix: clear `started_file` when a print ends. Use it only while the start is pending or for the print that follows it; otherwise derive the name from the `X.gcode.3mf_temp` path.

**N4. A file whose metadata can't be read can never be started** (code-derived, `main.py:1102-1104`, `moon.py:307-323`).
- If the fetch fails (Moonraker 404 "Metadata not available", or a 3mf without `Metadata/slice_info.config`), `meta()` stays `None`. Start then shows a dimmed "Reading file…" forever, retrying every 20 s, with no message.
- Round 1's v1 rendered and started such files.
- Fix: after a failed fetch return an empty-but-known metadata dict (with one row "Filament: pick a slot") so Start is offered, and show "Couldn't read this file's details".

### Minor

**N5. Taps that land during a background re-render are dropped** (code, `main.py:709-745, 766-772`). Confirmed on panel.
- 6 of 24 scripted taps were lost when a state change triggered a rebuild at the same moment, plus one unscripted lost tap earlier.
- With the logging wrapper: the indev PRESSED fires right as `render` ends, but the tapped object gets no PRESSED or CLICKED.
- Rebuilds take 85–440 ms. They happen about 0.9 s after each Files page turn (metadata arriving), on every gate change during a print, and every 30 s on Settings (Wi-Fi dBm is in the signature, `main.py:679`).
- Likely cause: the queued press is hit-tested against the new screen before its layout is computed.
- Fix: call `update_layout()` on the new screen before `screen_load`; update widgets in place for small changes; bucket signal strength in the Settings signature.

**N6. Tune dialog and slot picker close themselves on any background re-render** (`main.py:1143, 1540`). Confirmed: Tune vanished when the active gate changed, which happens on every swap in a multi-colour print. Evidence: `r2-tune-vanish.png`. Fix: skip signature re-renders while an overlay is open, or parent overlays to `layer_top`.

**N7. A dimmed screen stays dim when the printer needs attention** (`main.py:565-568, 779-780`). Confirmed: brightness stayed 70 through a runout pause, a print error and a firmware shutdown. Fix: call `wake()` when the mode or pause state changes.

**N8. Toasts cover controls and truncate errors** (`main.py:783-802`). Confirmed.
- The toast sits at y 62–126 over the Files sort and pager row, the Controls tabs and the Start title.
- The "Starting the print…" toast stays for up to 100 s.
- Rinkhals' rejection text is cut to two lines and disappears after 12 s.
- Evidence: `r2-s-starting-startscr.png`, `r2-m-toast.png`, `r2-s-error2.png`.
- Fix: move toasts to the bottom or shrink them; keep errors until tapped; allow three lines.

**N9. Home shows the wrong file while starting** (`main.py:962-993`). Confirmed: after starting 陀螺, Home said "Starting…" over "Base plinth" (the newest file). Evidence: `r2-hold.png`.
- There is also no cancel during the pending start (up to 100 s), and a start that silently never begins times out with no message (`main.py:654`).
- Fix: show `started_file` in the hero while pending, and toast "The printer didn't start" on timeout.

**N10. Pause reason is cut to one line** (`main.py:1460, 1529`). Confirmed: "Paused: Filament runout on gate 2: load a ne…". Evidence: `r2-p-paused.png`. Fix: allow two lines, and shrink the hero while paused if needed.

**N11. Filament actions have no busy state** (`main.py:1236-1253`). Confirmed: two taps on Unload posted two unloads. Load is also offered for the slot already in the toolhead. Fix: track a pending filament operation and dim the buttons until it returns.

**N12. One command queue: a long load or home blocks everything else** (code-derived, `moon.py:329-338, 347-351`). A Load (up to 420 s) or G28 (180 s) holds Light, temperature, file refresh and Start behind it. The Light icon doesn't even flip, because `self.light` is set inside the job. Fix: give long G-code its own worker and set the optimistic light state in `send()`.

**N13. Jog can leave the printer in relative mode** (code-derived, `main.py:1347-1349`). `G91\nG1 …\nG90` is one script; if the move is rejected (out of range), standard Klipper aborts before `G90`. Fix: wrap with `SAVE_GCODE_STATE` / `RESTORE_GCODE_STATE`, or send `G90` separately afterwards.

**N14. Stuck firmware `startup` has no way out** (code-derived, `main.py:694-696, 1592-1593`). `offline_since` stays `None` while polls succeed, so the 45 s buttons never appear. Fix: time the `startup` state as well.

**N15. Dryer temperature follows the selected slot, not the whole box** (`main.py:1249-1253`). Confirmed: with a PETG slot selected the button offered 55°, with PLA in the other slots; an ABS/ASA slot gives 65° (code). Evidence: `r2-pr-filament.png`. Also, "since 1:38 PM" is the time the Filament screen first noticed the dryer, not when it started. Fix: use the lowest safe temperature across loaded slots and drop or correct "since".

**N16. Tool-map side effects** (code-derived, `moon.py:342-344`).
- `MMU_TTG_MAP` is sent before every start and persists in Rinkhals, so it also affects later prints sent via Moonraker from Orca or Mainsail.
- Rinkhals ignores a bad map silently (wrong length, or within 2 s of a reset), so the print would start on the old map.
- Fix: send it only when it differs from the current map, and re-read `mmu.ttg_map` before posting the start.

**N17. "Starting" heuristic can linger** (code-derived, `main.py:1511`). The hero says "Starting / Leveling and loading filament" until layer &gt; 0 or progress ≥ 1%. A file without layer info on a long print would show this for minutes while printing. Fix: also leave "Starting" once `print_duration` advances.

**N18. Misleading lock texts** (code-derived, `main.py:1326-1328, 1234-1235`). The Move tab says "Use Pause first if you need to get at the print", but Move, Load and Unload stay locked while paused (`r2-pr-move.png` shows the text while printing). Fix: reword, or allow them while paused.

### Polish
- **Disabled buttons are brighter than enabled ones** (`main.py:310-311`): DIM `0x3a3d43` against S `0x1c1f24`. This applies to the pager "&lt;", "Load · slot is empty", locked presets and "Printer busy" (`r2-files1.png`, `r2-filament.png`).
- **Home top bar:** "Starting…" runs into "Nozzle 23°" with no gap (`r2-s-starting.png`; `main.py:960`).
- **Home layout:** the second recent tile touches "All files" with 0 px gap (`main.py:1001, 1007`).
- **Filament help text is truncated:** "Put a spool in the ACE and it feeds itself …" (`main.py:1213-1214`).
- **Done screen:** "Finished at" uses the current clock on each re-render (`main.py:1566`).
- **Error screen:** doesn't name the file that failed.
- **Files tile:** the 4-colour tile cuts the time to "14h …".
- **Progress bar at 0%:** the knob hangs off the left edge (`r2-p-starting.png`).
- **Toast text:** single-line text sits at the top of the box, not centred.
- **`_meta_3mf`:** only reads `plate_1` (`moon.py:126, 138`).
- **Thumbnail cache:** old-mtime versions of a re-sliced file are never pruned.

## 3. Verified OK
- **Touch-axis reset:** tapping the same pixel before and after an app restart registered at 53,207 both times, not 0,0.
- **Hold:** 0.5 s does nothing; slide-off cancels; a full hold fires once; the fill animates; Delete is hold-only and guarded for the printing file.
- **Wake swallow:** covers taps and holds. After a wake-hold longer than 8 s that loses its RELEASED, taps worked again (the next tap was itself a wake tap in that run; per the code at most one extra tap is lost at the production dim timeout).
- **Start sequence:** `MMU_TTG_MAP MAP=2,1,2,3` then `print/start?filename=…gcode.3mf`, URL-encoded correctly. A rejected start returns to "Ready" with the reason.
- **Starting phase:** "Heating the bed 41° → 60°" updates live.
- **Print-state actions:** pause, resume and stop pending states work; the Tune M220 command works.
- **Temperature pending target:** accumulates correctly on rapid taps.
- **Move tab:** jog is dimmed until homed. Posted commands are `G28`, `M84` and `G91/G1/G90` with F6000 for X/Y and F600 for Z.
- **Offline:** 3-failure hysteresis; "A print was running…" text; force buttons labelled "stops a print"; clean recovery.
- **Sorting:** the name-prefix date sort gives a correct newest-first order; A to Z works; all 43 files load metadata and thumbnails.
- **Supervisor and `app.sh`:** read correctly; this boot logged "Wi-Fi up after 8s".

## Could not reconcile
- **Slot 4** reads Empty on the panel. Moonraker reports `gate_status [1,1,1,0]` while still listing blue PLA for that gate. Either the spool isn't seated or the ACE is reporting it wrongly; worth a look at the machine.
- **Dryer commands in the log:** `/tmp/kobra-ui.log` already had `MMU_DRYER_START` and `MMU_DRYER_STOP` at 13:20, before my session. Those were not mine.