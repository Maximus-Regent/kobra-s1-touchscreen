# Kobra S1 touchscreen UI: first-time-owner walkthrough (fable-walk1)

**Verdict: FAIL, narrowly.** No blockers. Five of the six journeys can be completed by a non-technical owner without help. The Filament journey cannot: a runout mid-print leaves the owner with contradictory instructions, and the Start screen says a slot "Matches ✓" when its colour is different from the file's. Fixing M1–M3 below would turn this into a PASS on the host renderer.

| | Count | |
|---|---|---|
| BLOCKER | 0 | Every destructive action (Stop, Delete, Reboot, Stock screen) needs a 1 s hold; every journey has a way through. |
| MAJOR | 7 | M1 runout recovery, M2 "Matches ✓" on the wrong colour, M3 loaded colour invisible on Home, M4 clipped hint, M5 offline screen has no explanation, M6 wrong advice on a refused jog, M7 Wi-Fi row truncation. |
| MINOR | 16 | Mostly wording and small state labels. |
| DELIGHT | 14 | |

## How this was tested

- **App under test:** `scratch/integ/stack/L16-printmode/app/` (`main.py` sha256 `ba692e8faf46c40e…`), unmodified. The brief named L11-r5-waiting "or the newest `L1x`"; newer layers kept landing during the walk, so the whole walk was run on L11, then L12, then L16. All screenshots and logs here are the L16 run.
- **L17-adaptive-rich and L17.1-touch-grab appeared after the last run and were not walked.** A diff against L16 shows 135 changed lines in `main.py`, none of them in a call that puts text or a button on screen, so the findings should carry over. Not verified by running.
- **L12 vs L16:** screen text is identical except the offline "Stock screen" caption, which reads "Hold · restarts" in L12 and "Hold · stops a print" in L16 while a print is running.
- **Printer:** an isolated in-process fake Moonraker (`harness/fakeprinter.py`), on a free local port, no upstream. `scratch/design/host/run.sh` was **not** used because it opens an ssh tunnel to the real printer. Nothing touched the printer.
- **Renderer:** host LVGL 9.3 build, 800×480, screenshots taken from the framebuffer. Touches are injected as pointer down/up at the centre of the control a finger aiming at the word would hit.
- **Boot player:** it is an ARM binary and does not run on the host. Steps 01–05 are its pre-rendered frames decoded from `boot-assets/startup.raw` and `status.raw`. They show what each stage looks like, not the timing or the transitions.
- **Not judged here (host artefacts):** frame rate and animation timing, real touch feel, backlight dimming, storage figures, heaters cooling down (the fake does not model it), and the "Dims after 150 min" line in Settings (my test setting).
- **Starting state:** ACE slots 1 White PETG, 2 Black PLA, 3 Orange PLA, 4 empty; 8 files; Wi-Fi "HomeWiFi" at 192.168.1.42.

Reproduce: `wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/review/fable-walk1/harness/run.sh j1 j2 j3 j4 j5 j6`. Raw per-step label dumps are in `log-j1.txt` … `log-j6.txt`.

---

## Findings, ranked

### BLOCKER

None.

Checked specifically for risky actions without confirmation:

| Action | Guard | Step |
|---|---|---|
| Stop a print | 1 s hold with a visible sweep; a short tap or early release does nothing | [36](step-36.png), [37](step-37.png), [38](step-38.png), [39](step-39.png) |
| Delete a file | "Hold 1 s" | [15](step-15.png), [17](step-17.png) |
| Reboot printer | Hold; while printing it is labelled "Hold · ends print" | [98](step-98.png), [102](step-102.png), [119](step-119.png) |
| Stock screen | Hold | [100](step-100.png), [101](step-101.png) |
| Move / Home all / Motors off during a print | Disabled with "Moving is off during a print." | [33](step-33.png) |
| Start a second print during a print | Disabled: "Start print · after the current print" | [31](step-31.png) |

Single-tap with no confirmation, judged acceptable: Start print, Load, Unload, Dry 4 h, temperature presets, Motors off, Restart screen, Restart firmware. See m3 for the one I would reconsider.

### MAJOR

#### M1. Runout during a print: the two screens contradict each other, and there is no way back to Resume from Filament

<img src="step-65.png" alt="Earlier Print screen paused on filament runout" width="760">
<img src="step-66.png" alt="Earlier Filament screen during filament runout" width="760">

Steps [65](step-65.png)–[71](step-71.png).

- The print screen headline is cut off: "Filament run…" (the label "Filament runout" does not fit its 184 px box). This is the normal case, not an edge case.
- The print screen says "Load a new spool, then tap Resume." The owner goes to Filament, where the button reads "Load / unload · after the print" (disabled) and the hint is "Put a spool in to load it." One screen says load now, the other says loading is off until the print ends.
- Filament has no "Back to print" or Resume. The route back is Home → "Back to print" → Resume, three taps the owner has to discover.
- After the new spool is in, the slot status still says "Feeding" while the print is paused ([68](step-68.png), [70](step-70.png)).
- SPEC line 406 asks for a hollow warning ring and "Slot 2 · ran out" on the slot; check the panel build shows it.

**Expected:** one consistent instruction on both screens, and Resume reachable where the owner ends up.
**Suggested fix:** shorten the headline so it fits ("Out of filament" or a two-line label). On Filament during a runout pause, replace the disabled button with a status line such as "Slot 2 ran out. Put a new spool in slot 2; the printer feeds it by itself." and show a primary "Resume print" (or "Back to print") button there once the slot reports filament. Show "Ready" rather than "Feeding" while paused.

#### M2. Start screen says "Matches ✓" when the slot's colour is not the file's colour

<img src="step-17.png" alt="Earlier Start screen showing material matches" width="760">
<img src="step-18.png" alt="Earlier slot picker showing the assigned orange spool" width="760">

Steps [17](step-17.png), [18](step-18.png). The file was sliced for Gray PLA. The row shows "PLA Gray" next to a green "Slot 3 · Matches ✓", and slot 3 holds **Orange** PLA. "Matches" means material only (SPEC line 354 specifies the caption, so this is as designed). The slot's real colour is visible only after opening the picker. An owner who trusts the green tick gets an orange print.

**Expected:** the row shows what is actually in the chosen slot, and a colour difference is stated.
**Suggested fix:** show the slot's own swatch and name in the row ("Slot 3 · Orange PLA"). Keep the green tick only when material and colour both match; otherwise use a neutral "PLA ✓ · colour differs" so the owner can accept it knowingly. No extra confirmation needed.

#### M3. The loaded filament's colour is not visible on the Home printer

<img src="step-11.png" alt="Earlier Home screen with filament loaded" width="760">
<img src="step-53.png" alt="Earlier Home screen after a filament load" width="760">

Steps [11](step-11.png) (nothing loaded) vs [52](step-52.png)/[53](step-53.png) (Orange loaded). The journey asks that the loaded colour is reflected on the Home printer. Only about 86 px of the tube tip changes, and to a pale tan that does not read as orange. The only other cue is a small dot before the colour name on the slot tile; nothing says "Loaded".

Caveat: the L12 README says the final hero and ACE art packs arrive in separate snapshots, so this may already be planned. Re-check on the panel.

**Expected:** a glance at Home tells which spool is in the nozzle.
**Suggested fix:** tint the whole tube from ACE to toolhead in the spool's saturated colour, and add the word "Loaded" (or "In nozzle") on the active slot tile.

#### M4. Controls while printing: the hint is cut off by the bottom of the screen

<img src="step-32.png" alt="Earlier Controls screen during a print" width="760">

Step [32](step-32.png). "Presets are locked while printing; −/+ still adjust." starts at y = 468 on a 480 px screen and is clipped, so the owner sees dimmed presets (SPEC line 382) and no readable reason.

**Expected:** the reason is fully readable.
**Suggested fix:** move the line above the preset rows or into the row caption, and shorten it ("Locked while printing. Use − / +.").

#### M5. Printer offline: no explanation and no advice

<img src="step-114.png" alt="Earlier offline screen with recovery actions" width="760">
<img src="step-119.png" alt="Earlier offline screen after a disconnect during printing" width="760">

Steps [114](step-114.png), [119](step-119.png). After 45 s the screen shows "Printer offline", "Printer address 192.168.1.42" and three buttons. It does not say what is wrong or what to try first. SPEC line 441 has the copy ("The printer’s software isn’t answering yet. / This usually clears within a minute.") and it is not on screen. In the mid-print variant the warning text sits tight against the address line.

The mid-print wording itself is good: "A print was running. It may still be running." and "Reboot · Hold · ends print".

**Expected:** one sentence on what is happening, then the actions in order of least harm.
**Suggested fix:** add the SPEC line 441 copy before 45 s. After 45 s: "The printer’s software has stopped answering. Try Restart screen first." Label each button with its consequence in every state, and add spacing between the warning and the address.

#### M6. A refused jog gives slicer advice and a raw firmware string

<img src="step-89.png" alt="Earlier move error card" width="760">

Step [89](step-89.png). Jogging past the end of travel shows "The move is outside the print area" with "Check the model position and printer settings in your slicer." and the raw "!! Move out of range". The owner pressed an arrow; there is no model or slicer involved.

**Expected:** an explanation that fits a manual move.
**Suggested fix:** for jog commands, "That’s as far as it goes in this direction." with a single OK, and no raw string. Better still, dim the arrow at the limit.

#### M7. Settings network row truncates the useful part, and "Not connected" is a dead end

<img src="step-103.png" alt="Earlier Settings screen with Wi-Fi details redacted" width="760">
<img src="step-104.png" alt="Earlier Settings screen with Wi-Fi disconnected" width="760">

Steps [96](step-96.png), [103](step-103.png), [104](step-104.png).

- With a normal-length name the row reads "Garden-Family-5G · 192.168.…": the IP address, the one thing people come here for, is lost. With a short name the signal word is cut to "st…".
- "Not connected" gives no next step. Nothing says Wi-Fi can only be joined from the stock screen.
- The info cards look like buttons and do nothing when tapped ([97](step-97.png)).

**Expected:** SSID and IP both readable; a disconnected owner is told where to fix it.
**Suggested fix:** put the IP on its own line, drop or iconify the signal word. When disconnected: "Not connected. Hold Stock screen below to join Wi-Fi." Either flatten the cards so they do not look tappable or make them open a detail view.

### MINOR

| # | Finding | Step | Expected / suggested fix |
|---|---|---|---|
| m1 | Error dialogs end with a generic "Try again when the printer is ready." that contradicts the specific message above it, plus "Log · /tmp/kobra-ui.log". | [61](step-61.png), [94](step-94.png), [128](step-128.png) | Drop the generic line when a specific one exists. Remove the log path from the owner-facing dialog. |
| m2 | Raw firmware messages start lowercase and sit under the friendly headline; error screens show an unlabelled QR code (SPEC line 432: it links to the Klipper log). "didn't" uses a straight apostrophe, the rest of the UI uses curly. | [122](step-122.png), [124](step-124.png) | Caption the QR ("Scan for the technical log"). Capitalise or hide the raw line. Fix the apostrophe. |
| m3 | Start has no cancel while "Starting…/Checking filament", and "Starting…" in the top bar touches the nozzle icon. | [19](step-19.png), [20](step-20.png) | Show Stop (hold) from the first second. Give the status text a fixed width or truncate before the icon. |
| m4 | A short tap on Stop or Reboot gives no feedback, so a first-timer may think the button is broken. The hold sweep itself is good. | [36](step-36.png), [98](step-98.png) | On short tap, flash the caption "Hold for 1 second". |
| m5 | Paused screen says "Left once resumed", which is awkward, and gives no reason for a user pause. | [25](step-25.png) | "40 m left after you resume". Add "Paused by you". |
| m6 | While heating, the big number is the target (60°) not the current temperature, and the slot says "Feeding" while only heating. | [21](step-21.png) | Show current → target as on step 20, and "Heating" until filament moves. |
| m7 | Home shows plain "Ready" while a filament load is in progress. | [49](step-49.png) | "Loading filament…" in the status. |
| m8 | With slot 3 in the nozzle, selecting slot 2 offers "Load" with no word that it will first unload slot 3. | [55](step-55.png) | "Swap to slot 2" or a caption "Unloads slot 3 first". |
| m9 | The "Dry 4 h" button caption "45° · PETG+PLA" is cryptic before the dryer is started. Once running, "Drying 45° · 4h 00m left" is clear ([62](step-62.png)). | [46](step-46.png) | "Dries all spools at 45°". |
| m10 | Light on/off is shown only by icon colour. | [91](step-91.png), [93](step-93.png) | Add "On"/"Off" or change the icon shape. |
| m11 | Jog pad has no direction hints; "Z bed" + and − do not say which way the bed goes. | [87](step-87.png) | Small "bed up"/"bed down" captions or arrows. |
| m12 | Done screen shows "1h 03m" with no label. | [131](step-131.png) | "Took 1h 03m". |
| m13 | Home status stays "Error" after the owner pressed OK on a failed print. | [123](step-123.png) | Return to "Ready" (or "Last print failed" on the file card) once acknowledged. |
| m14 | Boot frames mix "..." and "…". | [01](step-01.png)–[05](step-05.png) | Use "…" throughout. |
| m15 | After the boot player says "Connecting to printer…", the app shows the same words, then "Starting up…" again. It reads as going backwards. | [05](step-05.png)–[08](step-08.png) | Use a forward-only sequence, e.g. "Waiting for the printer…" then "Almost ready…". |
| m16 | Home says "Stopped" after a cancel with no way to clear it other than starting something. | [41](step-41.png) | Fall back to "Ready" after a minute or on first touch. |

### DELIGHT

| # | What works well | Step |
|---|---|---|
| D1 | Home is readable at a glance: status, both temperatures, newest file with one-tap Print, four slots. | [10](step-10.png) |
| D2 | Files chips warn before the owner opens a file: "No ABS loaded", "Shared slot 3". | [12](step-12.png) |
| D3 | A file that cannot start says why and what to do: "No slot has ABS loaded. Load a spool or pick a slot." with the button captioned "pick a slot above". | [15](step-15.png) |
| D4 | Print screen: percentage, time left, finish time and layer are all legible from across a room. | [23](step-23.png) |
| D5 | "Pausing…" and "Stopping…" pending states, so the owner never wonders whether the tap registered. | [24](step-24.png), [39](step-39.png) |
| D6 | Tune speed dialog: large steps, live value, tap outside to close. | [27](step-27.png)–[29](step-29.png) |
| D7 | Disabled controls explain themselves: "Start print · after the current print", "Moving is off during a print." | [31](step-31.png), [33](step-33.png) |
| D8 | Not-homed state: jogs dimmed, amber "Not homed · home first to move", Home all promoted to the primary button. A tap on a dimmed jog sends nothing. | [83](step-83.png), [84](step-84.png) |
| D9 | "Homing… The moves come back when it finishes." | [85](step-85.png) |
| D10 | Filament load narrates itself (heating, feeding, loaded) and the ACE picture shows the real spool colours. | [48](step-48.png)–[51](step-51.png) |
| D11 | Done screen tracks the bed cooling and turns green at "ready to remove"; "Print again" goes straight to the Start screen. | [131](step-131.png)–[133](step-133.png) |
| D12 | Firmware errors are translated: "The nozzle didn’t heat up as expected". | [122](step-122.png) |
| D13 | Boot: "Still looking for Wi-Fi. The screen will open without it in a moment." The owner is never stuck at boot. | [04](step-04.png) |
| D14 | Hold-to-confirm is consistent across Stop, Delete, Reboot and Stock screen, with a visible sweep. | [37](step-37.png), [100](step-100.png) |

---

## Step-by-step log

Columns: what the owner did, what the fake printer received as a result, and the text on screen (rail and clock removed). Every step number links to its screenshot.

### Journey 1: first boot → Wi-Fi wait → Home

Steps 01–05 are decoded boot-player frames (see "How this was tested").

| Step | Stage | On screen |
|---|---|---|
| [step-01](step-01.png) | Boot player, first frame | Starting up... |
| [step-02](step-02.png) | Waiting for Wi-Fi | Connecting to Wi-Fi |
| [step-03](step-03.png) | Wi-Fi joined | Wi-Fi connected |
| [step-04](step-04.png) | Wi-Fi not found after the wait | Still looking for Wi-Fi · The screen will open without it in a moment. |
| [step-05](step-05.png) | Handing over to the app | Connecting to printer... |

Not exercised: a printer that has never joined Wi-Fi. The supervisor keeps the stock Anycubic screen up in that case, so the new UI never shows.

| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |
|---|---|---|---|
| [step-06](step-06.png) | App takes over from the boot player; the printer software (Moonraker) is not answering yet |  | Kobra S1 · Connecting… · Loading files… · Empty · Empty · Slot 1 · Slot 2 · Empty · Empty · Slot 3 · Slot 4 |
| [step-07](step-07.png) | 3.8 s later, still no answer |  |  |
| [step-08](step-08.png) | Moonraker is up, Klipper still starting |  |  |
| [step-09](step-09.png) | Printer ready: Home |  | Kobra S1 · Ready · 23° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-10](step-10.png) | Home, a few seconds later (settled) |  | Kobra S1 · Ready · 23° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |

Journey 1 result: completes without help. See m14, m15.

### Journey 2: start a print, pause, resume, tune, go Home, cancel

| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |
|---|---|---|---|
| [step-11](step-11.png) | Home, idle. Owner wants to print something |  | Kobra S1 · Ready · 23° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-12](step-12.png) | Files |  | 23° · 24° · 1 / 2 · Newest · 8 files · PLA · 1h 05m · PETG · 10h 23m · No ABS loaded · Base plinth (top / face down) · PETG fixture / for ten hours · White ABS flex test / PRINT FIRST · Shared slot 3 · PLA · 2h 36m · PETG · 1h 2… |
| [step-13](step-13.png) | Files page 2 (tapped the right arrow) |  | 23° · 24° · 2 / 2 · Newest · 8 files · PLA · 10m · PLA · 1h 05m · Bed cable clip · Single-color / base plinth |
| [step-14](step-14.png) | Tapped the sort button |  | 23° · 24° · 1 / 2 · A to Z · 8 files · PLA · 2h 36m · PLA · 1h 05m · PLA · 10m · Anycubic Paper / Thread … Ring V25 · Base plinth (top / face down) · Bed cable clip · PETG · 1h 23m · Shared slot 3 · PETG · 10h 23m · Blue PETG co… |
| [step-15](step-15.png) | Opened the ABS file (no ABS loaded) |  | 23° · 24° · White ABS flex test PRINT FIRST · No slot has ABS loaded. / Load a spool or pick a slot. · 3h 35m · 27 g · 119 · Time · Layers · ABS · No slot · pick one · White · Start print · Delete · pick a slot above · Hold 1 s |
| [step-16](step-16.png) | Tapped the title/back area at top-left of the details screen |  | 23° · 24° · 1 / 2 · Newest · 8 files · PLA · 1h 05m · PETG · 10h 23m · No ABS loaded · Base plinth (top / face down) · PETG fixture / for ten hours · White ABS flex test / PRINT FIRST · Shared slot 3 · PLA · 2h 36m · PETG · 1h 2… |
| [step-17](step-17.png) | Opened Base plinth: details / Start screen |  | 23° · 24° · Base plinth (top face down) · Tap a row to use another slot. · 1h 05m · 27 g · 119 · Time · Layers · PLA · PLA · Slot 2 · Slot 3 · Matches · Matches · Black · Gray · Delete · Start print · Hold 1 s |
| [step-18](step-18.png) | Tapped the second filament row (file wants Gray PLA; slot 3 actually holds Orange PLA) |  | 23° · 24° · Base plinth (top face down) · Which slot feeds Gray PLA? · Tap a row to use another slot. · 1h 05m · 27 g · 119 · Time · Layers · Slot 1 · Slot 2 · Slot 3 · Slot 4 · PETG · different · PLA ✓ · PLA ✓ · Empty · PLA · P… |
| [step-19](step-19.png) | Tapped Start print (single tap). 1 s later, printer has not answered yet | `MMU_TTG_MAP MAP=1,2,2,3`<br>`POST /printer/print/start Base plinth (top face down).gcode` | Kobra S1 · Starting… · 23° · 24° · STARTING · Base plinth (top / face down) · 1h 05m · PLA · Checking filament · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-20](step-20.png) | Still waiting for the printer to accept the job; bed began heating |  | Kobra S1 · Starting… · 23° · 41° · STARTING · Base plinth (top / face down) · 1h 05m · PLA · Heating bed · 41° → 60° · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-21](step-21.png) | Printer accepted: print screen while heating |  | 140° · 52° · Menu · HEATING · Base plinth (top face down) · FILAMENT · 60° · Black PLA · Slot 2 · Feeding · Heating bed · 52° → 60° · Layer 0 / 119 · 0% · Tune · Stop · Pause · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-22](step-22.png) | At temperature, leveling |  | 220° · 60° · Menu · STARTING · Base plinth (top face down) · FILAMENT · Black PLA · Slot 2 · Feeding · Starting · Leveling and loading filament · Layer 0 / 119 · 0% · Tune · Stop · Pause · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-23](step-23.png) | Printing, 38% |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-24](step-24.png) | Tapped Pause; printer still finishing its move | `POST /printer/print/pause` | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pausing… · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-25](step-25.png) | Paused |  | 220° · 60° · Menu · PAUSED · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · m · Left once resumed · Layer 48 / 119 · 38% · Tune · Stop · Resume · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-26](step-26.png) | Tapped Resume | `POST /printer/print/resume` | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-27](step-27.png) | Tapped Tune |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Print speed · Slot 2 · Feeding · m · 50% · 75% · 100% · 125% · 150% · left · done 10:40 PM · Close · Layer 48 / 119 · 38% · Tune · Stop · P… |
| [step-28](step-28.png) | Chose 125% | `M220 S125` | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 125% · Hold 1 s |
| [step-29](step-29.png) | Reopened Tune, then tapped outside the dialog |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 125% · Hold 1 s |
| [step-30](step-30.png) | Tapped Menu: Home while printing |  | Kobra S1 · Printing · 220° · 60° · Base plinth (top / face down) · 38% · 40m left · Back to print · PETG · PLA · White · Feeding · PLA · Empty · Orange · Slot 4 |
| [step-31](step-31.png) | Files > another file while a print is running |  | 220° · 60° · Bed cable clip · Tap a row to use another slot. · 10m · 3 g · 24 · Time · Layers · PLA · Slot 2 · Matches · Gray · Start print · Delete · after the current print · Hold 1 s |
| [step-32](step-32.png) | Controls while printing |  | 220° · 60° · Temperature · Move · Nozzle · TARGET · − · + · 220° · 220° · Holding · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · 60° · 60° · Holding · Off · PLA 60 · PETG 80 · Presets are locked while printing; −/+ still ad… |
| [step-33](step-33.png) | Controls > Move while printing |  | 220° · 60° · Temperature · Move · Moving is off during a print. · Jogging a paused print would ruin it. Moves come back when the print ends. |
| [step-34](step-34.png) | Settings while printing |  | 220° · 60° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 253.5 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the p… |
| [step-35](step-35.png) | Home > Back to print |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 125% · Hold 1 s |
| [step-36](step-36.png) | Tapped Stop briefly (a first-timer will tap, not hold) |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 125% · Hold 1 s |
| [step-37](step-37.png) | Holding Stop, about halfway |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 125% · Hold 1 s |
| [step-38](step-38.png) | Let go early: did anything happen? |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 125% · Hold 1 s |
| [step-39](step-39.png) | Held Stop for the full second | `POST /printer/print/cancel` | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:40 PM · Layer 48 / 119 · 38% · Tune · Stop · Stopping… · Slot 2 · Black · Speed 125% · stopping |
| [step-40](step-40.png) | Printer stopped the job |  | 220° · 60° · Menu · STOPPED · Base plinth (top face down) · 25 · m · printed · stopped at 38% · Bed 60° · cooling to 35° for removal · Print again |
| [step-41](step-41.png) | Tapped Home on the Stopped screen |  | Kobra S1 · Stopped · 220° · 60° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |

Journey 2 result: completes without help, with the wrong-colour risk in M2.

### Journey 3: filament load, colour on Home, unload, runout

| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |
|---|---|---|---|
| [step-46](step-46.png) | Filament screen, nothing loaded in the toolhead |  | 23° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the ACE, ready to load · Dryer off · Load · Unload · Dry 4 h · heats nozzle · nothin… |
| [step-47](step-47.png) | Tapped slot 3 (Orange PLA) |  | 23° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the ACE, ready to load · Dryer off · Load · Unload · Dry 4 h · heats nozzle · nothin… |
| [step-48](step-48.png) | Tapped Load (single tap): nozzle heating | `MMU_LOAD GATE=2` | 96° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · Heating… · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Heating the nozzle · 96° → 220° · Dryer off · Loading slot 3… · Dry 4 h · Heating no… |
| [step-49](step-49.png) | Went Home in the middle of the load |  | Kobra S1 · Ready · 96° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-50](step-50.png) | Back on Filament: nozzle hot, filament feeding |  | 221° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · Feeding… · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Feeding… · Dryer off · Loading slot 3… · Dry 4 h · Feeding… · 45° · PETG+PLA |
| [step-51](step-51.png) | Load finished | `M104 S0` | 214° · 24° · Slot 3 loaded · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · In toolhead · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the toolhead · Dryer off · Load · Unload · Dry 4 h · already … |
| [step-52](step-52.png) | Home right after the load: is the orange filament on the printer? |  | Kobra S1 · Ready · 214° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-53](step-53.png) | Home 10 s later |  | Kobra S1 · Ready · 214° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-54](step-54.png) | Tapped the Orange slot tile on Home |  | 214° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · In toolhead · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the toolhead · Dryer off · Load · Unload · Dry 4 h · already loaded · slot 3 … |
| [step-55](step-55.png) | Slot 3 is in the toolhead; selected slot 2 |  | 214° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · In toolhead · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the ACE, ready to load · Dryer off · Load · Unload · Dry 4 h · heats nozzle ·… |
| [step-56](step-56.png) | Selected the empty slot 4 |  | 214° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · In toolhead · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Put a spool in to load it. · Dryer off · Load · Unload · Dry 4 h · slot is empty… |
| [step-57](step-57.png) | Tapped Load with the empty slot selected |  | 214° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · In toolhead · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Put a spool in to load it. · Dryer off · Load · Unload · Dry 4 h · slot is empty… |
| [step-58](step-58.png) | Tapped Unload (single tap) | `MMU_UNLOAD` | 180° · 24° · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · In toolhead · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Heating the nozzle · 180° → 220° · Dryer off · Unloading… · Dry 4 h · Retracting… |
| [step-59](step-59.png) | Unload finished | `M104 S0` | 200° · 24° · Filament unloaded · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the ACE, ready to load · Dryer off · Load · Unload · Dry 4 h · … |
| [step-60](step-60.png) | Home after unloading |  | Kobra S1 · Ready · 200° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-61](step-61.png) | A load that fails (filament never reaches the toolhead) | `MMU_LOAD GATE=1`<br>`M104 S0` | 200° · 24° · PETG · Ready · Slot 1 · White · Loading slot 2 didn’t work · PLA · Ready · Try again when the printer is ready. · Slot 2 · Black · the filament didn’t reach the toolhead / (check the spool and the ACE) · PLA · Ready… |
| [step-62](step-62.png) | Tapped Dry 4 h (single tap) | `MMU_DRYER_START UNIT=0 DURATION=240 TEMP=45` | 200° · 24° · Dryer on: 45° for 4 h · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the ACE, ready to load · Drying 45° · 4h 00m left · Load · … |
| [step-63](step-63.png) | Tapped the dryer button again | `MMU_DRYER_STOP UNIT=0` | 200° · 24° · Dryer stopped · PETG · Ready · Slot 1 · White · PLA · Ready · Slot 2 · Black · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · In the ACE, ready to load · Dryer off · Load · Unload · Dry 4 h · heat… |
| [step-64](step-64.png) | A print is running from slot 2 (Black PLA) |  | 220° · 60° · Dryer stopped · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:42 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Black · Speed 100% · Ho… |
| [step-65](step-65.png) | The spool in slot 2 runs out: printer pauses itself |  | 220° · 60° · Menu · PAUSED · Base plinth (top face down) · FILAMENT · 40 · Filament run... · Slot 2 · ran out · m · Slot 2 ran out of filament. / Load a new spool, then tap Resume. · Layer 48 / 119 · 38% · Tune · Stop · Resume ·… |
| [step-66](step-66.png) | Tapped the Filament button on the paused print |  | 220° · 60° · PETG · Ready · Slot 1 · White · Empty · Slot 2 · put a spool in · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Put a spool in to load it. · Dryer off · Load / unload · Dry 4 h · after the print … |
| [step-67](step-67.png) | Selected the slot that ran out |  | 220° · 60° · PETG · Ready · Slot 1 · White · Empty · Slot 2 · put a spool in · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Put a spool in to load it. · Dryer off · Load / unload · Dry 4 h · after the print … |
| [step-68](step-68.png) | Owner pushed a new (blue) spool into slot 2 |  | 220° · 60° · PETG · Ready · Slot 1 · White · PLA · Feeding · Slot 2 · Blue · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Feeding · Dryer off · Load / unload · Dry 4 h · after the print · 45° · PETG+PLA |
| [step-69](step-69.png) | Tapped Load during the paused print |  | 220° · 60° · PETG · Ready · Slot 1 · White · PLA · Feeding · Slot 2 · Blue · PLA · Ready · Slot 3 · Orange · Empty · Slot 4 · put a spool in · Feeding · Dryer off · Load / unload · Dry 4 h · after the print · 45° · PETG+PLA |
| [step-70](step-70.png) | Home during the runout pause |  | Kobra S1 · Paused · 220° · 60° · Base plinth (top / face down) · 38% · 40m left · Back to print · PETG · PLA · White · Feeding · PLA · Empty · Orange · Slot 4 |
| [step-71](step-71.png) | Tapped Resume after replacing the spool | `POST /printer/print/resume` | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Blue PLA · Slot 2 · Feeding · m · left · done 10:43 PM · Layer 48 / 119 · 38% · Tune · Stop · Pause · Slot 2 · Blue · Speed 100% · Hold 1 s |

Journey 3 result: load and unload are clear. The colour on Home (M3) and the runout recovery (M1) are where a first-time owner would need help.

### Journey 4: controls

| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |
|---|---|---|---|
| [step-76](step-76.png) | Controls > Temperature, everything cold |  | 23° · 24° · Temperature · Move · Nozzle · TARGET · − · + · Off · 23° · Heater off · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · Off · 24° · Heater off · Off · PLA 60 · PETG 80 |
| [step-77](step-77.png) | Tapped the PLA 220 preset for the nozzle | `M104 S220` | 87° · 24° · Temperature · Move · Nozzle · TARGET · − · + · 220° · 87° · Heating · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · Off · 24° · Heater off · Off · PLA 60 · PETG 80 |
| [step-78](step-78.png) | Tapped + twice | `M104 S225`<br>`M104 S230` | 87° · 24° · Temperature · Move · Nozzle · TARGET · − · + · 230° · 87° · Heating · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · Off · 24° · Heater off · Off · PLA 60 · PETG 80 |
| [step-79](step-79.png) | Tapped - once | `M104 S225` | 87° · 24° · Temperature · Move · Nozzle · TARGET · − · + · 225° · 87° · Heating · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · Off · 24° · Heater off · Off · PLA 60 · PETG 80 |
| [step-80](step-80.png) | Tapped the bed PLA 60 preset; nozzle reached target | `M140 S60` | 221° · 24° · Temperature · Move · Nozzle · TARGET · − · + · 225° · 221° · Heating · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · 60° · 24° · Heating · Off · PLA 60 · PETG 80 |
| [step-81](step-81.png) | Tapped the nozzle Off preset | `M104 S0` | 221° · 24° · Temperature · Move · Nozzle · TARGET · − · + · Off · 221° · Heater off · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · 60° · 24° · Heating · Off · PLA 60 · PETG 80 |
| [step-82](step-82.png) | Tapped the bed Off preset: both cooling | `M140 S0` | 180° · 38° · Temperature · Move · Nozzle · TARGET · − · + · Off · 180° · Heater off · Off · PLA 220 · PETG 250 · Bed · TARGET · − · + · Off · 38° · Heater off · Off · PLA 60 · PETG 80 |
| [step-83](step-83.png) | Controls > Move, printer not homed |  | 180° · 38° · Temperature · Move · Home all · Not homed · Motors off · X Y Z · home first to move · X · −10 · −1 · +1 · +10 · Y · −10 · −1 · +1 · +10 · Z  bed · −10 · −1 · +1 · +10 |
| [step-84](step-84.png) | Tapped X +10 while not homed |  | 180° · 38° · Temperature · Move · Home all · Not homed · Motors off · X Y Z · home first to move · X · −10 · −1 · +1 · +10 · Y · −10 · −1 · +1 · +10 · Z  bed · −10 · −1 · +1 · +10 |
| [step-85](step-85.png) | Tapped Home all: homing in progress | `G28` | 180° · 38° · Temperature · Move · Homing… · The moves come back when it finishes. |
| [step-86](step-86.png) | Tapped X +10 while it is still homing |  | 180° · 38° · Temperature · Move · Homing… · The moves come back when it finishes. |
| [step-87](step-87.png) | Homing finished |  | 180° · 38° · Homed · Temperature · Move · Home all · Homed: XYZ · Motors off · X Y Z · steps in mm · X · −10 · −1 · +1 · +10 · Y · −10 · −1 · +1 · +10 · Z  bed · −10 · −1 · +1 · +10 |
| [step-88](step-88.png) | Jogged X +10, Y -1, Z +10 | `G91`<br>`G1 X10 F6000`<br>`G90`<br>`G91`<br>`G1 X-1 F6000`<br>`G90`<br>`G91`<br>`G1 Z10 F600`<br>`G90` | 180° · 38° · Temperature · Move · Home all · Homed: XYZ · Motors off · X Y Z · steps in mm · X · −10 · −1 · +1 · +10 · Y · −10 · −1 · +1 · +10 · Z  bed · −10 · −1 · +1 · +10 |
| [step-89](step-89.png) | A jog the printer refuses (already at the end of travel) | `G91`<br>`G90` | 180° · 38° · Temperature · Move · The move is outside / the print area · Home all · Homed: XYZ · Motors off · X Y Z · steps in mm · Check the model position and / printer settings in your slicer. · X · −10 · −1 · +1 · +10 · !! M… |
| [step-90](step-90.png) | Tapped Motors off | `M84` | 180° · 38° · Motors off · Temperature · Move · Home all · Not homed · Motors off · X Y Z · home first to move · X · −10 · −1 · +1 · +10 · Y · −10 · −1 · +1 · +10 · Z  bed · −10 · −1 · +1 · +10 |
| [step-91](step-91.png) | Tapped Light (top right) | `POST /machine/device_power/device off` | 180° · 38° · Temperature · Move · Home all · Not homed · Motors off · X Y Z · home first to move · X · −10 · −1 · +1 · +10 · Y · −10 · −1 · +1 · +10 · Z  bed · −10 · −1 · +1 · +10 |
| [step-92](step-92.png) | Home with the light off |  | Kobra S1 · Ready · 180° · 38° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-93](step-93.png) | Tapped Light again | `POST /machine/device_power/device on` | Kobra S1 · Ready · 180° · 38° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-94](step-94.png) | Light switch that fails | `POST /machine/device_power/device off` | Kobra S1 · Ready · 180° · 38° · NEWEST FILE · Base plinth (top / face down) · Light didn’t work · 1h 05m · PLA · Try again when the printer is ready. · Device chamber_light not found · Log · /tmp/kobra-ui.log · Print · OK · PETG… |

Journey 4 result: completes without help. See M4, M6, m10, m11. Extrude/retract and fan controls are absent (known deferred).

### Journey 5: settings

| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |
|---|---|---|---|
| [step-96](step-96.png) | Settings |  | 23° · 24° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pr… |
| [step-97](step-97.png) | Tapped the Wi-Fi card, then the Kobra S1 Combo card |  | 23° · 24° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pr… |
| [step-98](step-98.png) | Tapped Reboot briefly |  | 23° · 24° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pr… |
| [step-99](step-99.png) | Tapped Restart screen (single tap) | *hard_exit(3) = restart screen* | 23° · 24° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pr… |
| [step-100](step-100.png) | Holding Stock screen, halfway |  | 23° · 24° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pr… |
| [step-101](step-101.png) | Held Stock screen for a full second | *to_stock(force=False) printing=False* | 23° · 24° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pr… |
| [step-102](step-102.png) | Held Reboot for a full second | *reboot(force=False) printing=False* | 23° · 24° · Wi-Fi · ACE Pro · HomeWiFi · 192.168.1.42 · st... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pr… |
| [step-103](step-103.png) | Settings on a network with a longer name (Garden-Family-5G) |  | 23° · 24° · Wi-Fi · ACE Pro · Garden-Family-5G · 192.168.... · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the pri… |
| [step-104](step-104.png) | Settings with Wi-Fi disconnected |  | 23° · 24° · Wi-Fi · ACE Pro · Not connected · 4 slots · 3 loaded · Storage · Screen · 252.8 GB free · Dims after 150 min · Kobra S1 Combo · Rinkhals · Firmware 2.7.1.0 · 2026.12.1 · Stock screen restarts the printer into the Any… |
| [step-105](step-105.png) | Home with Wi-Fi disconnected |  | Kobra S1 · Ready · 23° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |

Journey 5 result: the owner finds firmware and printer info. Network details are partly unreadable (M7).

### Journey 6: failures and Done

| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |
|---|---|---|---|
| [step-111](step-111.png) | Idle on Home; the printer software stops answering (1.5 s in) |  | Kobra S1 · Ready · 23° · 24° · reconne... · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-112](step-112.png) | Tried to open Files during the first seconds of the outage |  |  |
| [step-113](step-113.png) | 8 s into the outage |  |  |
| [step-114](step-114.png) | Outage has lasted over 45 s |  | 23° · 24° · OFFLINE · Printer address  192.168.1.42 · Stock screen · Restart screen · Hold · restarts · Reboot · Hold 1 s |
| [step-115](step-115.png) | Tapped Reboot briefly on the offline screen |  | 23° · 24° · OFFLINE · Printer address  192.168.1.42 · Stock screen · Restart screen · Hold · restarts · Reboot · Hold 1 s |
| [step-116](step-116.png) | Printer software answers again |  | Kobra S1 · Ready · 23° · 24° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-117](step-117.png) | Outage in the middle of a print (8 s in) |  | A print was running. / It may still be running. |
| [step-118](step-118.png) | Outage during a print, over 45 s (1.5 s after the 45 s mark, screen not touched) |  | A print was running. / It may still be running. |
| [step-119](step-119.png) | Same outage, 12 s later, still not touched |  | 220° · 60° · OFFLINE · A print was running. / It may still be running. · Printer address  192.168.1.42 · Stock screen · Restart screen · Hold · stops a print · Reboot · Hold · ends print |
| [step-120](step-120.png) | Touched the screen once |  | 220° · 60° · OFFLINE · A print was running. / It may still be running. · Printer address  192.168.1.42 · Stock screen · Restart screen · Hold · stops a print · Reboot · Hold · ends print |
| [step-121](step-121.png) | Connection back: print was running the whole time |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 40 · Black PLA · Slot 2 · Feeding · m · left · done 10:46 PM · Layer 51 / 119 · 41% · Tune · Stop · Pause · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-122](step-122.png) | The print fails with a heater error |  | 220° · 60° · PRINT FAILED · The nozzle didn't heat up as expected · Check the heater cable and the nozzle sock. · Heater extruder not heating at expected rate · Log · /tmp/kobra-ui.log · OK |
| [step-123](step-123.png) | Tapped OK on the error |  | Kobra S1 · Error · 220° · 60° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-124](step-124.png) | The printer controller shuts itself down |  | 220° · 60° · PRINTER STOPPED · A temperature sensor stopped responding · Check the heater and temperature sensor connections. · MCU shutdown: ADC out of range Once the underlying issue is / corrected, use the "FIRMWARE_RESTART" … |
| [step-125](step-125.png) | Tapped Restart firmware | `POST /printer/firmware_restart` | 220° · 60° · Firmware restarting… · PRINTER STOPPED · A temperature sensor stopped responding · Check the heater and temperature sensor connections. · MCU shutdown: ADC out of range Once the underlying issue is / corrected, use … |
| [step-126](step-126.png) | Firmware restarting |  | Firmware restarting… |
| [step-127](step-127.png) | Firmware back |  | Kobra S1 · Ready · 220° · 60° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-128](step-128.png) | Start print that the printer rejects | `MMU_TTG_MAP MAP=1,2,2,3` | Kobra S1 · Ready · 220° · 60° · NEWEST FILE · Base plinth (top / face down) · Starting the print didn’t work · 1h 05m · PLA · Try again when the printer is ready. · the printer is busy (another job is being prepared) · Log · /tm… |
| [step-129](step-129.png) | Dismissed the start error |  | Kobra S1 · Ready · 220° · 60° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |
| [step-130](step-130.png) | A print at 97% |  | 220° · 60° · Menu · PRINTING · Base plinth (top face down) · FILAMENT · 1 · Black PLA · Slot 2 · Feeding · m · left · done 10:07 PM · Layer 116 / 119 · 97% · Tune · Stop · Pause · Slot 2 · Black · Speed 100% · Hold 1 s |
| [step-131](step-131.png) | The print completes |  | 205° · 58° · Menu · DONE · Base plinth (top face down) · 1 · 03 · h · m · Finished at 10:05 PM · 27 g · Bed 58° · cooling to 35° for removal · Print again |
| [step-132](step-132.png) | Bed has cooled |  | 61° · 34° · Menu · DONE · Base plinth (top face down) · 1 · 03 · h · m · Finished at 10:05 PM · 27 g · Bed 34° · ready to remove · Print again |
| [step-133](step-133.png) | Tapped Print again |  | 61° · 34° · Base plinth (top face down) · Tap a row to use another slot. · 1h 05m · 27 g · 119 · Time · Layers · PLA · PLA · Slot 2 · Slot 3 · Matches · Matches · Black · Gray · Delete · Start print · Hold 1 s |
| [step-134](step-134.png) | Home after a finished print |  | Kobra S1 · Finished · 61° · 34° · NEWEST FILE · Base plinth (top / face down) · 1h 05m · PLA · Print · PETG · PLA · White · Black · PLA · Empty · Orange · Slot 4 |

Journey 6 result: every failure has a way out and the print-running warnings are accurate. The offline screen needs an explanation (M5).

---

## Files

- `step-NN.png`: 120 screenshots (numbering has gaps between journeys).
- `log-j1.txt` … `log-j6.txt`: every visible label with coordinates per step, plus what the printer received.
- `harness/`: fake printer, driver and journey scripts.
- `work/`: scratch output (earlier L12 and L16 runs, contact sheets, app logs).
