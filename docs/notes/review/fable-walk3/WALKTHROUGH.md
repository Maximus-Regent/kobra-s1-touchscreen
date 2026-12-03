# Kobra S1 touchscreen UI: first-time-owner walkthrough, round 3 (fable-walk3)

**Verdict: PASS** on the host renderer. No blockers, no majors. Every journey finishes without help, and every destructive action still needs a hold. All three round-2 majors (N1, M3, N2) are fixed.

One thing this walk cannot settle: what the real firmware does when the owner uses the new "hold to resume anyway" override with an empty slot. The fake printer simply resumes. That is a deliberate 1-second hold behind two warnings, so it is ranked minor here (r3).

| | Open now | Round 2 | Round 1 |
|---|---|---|---|
| BLOCKER | 0 | 0 | 0 |
| MAJOR | 0 | 3 | 7 |
| MINOR | 14 (10 new, 4 carried) | 17 | 16 |
| DELIGHT | 6 new; the earlier 23 still hold | 9 new | 14 |

Round-2 scorecard, 19 open items: **14 fixed, 2 partly fixed, 3 accepted skips, 0 not fixed.**

<img src="step-201.png" alt="Home, Ready, red filament loaded" width="760">

## Resume after a runout: what the printer received

Counted on the fake printer in journey 12 ([log-j12.txt](log-j12.txt)). "Resume commands" is the number of `POST /printer/print/resume` the fake received for that action.

| | What the owner did | Resume commands | What the screen did | Step |
|---|---|---|---|---|
| A | Tap, slot empty | **0** | Caption changes to "Load a spool first / Hold to resume anyway". It goes back to the resting caption within 4 s. | [501](step-501.png) → [502](step-502.png), [503](step-503.png) |
| B | Four quick taps, slot empty | **0** | Same. | |
| C | Hold, let go at 0.6 s | **0** | A line fills under the caption while the finger is down. | [504](step-504.png), [505](step-505.png) |
| D | Hold for the full second, slot empty | **1** | Print resumes (owner override). | [506](step-506.png) |
| E | Tap, then full hold, while the ACE reports filament moving | **0 + 0** | Resume is dim: "filament moving". | [507](step-507.png), [508](step-508.png) |
| F | Tap, new spool in the slot but not loaded yet | **0** | "Load a spool first / Hold to resume anyway". | [510](step-510.png), [511](step-511.png) |
| G | Tap, then full hold, during the app's own Load | **0 + 0** | "filament moving". | [512](step-512.png), [513](step-513.png) |
| H | Normal tap after the load, plus an impatient second tap | **1** | Resume is the white button again; printing resumes. | [514](step-514.png), [515](step-515.png) |
| I | Tap after an ordinary pause | **1** | Unchanged from before: a plain tap. | [516](step-516.png), [517](step-517.png) |

The full runout journey (j7) sent one Resume in total. In round 2 the same script sent two, one of them with the slot empty.

<img src="detail-resume.png" alt="Resume button: resting, after a tap, hold in progress, filament moving, after the load (enlarged 3×)" width="760">

## Findings

### Open minors

New in this round (r1–r10), then the ones carried over.

| # | Finding | Steps | Suggested fix |
|---|---|---|---|
| r1 | **The locked Resume button hides its own name.** "Resume" is small, grey and pressed against the top edge; the two amber lines below it are what the eye reads. "Slot 2 · feed unverified" is engineer wording. | [501](step-501.png), [detail-resume.png](detail-resume.png) | Keep "Resume" at normal size. Resting caption: "Slot 2 is empty · hold to resume anyway". |
| r2 | **A new spool that is in the slot but not loaded is not noticed on the Print screen.** It still says "Out of filament · Slot 2 · ran out", and a tap on Resume answers "Load a spool first". The Filament screen gets it right ("replacement spool present", white Load button). | [509](step-509.png), [510](step-510.png), [511](step-511.png) | Print screen: "New spool found in slot 2. Tap Filament, then Load." |
| r3 | **After the hold override the screen forgets the slot is empty.** It shows "PRINTING · Black · waiting for the ACE" with no warning left. What the real firmware does here is not known. | [506](step-506.png) | Keep an amber "Slot 2 still empty" line until filament is confirmed. Try the override once on the printer. |
| r4 | **Home says "Heating 96°→220°" for the first part of a filament load.** "Loading filament…" appears only once the filament feeds. In round 2 Home said "Loading filament…" for the whole load. | [601](step-601.png), [602](step-602.png), round 2: [49](../fable-walk2/step-49.png) | "Loading filament · heating 96°→220°", or keep "Loading filament…" throughout. |
| r5 | **The Home heating readout does not say which heater.** With the nozzle and the bed both heating it shows only the bed ("Heating 104°→110°") while the nozzle is at 180° of 220°. | [543](step-543.png), [544](step-544.png) | "Bed 104°→110°" / "Nozzle 180°→220°"; show the one further from its target. |
| r6 | **The loaded tile on Home swaps its two lines and drops the material.** "Orange / Loaded" sits beside "PLA / Black" and "PETG / White", so the top line is a colour on one tile and a material on the others. | [541](step-541.png), [201](step-201.png) | "PLA · Orange / Loaded", or put the colour on top on every tile. |
| r7 | **Black on the model's tube is subtle.** It is now a darker, thicker tube with a faint rim, and the bare (unloaded) tube is a thin pale-grey line that could pass for grey filament. The slot tile ("Black / Loaded") carries the message, so this no longer blocks anything. | [581](step-581.png), [212](step-212.png), [detail-tube.png](detail-tube.png) | Make the bare tube darker or dashed. |
| r8 | "Starting…" has the orange heating dot before anything is heating (nozzle 23°, bed 24°). | [19](step-19.png) | Neutral dot until a heater has a target. |
| r9 | The model still cannot be turned during a print and gives no sign why. It now faces front, so nothing is lost. | [551](step-551.png) | Leave as is, or let it turn and spring back. |
| r10 | While printing, the progress bar and the ring on the model take the spool colour for some spools (blue) and stay silver for others (red, white, black). The dot is status-only now, so this is the last place a colour is sometimes a spool and sometimes a status. | [235](step-235.png), [205](step-205.png), [265](step-265.png) | Silver for every spool, or the spool colour for every spool that is not red. |
| n8 (rest) | The Files list still gives no hint that a file's colour is not loaded ("PLA · 2h 36m" for a gray file with no gray spool). The Start row is fixed. | [184](step-184.png) | A small amber "colour differs" chip, like "No ABS loaded". |
| n4 (rest) | On the empty runout slot, Unload is offered ("slot 2 to the ACE") without saying why. | [144](step-144.png) | Caption "clears the old filament end", or dim it. |
| m3 | No way to cancel while "Starting…". Accepted skip (see scorecard). | [19](step-19.png) | Later release. |
| n10 | A manual slot choice sticks to the file. Accepted skip. | [175](step-175.png) | Later release. |

Also still true from round 2: with Wi-Fi off, Settings says "Not connected · See printer guide for setup" without naming the Stock screen ([104](step-104.png)). Unchanged, not counted again.

### Round-2 scorecard

"Before" is the round-2 screenshot, "After" is this build.

| # | Round-2 finding | Status | Before → After | Notes |
|---|---|---|---|---|
| N1 | Home status not readable | **Fixed** | [201](../fable-walk2/step-201.png) → [201](step-201.png); [207](../fable-walk2/step-207.png) → [208](step-208.png); [143](../fable-walk2/step-143.png) → [143](step-143.png) | A full-size word beside the dot in every state: Ready, Heating 120°→220°, Printing 42%, Paused, Out of filament, Starting…, Loading filament…. It stays when the model is turned away ([306](step-306.png)). |
| M3 | Loaded colour on Home | **Fixed** | [53](../fable-walk2/step-53.png) → [52](step-52.png); [70](../fable-walk2/step-70.png) → [70](step-70.png); [154](../fable-walk2/step-154.png) → [154](step-154.png); [291](../fable-walk2/step-291.png) → [581](step-581.png) | The tube takes the colour straight after a load, follows a spool swap during a print (blue, not the old orange), and goes bare after an unload ([212](step-212.png)) or a runout ([143](step-143.png)). The tile says "Loaded". Black is visible but subtle (r7). |
| N2 | Resume works with an empty slot | **Fixed** | [156](../fable-walk2/step-156.png) → [501](step-501.png); [157](../fable-walk2/step-157.png) → [502](step-502.png) | See the table above: 0 commands on a tap, 1 on a full hold, 0 while filament moves, 1 on a normal tap after the load. Leftovers: r1, r2, r3. |
| M4 | Controls hint overlapped "Holding" | **Fixed** | [32](../fable-walk2/step-32.png) → [32](step-32.png) | The hint sits beside the tabs and touches nothing. |
| m3 | No cancel while Starting | **Accepted skip** | [19](../fable-walk2/step-19.png) → [19](step-19.png) | The stated reason holds up: a Stop sent before the job exists could race the start. A held Stop is there as soon as the Print screen appears ([39](step-39.png)). Stays a minor. |
| m13 | Home stays "Error" after OK | **Fixed** | [123](../fable-walk2/step-123.png) → [123](step-123.png); [210](../fable-walk2/step-210.png) → [210](step-210.png) | Green "Ready" on the line and on the model. |
| m14 | Boot frames mix "..." and "…" | **Accepted skip** (false positive) | [boot-0](../fable-walk2/boot-0.png) → [boot-0](boot-0.png) | Every decoded boot frame uses the real "…". Nothing to fix. |
| n1 | Lamp on the model ignores the Light button when busy | **Fixed** | [204](../fable-walk2/step-204.png) → [204](step-204.png); [205](../fable-walk2/step-205.png) → [205](step-205.png); [10](../fable-walk2/step-10.png) → [541](step-541.png) | Pill and chamber agree while heating, printing, paused and 2.5 s after boot. |
| n2 | Colours mean different things | **Fixed** | [143](../fable-walk2/step-143.png) → [143](step-143.png); [203](../fable-walk2/step-203.png) → [203](step-203.png); [235](../fable-walk2/step-235.png) → [235](step-235.png); [41](../fable-walk2/step-41.png) → [41](step-41.png) | Runout is amber on the model, the dot, the bar and the tile. Heating is orange everywhere. The dot shows status only. Close-up: [detail-status-face.png](detail-status-face.png). |
| n3 | Model says "Ready ✓" while Home says "Starting…" | **Fixed** | [19](../fable-walk2/step-19.png) → [19](step-19.png), [20](step-20.png) | The model shows the temperature ring. Leftover: r8. |
| n4 | Nothing confirms the reload | **Fixed** | [151](../fable-walk2/step-151.png) → [151](step-151.png); [152](../fable-walk2/step-152.png) → [152](step-152.png) | "Slot 2 loaded. Tap Resume." on both screens; "Back to print" is the white button, then Resume is. It stays until the owner acts. Leftover: Unload caption. |
| n5 | "Back to print" squeezed in the header | **Fixed** | [144](../fable-walk2/step-144.png) → [144](step-144.png) | Small gaps on both sides; after the load it moves to the button row ([150](step-150.png)). |
| n6 | Unexplained dot for the loaded slot | **Fixed** | [201](../fable-walk2/step-201.png) → [201](step-201.png); [265](../fable-walk2/step-265.png) → [265](step-265.png) | The word "Loaded", also on a white spool and during a print. Leftover: r6. |
| n7 | "colour" / "color" mix | **Fixed** | [17](../fable-walk2/step-17.png) → [17](step-17.png); [183](../fable-walk2/step-183.png) → [183](step-183.png) | Every on-screen string now uses "color". No "colour" in any of the 258 captured screens. |
| n8 | Amber row does not name the file's colour; Files list silent | **Partly fixed** | [171](../fable-walk2/step-171.png) → [171](step-171.png); [184](../fable-walk2/step-184.png) → [184](step-184.png) | Row: "Slot 3 · Orange PLA / File color · Gray". The Files list is unchanged. |
| n9 | Model frozen facing backwards during a print | **Partly fixed** | [310](../fable-walk2/step-310.png) → [548](step-548.png), [549](step-549.png) | Turned to the back, then a print began: facing front within 2 s. Still cannot be turned during the print (r9), which no longer matters. |
| n10 | Manual slot choice sticks | **Accepted skip** | [175](../fable-walk2/step-175.png) → [175](step-175.png) | Unchanged. The row is honest about it ("File color · Gray"). Stays a minor. |
| n11 | Home tile does not mark the slot that ran out | **Fixed** | [143](../fable-walk2/step-143.png) → [143](step-143.png) | Amber ring, "Slot 2 / ran out". |
| n12 | Black spool looks like an empty bay in the ACE picture | **Fixed** | [46](../fable-walk2/step-46.png) → [46](step-46.png) | Black reads as a dark winding next to the empty bay; also with navy and near-black spools ([561](step-561.png)). Close-up: [detail-ace-dark.png](detail-ace-dark.png). |

<img src="detail-tube.png" alt="Tube colour: red, blue, white, black, unloaded, blue after a mid-print swap, black while printing (enlarged 5×)" width="760">

### New problems from the fixes?

| Change | Result | Step |
|---|---|---|
| Always-visible status word | Fits in every state tried, including the longest ("Heating 104°→110°", "Out of filament", "Loading filament…"). Never overlaps the temperatures. A toast covers it for a few seconds, as it covers the whole header. Leftovers: r4, r5, r8. | [544](step-544.png), [143](step-143.png), [602](step-602.png), [547](step-547.png) |
| "Loaded" wording | Clear on Home and on Filament, in every colour including white and black. Leftover: r6. | [265](step-265.png), [585](step-585.png), [150](step-150.png) |
| Orange for heating | Consistent on Home, Print, Controls and the model. With an orange spool loaded, orange (heating), amber (paused) and the spool colour stay apart because each has a word beside it. | [21](step-21.png), [545](step-545.png), [552](step-552.png), [553](step-553.png), [554](step-554.png) |
| "color" spelling | Consistent. | [172](step-172.png), [183](step-183.png) |
| Load confirmation | Works and persists. | [150](step-150.png), [514](step-514.png) |
| Model snaps to the front | Works; the model turns freely again after the print. | [549](step-549.png), [557](step-557.png) |
| Resume interlock | Works as specified. An ordinary pause is still a plain tap. Leftovers: r1, r2, r3. | [516](step-516.png), [517](step-517.png) |

### Destructive actions still need a hold

| Action | Guard | Step |
|---|---|---|
| Stop a print | Hold 1 s. A tap or an early release sends nothing. | [36](step-36.png), [38](step-38.png), [39](step-39.png) |
| Delete a file | Hold 1 s. A tap or an early release sends nothing. | [321](step-321.png), [323](step-323.png), [327](step-327.png) |
| Start with the wrong material or a shared slot | "Start anyway", hold. | [325](step-325.png), [326](step-326.png), [183](step-183.png) |
| Resume with an unverified slot (new) | Hold 1 s; a tap explains and sends nothing. | [502](step-502.png), [506](step-506.png) |
| Reboot, Stock screen | Hold. A tap does nothing. | [98](step-98.png), [101](step-101.png), [102](step-102.png) |
| Move, Home all, Load/Unload, presets during a print | Disabled with a reason. | [33](step-33.png), [155](step-155.png), [32](step-32.png) |

Single tap, judged acceptable as before: Start print, Pause, Resume after an ordinary pause or a confirmed load, Load, Unload, Dry, presets, Motors off, Restart screen, Restart firmware.

### New delights

| # | What works well | Step |
|---|---|---|
| D24 | Home says its state in plain words again, and the model, the dot and the bar agree on the colour. | [201](step-201.png), [208](step-208.png), [143](step-143.png) |
| D25 | Runout reads the same in four places at once: status line, model, progress bar, and the amber-ringed tile. | [143](step-143.png) |
| D26 | Resume cannot be hit by accident on an empty slot, yet the owner is never trapped: a hold overrides. | [502](step-502.png), [504](step-504.png) |
| D27 | "Slot 2 loaded. Tap Resume." with the right button turned white on both screens. | [150](step-150.png), [514](step-514.png) |
| D28 | The tube on the model changes colour the moment a load finishes or a spool is swapped mid-print. | [52](step-52.png), [154](step-154.png) |
| D29 | A black spool is now plainly a spool in the ACE picture. | [46](step-46.png) |

## What would make this a cleaner PASS

None of these block release. In order of value:

1. Try the hold override once on the real printer with an empty slot, and keep a warning on screen after it (r3).
2. Reword the locked Resume button and notice an inserted spool on the Print screen (r1, r2).
3. Keep "Loading filament…" on Home for the whole load and name the heater (r4, r5).
4. Make the loaded tile read like the other tiles (r6).

## How this was tested

- **App under test:** `scratch/integ/stack/L17.10-REL/app/`, manifest `169cc116…`. It was run from a private copy. After the walk all 641 files in the frozen tree still match the manifest and none is newer than it.
- **Printer:** the round-2 in-process fake Moonraker on a free local port. Nothing contacted the real printer; `scratch/design/host/run.sh` was not used. The address that appears in the logs (192.168.1.42) is the harness's made-up value.
- **Renderer:** host LVGL in WSL Ubuntu-24.04, 800×480, with the host build of the status-face library. Adaptive RAM was left on (the release default; round 2 ran with it off). The tint worker was off.
- **Journeys:** j1–j11 ran with the round-2 scripts unchanged, except that Black now gets the full Home run (j9k, steps 581–593). Added: j12 Resume with command counts, j13 a hunt for new problems, j14 Home wording through a load. 258 screenshots. Round-2 step numbers are kept, so `../fable-walk2/step-NN.png` is the "before" picture.
- **Script misses:** the logs hold 11 "no visible label" lines. Nine are the round-2 ones (a label the script looks for that the app, correctly, does not show). One is the same miss in the Black run, which is now full length. One is my deliberate second tap on Resume in j12, after the first tap had already resumed. None is an app fault.
- **One correction during the run:** my first j12 run aimed its holds at the instruction text instead of the Resume button and counted 0 for the override. I fixed the aim and re-ran; the table above is from the corrected run.
- **Not judged (host limits):** animation and transition timing, real touch feel, backlight dimming, the boot player in motion (frames [boot-0](boot-0.png)–[boot-4](boot-4.png) are decoded stills), and what the real firmware does with a resume on an empty slot.
- **Files:** [STEPLOG.md](STEPLOG.md) has every step with what the printer received. `log-*.txt` are the raw label dumps, `harness/` the scripts, `work/` scratch output.

Reproduce: `bash harness/all.sh j1 j2 j3 j4 j5 j6 j7 j8` then `bash harness/all.sh j9r j9b j9w j9k j10 j11 j12 j13 j14` inside WSL, with `harness/go.sh` pointing at a private copy of the app.
