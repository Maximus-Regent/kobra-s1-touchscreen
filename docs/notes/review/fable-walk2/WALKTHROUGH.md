# Kobra S1 touchscreen UI: first-time-owner walkthrough, round 2 (fable-walk2)

**Verdict: FAIL, narrowly.** No blockers. Every journey can be finished without help, and every destructive action still needs a hold. Five of the seven round-1 majors are fully fixed. Three majors are open:

1. **N1 (new, from the art).** Home no longer says its status in readable words. The word now lives on the model's little screen, about 6 px tall.
2. **M3 (partly fixed).** The loaded colour shows on the model only while the printer is idle, only for bright colours, and it can show the wrong colour during a print.
3. **N2 (new).** After a runout, Resume is accepted while the slot is still empty. This needs a check on the real printer; if the firmware refuses it, N2 drops to a minor.

| | Open now | Round 1 |
|---|---|---|
| BLOCKER | 0 | 0 |
| MAJOR | 3 (M3 partly fixed, N1, N2) | 7 |
| MINOR | 17 (5 left from round 1, 12 new) | 16 |
| DELIGHT | 9 new; the 14 from round 1 still hold | 14 |

Round-1 scorecard: of M1–M7, **5 fixed, 2 partly fixed**. Of the 16 minors, **13 fixed, 1 partly, 2 not fixed**.

<img src="step-201.png" alt="Home, Ready, red filament loaded" width="760">

## M3 verdict: can an owner tell which colour is loaded from Home?

**Partly.** Short answers to the two questions asked:

- **Colour at 1:1:** yes for a bright spool on an idle printer, if the owner knows to look at a 2 px tube on top of the model ([red](step-201.png), [blue](step-231.png), [white](step-261.png)). No for black ([step-291](step-291.png)), no during most prints, and sometimes the tube shows a colour that is not loaded. The slot tile is the more dependable cue, but its cue is a small unexplained dot ("● Red").
- **Status on the model's screen:** the icon and ring are legible; the word is not. Colours do not match the rest of the UI in three places (see n2).

What goes wrong with the tube colour:

<img src="detail-tube.png" alt="Tube colour: before load, 2 s after load, 10 s after load, and during a print" width="760">

| Situation | What Home shows | Step |
|---|---|---|
| Idle, bright colour loaded | Thin tube in the spool colour. Works. | [201](step-201.png), [231](step-231.png), [261](step-261.png) |
| Black loaded | Nothing visible on a dark model. | [291](step-291.png) |
| Just loaded or unloaded | Tube is about 10 s late. After an unload the red tube stays while the tile says nothing is loaded. | [52](step-52.png) → [53](step-53.png), [212](step-212.png) → [213](step-213.png) |
| Print started with nothing pre-loaded (the normal ACE case) | No tube colour for the whole print. | [30](step-30.png), [154](step-154.png) |
| Spool swapped during a print | The old colour stays: an orange tube while slot 2 feeds Blue. | [70](step-70.png) |

The picture is frozen whenever the printer is busy (heating, loading, printing, paused) and for 10 s afterwards.

**Suggested fix:** update the tube colour (one redraw) whenever the loaded slot changes, even during a print, or hide the tube when it cannot be trusted. Give dark filaments a light outline. On the slot tile, replace the dot with the word "Loaded".

## Findings

### Open majors

| # | Finding | Steps | Expected / suggested fix |
|---|---|---|---|
| N1 | **Home status is not readable.** The status word ("Ready", "Paused", "Runout", "Error", the heating temperature) is drawn only on the model's screen, about 6 px tall and slanted. Elsewhere the smallest text is about three times that size. The only other cue is a coloured dot under "Kobra S1". When paused, out of filament, or after a failed print, no readable word on Home says so. Round 1 praised Home for exactly this (D1). | [201](step-201.png), [207](step-207.png), [143](step-143.png), [210](step-210.png), close-up: [detail-status-face.png](detail-status-face.png) | Always show the word next to the dot. The app already does this when the model is turned away ([306](step-306.png)) and while starting or loading ([19](step-19.png), [49](step-49.png)), and it reads well there. Keep the model's screen as decoration. |
| M3 | **Loaded colour on Home: partly fixed.** See the section above. | [53](step-53.png), [70](step-70.png), [154](step-154.png), [291](step-291.png) | See above. |
| N2 | **Resume works with an empty slot.** On the runout pause, Resume is the big white button. Tapping it before loading a spool sends the resume command; the screen then says "PRINTING · Black · waiting for the ACE". The instructions say to load first, but nothing stops the owner. The app already locks Resume while filament is moving ([148](step-148.png)). The fake printer accepts any resume, so the real outcome is unknown. | [156](step-156.png) → [157](step-157.png) | While the runout slot is empty, dim Resume with the caption "load a spool first" and make Filament the white button. Confirm on the printer what the firmware does today. |

<img src="detail-status-face.png" alt="Close-up of the model's screen in six states, enlarged 5×" width="760">

### Round-1 majors

"Before" is the round-1 screenshot, "After" is this build.

| # | Round-1 finding | Status | Before → After | Notes |
|---|---|---|---|---|
| M1 | Runout recovery contradicts itself; no way back to Resume | **Fixed** | [65](../fable-walk1/step-65.png) → [142](step-142.png), [66](../fable-walk1/step-66.png) → [144](step-144.png) | "Out of filament" fits. Both screens say the same thing. Filament selects the empty slot, rings it amber and offers "Back to print". Resume is locked while filament moves. Leftovers: N2, n4, n5, n11. |
| M2 | "Matches ✓" on a different colour | **Fixed** | [17](../fable-walk1/step-17.png) → [17](step-17.png), [18](../fable-walk1/step-18.png) → [18](step-18.png) | The row names the real spool: "Slot 3 · Orange PLA · Same material · different colour" in amber. Green "Matches ✓" only for a real match ([182](step-182.png)). Leftovers: n7, n8. |
| M3 | Loaded colour invisible on Home | **Partly fixed** | [53](../fable-walk1/step-53.png) → [53](step-53.png) | Still a major. See above. |
| M4 | Controls hint cut off while printing | **Partly fixed** | [32](../fable-walk1/step-32.png) → [32](step-32.png) | No longer clipped, but the hint is now drawn on top of the bed's "Holding" label. Close-up: [detail-controls-overlap.png](detail-controls-overlap.png). Now a minor. |
| M5 | Offline screen explains nothing | **Fixed** | [114](../fable-walk1/step-114.png) → [114](step-114.png), [119](../fable-walk1/step-119.png) → [119](step-119.png) | "Can't reach the printer service. It usually recovers by itself. Wait a minute or check Wi-Fi." The print warning has room. |
| M6 | Refused jog gives slicer advice | **Fixed** | [89](../fable-walk1/step-89.png) → [89](step-89.png) | "That move would go past the printer's limits. Home the printer or try a smaller step." No raw text. |
| M7 | Wi-Fi row truncates; "Not connected" is a dead end | **Fixed** | [103](../fable-walk1/step-103.png) → [103](step-103.png), [104](../fable-walk1/step-104.png) → [104](step-104.png) | Name and address on separate lines; cards no longer look like buttons. Leftover minor: "See printer guide for setup" does not say that Wi-Fi is joined from the Stock screen. |

### Round-1 minors

| # | Round-1 finding | Status | Before → After |
|---|---|---|---|
| m1 | Generic "Try again…" line and log path in error dialogs | Fixed | [61](../fable-walk1/step-61.png) → [61](step-61.png), [94](step-94.png), [128](step-128.png) |
| m2 | Raw firmware text, unlabelled QR | Fixed | [122](../fable-walk1/step-122.png) → [122](step-122.png), [124](step-124.png) |
| m3 | No cancel while starting; "Starting…" hits the icon | Partly fixed. The text fits. Still no way to cancel until the print screen appears. | [19](../fable-walk1/step-19.png) → [19](step-19.png) |
| m4 | Short tap on a hold button gives no feedback | Fixed: "Hold to confirm" | [36](../fable-walk1/step-36.png) → [36](step-36.png), [321](step-321.png) |
| m5 | "Left once resumed" | Fixed: "Paused by you · time left after you resume" | [25](../fable-walk1/step-25.png) → [25](step-25.png) |
| m6 | Heat-up shows the target as the big number | Fixed: "52° → 60°", slot says "Heating" | [21](../fable-walk1/step-21.png) → [21](step-21.png) |
| m7 | Home says "Ready" during a load | Fixed: "Loading filament…" | [49](../fable-walk1/step-49.png) → [49](step-49.png) |
| m8 | Load does not say it unloads the other slot | Fixed: "Unloads slot 3" | [55](../fable-walk1/step-55.png) → [55](step-55.png) |
| m9 | Cryptic dryer caption | Fixed: "Dry all at 45°" | [46](../fable-walk1/step-46.png) → [46](step-46.png) |
| m10 | Light state shown by colour only | Fixed: "Light on" / "Light off" | [91](../fable-walk1/step-91.png) → [91](step-91.png) |
| m11 | No direction on the Z jog | Fixed: "Bed up" / "Bed down" | [87](../fable-walk1/step-87.png) → [87](step-87.png) |
| m12 | Done time has no label | Fixed: "Took 1h 03m" | [131](../fable-walk1/step-131.png) → [131](step-131.png) |
| m13 | Home stays "Error" after OK | **Not fixed.** Home keeps a red dot and the model says "Error" after the owner tapped OK. The UX fix worked, then the model's status logic brought it back. | [123](../fable-walk1/step-123.png) → [123](step-123.png), [210](step-210.png) |
| m14 | Boot frames mix "..." and "…" | Not fixed (deferred; cosmetic). Frames were redrawn with the new model and the wording is unchanged. | [01](../fable-walk1/step-01.png) → [boot-0](boot-0.png), [boot-4](boot-4.png) |
| m15 | Boot wording goes backwards | Fixed: "Waiting for printer…" then "Almost ready…" | [07](../fable-walk1/step-07.png) → [07](step-07.png), [08](step-08.png) |
| m16 | Home stuck on "Stopped" | Fixed: back to Ready | [41](../fable-walk1/step-41.png) → [41](step-41.png) |

### New minors

| # | Finding | Steps | Suggested fix |
|---|---|---|---|
| n1 | **The model's lamp does not follow the Light button while the printer is busy.** Heating, printing or paused: the pill says "Light off" and the chamber on the model stays lit. For about 10 s after boot or after any filament move it is the other way round: "Light on" with a dark chamber. When idle it follows correctly. | [204](step-204.png), [205](step-205.png), [208](step-208.png), [10](step-10.png), [52](step-52.png); correct: [202](step-202.png) | Redraw the model once when the light changes, in every state. |
| n2 | **Colours mean different things in different places.** Runout is red on the model but amber on the dot, the bar and the Print screen. Heating is orange on the model only; the dot is grey and every other screen shows heating in grey. While printing, the dot takes the filament colour (a blue dot for blue filament), so the dot is sometimes a status and sometimes a spool. After a stopped print the dot is grey beside a green "Ready". | [143](step-143.png), [203](step-203.png), [235](step-235.png), [41](step-41.png) | Runout: amber everywhere. Dot: status colours only. Pick one heating colour or keep heating neutral. |
| n3 | The model says "Ready ✓" while Home says "Starting…" and the bed heats. | [19](step-19.png), [20](step-20.png) | Show the heating or a "Starting" face. |
| n4 | **After the new spool is loaded nothing confirms it.** A short "Slot 2 loaded" banner, then Filament still says "replacement spool present" with Load as the white button, and the Print screen still says "Out of filament · Slot 2 · ran out". Unload is offered with no explanation. | [150](step-150.png), [151](step-151.png), [152](step-152.png) | After the load: "Slot 2 loaded. Go back and tap Resume." Make "Back to print" the white button and clear "ran out" on the Print screen. |
| n5 | "Back to print" is squeezed between the "Filament" title and the temperatures with no gap on either side. | [144](step-144.png), [146](step-146.png) | Give it a gap, or put it in the button row. |
| n6 | The dot in "● Red" on a slot tile is the only sign of which slot is in the nozzle, and it is not explained. It is also missing when the tile is in the filament colour. | [201](step-201.png), [235](step-235.png) vs [265](step-265.png) | Use the word "Loaded". |
| n7 | Spelling mix: "different colour", "Color differs", "Colors share slot 3". | [17](step-17.png), [18](step-18.png), [183](step-183.png) | Pick one. |
| n8 | The amber row does not say which colour the file wants (only the picker title does), and the Files list shows no hint that the colour differs. | [171](step-171.png), [184](step-184.png) | "File: Gray · Slot 3: Orange PLA". |
| n9 | The model is frozen during a print: it cannot be turned and does not turn back. Turn it away just before a print starts and it faces backwards for the whole print. | [309](step-309.png), [310](step-310.png) | Snap to the front when a print starts. |
| n10 | A manual slot choice sticks to the file. After picking Black once, the file keeps Black even when a matching Gray spool is added. | [173](step-173.png), [175](step-175.png) | Re-pick automatically when a full match appears, or say "your choice". |
| n11 | During a runout the Home slot tile says only "Empty · Slot 2"; it does not mark the slot that ran out. | [143](step-143.png) | Amber ring and "ran out", as on Filament. |
| n12 | In the ACE picture a black spool looks almost like an empty bay. | [46](step-46.png) | Light rim on dark spools. |

### Does the new art get in the way?

- **Hero vs controls:** no. Print stays the brightest thing on Home. A swipe that starts on the model and ends on Print does not start a print ([309](step-309.png)).
- **Contrast and clutter:** fine. Home is calmer than in round 1. The Filament screen with the ACE picture reads well at 1:1 ([50](step-50.png)).
- **Legibility at 1:1:** the model's icons and progress ring read; its text does not (N1).
- **Colour meaning:** see n2.

### Destructive actions still need a hold

| Action | Guard | Step |
|---|---|---|
| Stop a print | Hold 1 s. A short tap shows "Hold to confirm" and sends nothing. | [36](step-36.png), [37](step-37.png), [39](step-39.png) |
| Delete a file | Hold 1 s. Short tap and early release send nothing. | [321](step-321.png), [323](step-323.png), [327](step-327.png) |
| Start with the wrong material or a shared slot | "Start anyway", hold. | [324](step-324.png), [325](step-325.png), [326](step-326.png), [183](step-183.png) |
| Reboot, Stock screen | Hold. During a print both are now disabled ("after the print"). | [98](step-98.png), [101](step-101.png), [102](step-102.png), [34](step-34.png) |
| Reboot when offline | Hold; "ends print" warning when a print was running. | [115](step-115.png), [119](step-119.png) |
| Move, Home all, Load/Unload during a print | Disabled with a reason. | [33](step-33.png), [155](step-155.png) |

Single tap, judged acceptable: Start print (also with a different colour, [174](step-174.png)), Load, Unload, Dry, presets, Motors off, Restart screen, Restart firmware. Resume after a runout is the exception (N2).

### New delights

| # | What works well | Step |
|---|---|---|
| D15 | One picture of the printer from boot to Home; nothing jumps. | [boot-0](boot-0.png), [07](step-07.png), [09](step-09.png) |
| D16 | The progress ring and tick on the model give the state at a glance from across the room. | [205](step-205.png), [201](step-201.png) |
| D17 | The model turns with a finger, never presses anything, turns back by itself, and shows a readable "Ready" when its screen faces away. | [303](step-303.png), [306](step-306.png), [307](step-307.png) |
| D18 | The ACE picture shows the real spool colours and lights the selected bay; the empty runout slot gets an amber ring. | [46](step-46.png), [144](step-144.png), [146](step-146.png) |
| D19 | The Start row is honest about colour and still lets the owner go ahead. | [17](step-17.png), [171](step-171.png) |
| D20 | Runout: one instruction on both screens, the right slot preselected, Resume locked while filament moves. | [142](step-142.png), [144](step-144.png), [148](step-148.png) |
| D21 | "Hold to confirm" after a short tap. | [36](step-36.png), [321](step-321.png) |
| D22 | Reboot and Stock screen cannot end a print by accident. | [34](step-34.png) |
| D23 | Error dialogs say one specific thing to do. | [61](step-61.png), [89](step-89.png), [128](step-128.png) |

## What would turn this into PASS

1. **Always show the status word beside the dot on Home** (N1). The label already exists.
2. **Make the tube colour trustworthy** (M3): update it when the loaded slot changes, also during a print; outline dark colours; write "Loaded" on the slot tile.
3. **Lock Resume while the runout slot is empty** (N2), or show on the printer that the firmware already refuses it.
4. Strongly advised, each small: stop the Controls hint overlapping "Holding" (M4); clear "Error" on Home after OK (m13); make the lamp follow the Light button during a print (n1); use amber for runout on the model (n2); confirm a finished runout load (n4).

With items 1–3 done this is a PASS on the host renderer.

## How this was tested

- **App under test:** `scratch/integ/stack/L17.7-ART-r4.1/app/`, manifest `6d5fbf95…`. It was run from a private copy. After the walk all 638 files in the frozen tree still match the manifest.
- **Printer:** the round-1 in-process fake Moonraker on a free local port. Nothing contacted the real printer; `scratch/design/host/run.sh` was not used.
- **Renderer:** host LVGL in WSL, 800×480, with the host build of the status-face library from `scratch/integ/evidence/art-r41/`. The tint worker was off, as in the official host captures.
- **Journeys:** j1–j6 ran with the round-1 scripts unchanged. Added: j7 runout recovery, j8 colour match, j9 Home in every state with Red, Blue, White (and Black, short) with the lamp on and off, j10 touching the model, j11 holds. 207 screenshots.
- **"Error" on Home:** a failed print opens a full-screen error ([209](step-209.png)); Home with the Error face is what the owner sees after tapping OK ([210](step-210.png)).
- **Not judged (host limits):** animation and transition timing, real touch feel, backlight dimming, the boot player in motion (frames [boot-0](boot-0.png)–[boot-4](boot-4.png) are decoded stills), and what the real firmware does with a resume on an empty slot (N2).
- **Files:** [STEPLOG.md](STEPLOG.md) has every step with what the printer received. `log-*.txt` are the raw label dumps, `harness/` the scripts, `work/` scratch output.

Reproduce: `bash harness/all.sh j1 j2 j3 j4 j5 j6 j7 j8 j9r j9b j9w j9k j10 j11` inside WSL, with `harness/go.sh` pointing at a private copy of the app.
