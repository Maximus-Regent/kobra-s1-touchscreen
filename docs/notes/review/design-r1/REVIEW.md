# Senior design review, round 1: Kobra S1 screen redesign (prototype r2)

Reviewer: independent senior product designer (report only). Date: 2026-12-02.
Inputs: `scratch/design/AUDIT.md`, `SPEC.md`, `APPLY.md`; every `after-proto/r2-*` panel shot at 1:1; the
`evidence/` crops; `after-host/h*` for the states the panel run didn't capture; `before/` for the delta; the
3D hero report and v2 frames (`scratch/design3d/`).
Method: each image read at 1:1; zoomed crops (2–4×, nearest) and pixel/contrast measurements with Pillow. The
crops and scripts are in `scratch/review/design-r1/crops/` and `*.py`.

## Verdict: **CLOSE, not signed off**

This is a big step up from the baseline, and the foundation is right:
- The token system is disciplined: 8 type tokens, a 4-px grid, concentric radii and flat fills.
- Icons are one family and pin-sharp.
- Thumbnails are finally sharp and cropped to the object.
- The top bar no longer truncates.
- Disabled controls say why.
- The Print screen has a real hierarchy.
- Home with the hero reads as a product, not a dashboard.

What's blocking sign-off:
1. **Files meta chips wrap and clip on the panel.** This is a visibly broken component on the most-browsed
   screen.
2. **A stale error card sits over a running print, contradicting it.**
3. **The states round isn't complete.** Six of the captured "states" are duplicates or are covered by a dialog,
   and about a dozen spec'd states were never shown on the panel. I can't sign off states I haven't seen.
4. **A few system-level inconsistencies stop it from reading as ONE premium product.** These are four
   different selection treatments, a spool drawn as a bullseye, a "filament" symbol that changes form from
   screen to screen, invisible progress tracks, and the hold sweep.

None of this is a rethink. With the P0s and P1s below fixed and the missing states captured, I'd expect to
sign off in the next round.

Ranks: **P0** = looks broken or misleads · **P1** = clearly below the bar or breaks the system · **P2** = polish.

---

## 0. Evidence gaps (fix the capture before the next review)

| # | Rank | What | Fix |
|---|---|---|---|
| E1 | P1 | **Duplicate frames:** `r2-p02-files-loading` is byte-identical to `r2-p01-home-first`, and `r2-q12-move-printing` is identical to `r2-q11`. So Files loading on the panel and Controls → Temperature while printing were never captured. | In `tools/cap_r.sh`, navigate first, wait for the screen's first frame, then capture. Assert that consecutive captures differ (`cmp`). |
| E2 | P1 | **States hidden under a dialog:** `r2-q05-print-starting` and `r2-q06-print` are covered by the error card from q04, so the heating/starting Print state was never reviewable (the host render `h17` has the same problem). | Dismiss the card in the script, and fix P0-2. Re-capture Print starting with "Heating" and "The bed: 41° → 60°" visible. |
| E3 | P1 | **Tune dialog missing:** `r2-q07-tune` shows the plain Print screen. I reviewed Tune from `after-host/h19` only. | Capture it on the panel. |
| E4 | P1 | **Spec'd states never shown on the panel.** Not shown: Home empty (no files), Files empty, Start "That file is gone", Start "Start anyway" (hold), Start "Printer busy", Filament loading/busy, dryer on (`Drying 45° · 3h 12m left`), the Settings dim "after the print" state, the fallback screen, the two-line banner on a full-width screen, the wake-from-dim first frame, and the first frame after boot. Also missing: a Files page with a non-Latin (CJK) name. | Add these to the capture script. PRODUCT-BAR requires "every state has a deliberate look", so sign-off covers them. |

---

## 1. System-wide findings (fix once, every screen improves)

### P0

**S-P0-1 · Files meta chip text wraps and clips** (`r2-p04-files-p2` tile 6 "PLA · 3h 35m"; `r2-p05-files-az`
tile 2 "PETG · 1h 23m" and tile 3 "No ABS loaded"; zoom: `crops/files-az-chips.png`, `crops/files-p2-chip.png`).
The label wraps to 2 lines inside a 24-px chip, so the top line is cut by the chip and the bottom line by the
band. The chip is also too narrow for its text, even though there are 60–80 px of free band to the right. The
chip width is computed from an estimate that comes out short for some strings.
- **Fix:** label `set_long_mode(LONG_MODE.CLIP)` (single line, never wrap) with width `SIZE_CONTENT`.
- Chip width = dots + gap 6 + measured text width (`lv.text_get_size` with the `CAPTION` font) + padding 2×8,
  capped at 184 (thumb − 16). Fall back to `DOTS` only above 184.
- Height stays 24, and the label is centred by its 22-px line box.
- Add a regression string set to the capture data:
  - `PETG · 10h 23m`
  - `No PETG loaded`
  - 4 dots + `PLA · 12h 05m`
  - `ABS · 3h 35m`

**S-P0-2 · An error card outlives its state and contradicts the screen** (`r2-q05`, `r2-q06`, `h17`).
"Starting the print didn't work · …so the print wasn't started" sits over a screen that says PRINTING, at 38 %.
Whatever the harness did, the app must never show both.
- **Fix:** each error card carries the state it's about (`ctx='start'`).
- Dismiss it automatically when that context is resolved: `print_stats.state` becomes `printing`/`paused`, or
  the job changes.
- It is also dismissed when the user navigates to another full-width screen. Motion's exit token applies.

### P1

**S-P1-1 · Four different "selected" treatments.** These are:
- rail = `S` fill;
- tabs = `S3` fill;
- tiles and slot picker = 3-px `TX` outline;
- Tune values = `PRI` white fill (`h19`).

The white fill is the worst: a white filled button means "primary action" everywhere else, so in Tune `100%`
reads as a button to press, not as the current value.
- **Fix:** two treatments only.
  - **Navigation** (rail, tabs) = surface step: selected `S3 #363b43` with `TX` text. Rail selected moves
    from `S` to `S3`, which matches tabs.
  - **Choice among options** (slot tiles, slot picker, Tune values, sort) = 3-px `TX` outline, `pad 0`, on the
    option's normal fill.
- Tune: current value `s2` + 3-px `TX` outline, label `TX`. Drop the `sel` kind.

**S-P1-2 · The spool reads as a bullseye/target, not a spool** (`r2-p09` tiles, `crops/fil-spool.png`;
Home chips; the slot picker; Print). A flat colour disc, a black hairline circle and a black hub, at 88 px,
looks like a radio button or a dartboard. It is the most repeated object in the app (13 instances across Home,
Filament and the picker), so it sets the tone.
- **Fix (cheap, no runtime alpha):** pre-render a greyscale **spool shading bitmap** per size (32/40/48/56/88)
  in the same pack as the icons, drawn as one A8 image recoloured with the filament colour, plus one fixed
  overlay (XRGB, baked). It has:
  - an outer flange rim 1.5–2 px with a top-left highlight at +18 % value;
  - 3 faint winding rings at −6 %/−10 %/−6 % value at radii 0.78/0.66/0.54 R;
  - a hub of `WELL #111316` with a 2-px `S3` rim and 3 spoke cut-outs.
- Keep the `#9aa0a8` rim rule for dark filaments.
- Empty = a hollow 3-px `TXOFF` ring only (unchanged).
- If no bitmap: at least remove the black hairline circle (it is what makes it a target), and draw the hub as
  `S` with a 2-px `TX3`-at-40% ring (preblend `#3a3f46`).

**S-P1-3 · The "filament" symbol changes form across screens.** Start rows use a 20-px flat swatch, so on the
same row there's a swatch on the left and a spool on the right (`r2-p06`, `crops/start-row.png`). Black
filament renders as a **hollow grey ring**, which is the app's symbol for "empty slot" and, in red, for
"problem". White ABS (`r2-q01`) is a filled disc, so the two swatches don't even match each other. The Print
"Filament" button shows a hollow ring too.
- **Fix:** one symbol, the spool, everywhere a filament appears: Start rows left (spool 32 at x 16), Print
  Filament button (spool 28 in place of the icon), Files chip dots excepted (12 px dots are fine).
- A black filament is a filled `#0b0b0b` disc with the `#9aa0a8` rim, never hollow.
- Hollow means empty (`TXOFF`) or missing (`BAD`) and nothing else.

**S-P1-4 · Progress tracks are invisible** (`r2-q07`/`q13`: Print bar; `r2-q09`: Home card bar). The track
is `WELL #111316` on `BG` (1.13:1) and `WELL` on `S` (1.13:1). The unfilled part of the bar, which shows how
much is left, can't be seen, and at an angle the bar looks like a fill floating in space.
- **Fix:** track `S2 #2a2e35` on `BG` (1.54:1) for the Print bar, and `S3 #363b43` on `S` cards (1.47:1) for
  Home.
- Keep the 4-px `TX` marker. Keep `WELL` for thumbnail wells only.

**S-P1-5 · The hold sweep looks like a floating blob and drops the label's contrast** (`r2-p08`,
`crops/start-hold.png`; `r2-q08` Stop).
- The sweep is a full-height child with r16, so its **leading edge is a rounded cap**. It reads as a second
  pill sliding inside the button, not as fill progress.
- `BAD` on `HOLD_BAD` is **3.1:1**, so "Delete"/"Stop" goes soft exactly while the user is confirming.
- SPEC §1.5 itself says "avoid radius on objects that animate size every frame".
- **Fix:** sweep as a **progress underline**: a child 4 px tall, r2, `BAD` (`TX` on non-destructive holds),
  at x 16 → w−16, y h−10, growing left to right.
- The button takes its pressed fill `S2` on touch-down (`BAD` on `S2` = 4.3:1) and nothing else changes.
- This is cheap (the dirty area is 4 px tall), reads clearly as "keep holding", and needs no `HOLD_BAD`/
  `HOLD_PRI` tokens.
- On completion, flash the whole button to `HOLD_BAD` for one motion "confirm" tick if motion wants a payoff.

**S-P1-6 · The "Printing" status looks inactive** (`r2-q09` top bar "● Printing" in silver/grey). The accent
fallback (`SILVER`) on a black filament makes the most important live status look like a dimmed label next to
a green "Ready".
- **Fix:** status word always `TX` (white) `BODY_S`; only the 10-px dot carries the state colour (accent /
  `WARN` / `BAD` / `OK`).
- The same applies to the "PRINTING" overline on Print: keep the accent for the dot/bar, overline `TX2`.

**S-P1-7 · Raw Klipper text is the message** (`r2-p14` "Must home axis first: 0.000 0.000 0.000 [0.000]";
`r2-q17` "…See the 'verify_heater' section in docs/Config_Reference.md…"; `r2-q18` "MCU mcu shutdown: Timer too
close…" in 8 dense lines). DESIGN.md asks for **plain words + raw message + QR to the log**.
- **Fix:** a small mapping table (regex → headline + one plain sentence). Cover at least:
  - `Must home axis first` → "Home the printer first"
  - `not heating at expected rate` → "The nozzle didn't heat up as expected" / "Check the heater cable and the
    nozzle sock."
  - `Timer too close` → "The printer's controller stopped" / "The printer was too busy. Restart the firmware to
    continue."
  - `Move out of range`, `ADC out of range`, `Lost communication with MCU`, `ACE …` timeouts.
- Headline = the mapped title (`HEADLINE`). Body = the plain sentence (`BODY TX2`). Then the raw message in
  `CAPTION TX3`, max 3 lines with `…`, under a 2-px `S2` divider, plus the log path (or a 96-px QR at the
  card's right).
- Strip coordinate tuples (`\d+\.\d{3}( \d+\.\d{3})+ \[.*?\]`) from any card body.

**S-P1-8 · Information is shown in a filled card** (`r2-q17`, `r2-q18` message card = `S` fill). This breaks
"filled = tappable", the rule this redesign applied carefully on Settings.
- **Fix:** the error-screen message card becomes an **info card**: no fill, 2-px `S2` border, r16, padding 16.

### P2

**S-P2-1 · Overline casing is inconsistent.** Most overlines are caps with +1 tracking (`NEWEST FILE`,
`PRINTING`, `FILAMENT`), but Controls uses sentence-case `Nozzle`/`Bed` in the same `LABEL TX3` role.
- **Fix:** `NOZZLE`/`BED` as caps +1, or (better) promote them to `TITLE TX` row titles, since they label a
  control group, not a section.

**S-P2-2 · Cap-height alignment to images and cards.** Text is placed by its line box, so first lines sit 4–6 px
below the top of the image or card beside them:
- Start name cap-top 76 vs thumb 72.
- Print "FILAMENT" cap-top 123 vs hero digits 119 vs "PRINTING" 74.
- **Fix:** rule "a first line's cap top aligns with the top edge of the neighbouring image/card" → offset
  `−(lh − cap)/2`: −5 px for `TITLE`, −4 for `BODY*`, −3 for `LABEL`.
- On Print, put the FILAMENT block's overline on the `PRINTING` overline row (y 72), so Print's and Done's
  right columns both start at y 72 (Done's thumbnail already does).

**S-P2-3 · Top-bar baselines.** These were measured on `r2-p01`:

| Item | Baseline y |
|---|---|
| Title | 41 |
| Readings and clock | 39 |
| Status "Ready" | ~38 |
| "Light" label | ~36 (sits 2 px high in its pill) |

- **Fix:** put title, status, readings and clock on one baseline (y 40).
- Nudge the pill label +2 px (centre caps, not the line box).

**S-P2-4 · Weak 48-px marks.** The 48-px marks (`r2-q20`/`q21` unplug, empty folder) use the 24-grid 2-px stroke
scaled. At 48 they're spindly under a 32 ExtraBold headline, and the unplug glyph's optical size is ~38 px.
- **Fix:** render the 48 marks at **3 px** stroke (pixel-fitted) or at 56 px with 3 px.

**S-P2-5 · Glyph semantics.** Nozzle = a funnel/filter shape (reads as "filter"); Filament rail = a CD "disc";
Settings Rinkhals card = the same gear as the Settings rail; Print "Back to print" uses a leading `>` (a
forward chevron on a "back" label).
- **Fix:** custom 24/28 glyphs on the Lucide grid for **hotend** (heater block + nozzle cone) and **spool**
  (reuse the spool silhouette as the Filament rail icon).
- Rinkhals → `layers` or `package`.
- "Back to print" → no leading icon, trailing chevron-right 24 (`ONPRI2`), or the `printer` glyph leading.

**S-P2-6 · Disabled fill almost disappears on black.** `DIM #101215` on `BG` is 1.12:1; the 12-button jog grid
(`r2-p12`) reads as smudges, and at an angle it vanishes.
- **Fix:** `DIM = #15171b`. It stays clearly darker than `S #1c1f24`, but the shapes hold.
- Keep `TXOFF #5c626b`.

**S-P2-7 · The HERO token is used for words.** SPEC §1.1 says HERO is "digits, h, m, space only" and DESIGN.md
asks for a pre-rendered digit-only bitmap font, yet §4.7 sets "Heating"/"Starting" in HERO.
- **Fix:** while heating, show the bed/nozzle temperature in HERO (`60°`) with the word in the overline
  (`HEATING`), or set the word in `DISPLAY 56`.
- Separately, set the **units** smaller: digits `HERO 120`, `h`/`m` in `DISPLAY 56` on the same baseline, with
  4 px before each unit (`1h 05m` → **1**h **05**m). That is the Apple/Bambu treatment and much more refined
  than full-size units (`crops/print-hero.png`).

---

## 2. Home (`r2-p01`, `p16`, `p17`, `q03`, `q04`, `q09`, `q15`)

| # | Rank | File | Problem | Fix |
|---|---|---|---|---|
| H1 | P1 | `r2-p01`, `crops/home-hero.png` | **The hero's ACE spools don't match the ACE state** shown 20 px away (chips: White PETG / Grey PLA / Charcoal PLA / Empty; hero: four near-black spools). The panel is running the v1 304×404 frame. | Integrate the v2 320×428 frames with tint masks so the hero's spools follow `ACE` slot colours (and an empty slot shows no spool). Also follow the Light pill: show the light-on/off frame set to match the chamber light. That's the detail that makes the hero feel alive. |
| H2 | P2 | `r2-p01` | The name runs to 3 lines of `TITLE` 24 Bold in a 184-px column ("Base plinth / (top face / down)"), so the card is all name. | Name `BODY_S` 20 SemiBold `TX`, max 3 lines (fits ~22 chars/line), overline stays. Or keep `TITLE` with max 2 lines + middle ellipsis. |
| H3 | P2 | `r2-q03` | **Triple redundancy while starting:** the banner says "Starting … heats up first", the card overline says STARTING and the primary says "Starting… heating up first". The banner also hides the title and status for 6 s. | No banner when the screen already shows the state; the banner is for results that have nowhere else to show. |
| H4 | P2 | `r2-q03` | The busy primary (`Starting…` dim) has no live element, so for 30–120 s of heating the screen looks frozen. | The sub-label carries the live step: `Heating bed 41° → 60°`, then `Probing 12/25`, then `Heating nozzle`. Motion can add a 1-px shimmer if they want; the live text alone fixes it. |
| H5 | P2 | `r2-p01` | The hero's printer screen shows the stock Anycubic UI (orange). | When the 3D lead re-renders, put a still of *this* Home on the printer's screen texture (a nice self-reference, ~40 px wide). |
| H6 | P2 | `r2-q09` | While printing, no slot chip shows "Feeding" (spec §3.7), so nothing ties the chips to the print. Possibly a harness data gap. | Verify with an active tool. The active chip gets a 3-px accent outline + `LABEL` "Feeding" in place of the colour name. |
| H7 | P2 | `r2-p01` | The brightest element on screen is the hero's silver frame, not the primary. | Fine for a hero, but ask the 3D lead to keep the frame's peak highlight ≤ `#d8dbe0` so `PRI #f2f3f5` stays the brightest object. |

**Hero frame (judged as requested).** The frame itself is right:
- It sits on pure black with no box.
- The visible printer spans x 122–393 and y 84–467. That leaves 31 px to the card column and puts it on the
  card top (72) and chip bottom (464) lines within 12 px.
- The column centre is 264 and the object centre is 257, a 7-px left bias you can leave or fix in the camera.
- The v2 frame (320×428, edges exactly `#000`) fits without changes.
- One request: v2's floor fade runs to y 480 (the screen edge) while everything else stops at 464. Ask the 3D
  lead to end the visible reflection by ~y 470 so the bottom edge doesn't feel cropped.

---

## 3. Files (`r2-p03`, `p04`, `p05`, `h02`)

| # | Rank | File | Problem | Fix |
|---|---|---|---|---|
| F1 | P0 | `r2-p04`, `r2-p05` | Chip wraps/clips. | See **S-P0-1**. |
| F2 | P1 | `r2-p05` tile 6 | **No-thumbnail and loading look identical.** "Anycubic Paper Thread Reel Outer …" shows a blank well forever. SPEC §3.9 says no image = `WELL` + `files` glyph 28 `TXOFF`. | Draw the glyph when the metadata says there is no thumbnail (or after one failed conversion). Loading stays a plain well. |
| F3 | P1 | `r2-p05` tile 6 | **Truncation in normal use** ("…Reel Outer …"). Long 3MF names are normal, and their distinguishing part is usually at the *end* (`V24`/`V25`, `Outer`/`Inner`). | Middle ellipsis on line 2: keep the first ~10 and last ~12 characters (`Anycubic Paper Thread / Reel … Outer Ring`). The same rule applies to Start and Home names. |
| F4 | P2 | `evidence/thumb-files-after-4x` | The object is fitted into the top 68 px of a 100-px well, so it's ~80×58 px in a 200×100 well (≈ 23 % fill). Plates look tiny. | Band only where the chip is: fit the object into the **full 200×100** with a 6 % pad, and use a 32-px band only when the object's bottom-left quadrant would collide (or put the chip at the top-left, where isometric plates are usually empty). Expect ~120×84 objects. |
| F5 | P2 | `r2-p03` | Pager `‹ ›` are 56×48 with an 8-px gap and `ext_click_area 8`, so their hit areas overlap by 8 px (and the left one overlaps the `1 / 8` label). | Buttons 64×48, gap 8, `ext_click_area` vertical only (pad the touch area with a transparent 64-tall parent), or accept that the later sibling wins and make sure that's `›`. |
| F6 | P2 | `h02` | The loading tiles are fine but static. | Motion: a single 150 ms opacity fade-in per thumbnail when it lands (no layout change). |
| F7 | P2 | `evidence/thumb-home-after-3x`, `thumb-start-after-4x` | Dark-filament objects are murky: `#3b3b3b` on `WELL` is 1.7:1. | In `thumbs.py`, if the object's mean luminance < 0.2, apply a gamma lift (γ 0.8) to the object pixels only before flattening. That's a one-time conversion cost. |

---

## 4. Start (`r2-p06`, `p07`, `p08`, `q01`, `q02`)

| # | Rank | File | Problem | Fix |
|---|---|---|---|---|
| T1 | P1 | `r2-p06`, `r2-q01` | **96 px of dead band** between the last filament row (296) and the action row (392). The audit's 3.1 "dead space" is still there; the screen is top-heavy. | Anchor the rows to the bottom: rows end at y 376 (16 above actions), so 1 row → y 312, 2 rows (2 cols) → y 312, 3–4 rows → y 240/312. Then grow the thumbnail to fill the head: 256×**160**, and keep the head column. Or keep the rows at y 232 and grow the thumb to **304×171** (16:9) with the head column at x 440. I prefer the first. |
| T2 | P1 | `r2-p06` | **Primary position breaks the system rule.** SPEC §2: "primary first (leftmost) and widest". Print, Done and Error follow it, but Start puts **Delete leftmost** (the thumb-natural spot) and the primary on the right. | `Start print` (pri) 440 at x 120, `Delete` (dng, hold) 216 at x 568. |
| T3 | P1 | `r2-p06` | Black PLA swatch = hollow ring (see S-P1-3); the left swatch and the right spool are two symbols for one thing. | Spool 32 on the left; the right side keeps the slot column. Drop the right-hand spool 32 (it repeats the left one) and show `Slot 3` over `PLA ✓`. |
| T4 | P2 | `crops/start-row.png` | The ✓ is ~10 px with a thin stroke, weaker than the 18-px caption it qualifies. "PLA" is also repeated (left material and right match). | Right column: `Slot 3` `LABEL TX` over `Matches ✓` `CAPTION OK` with a 24-px `check` glyph (stroke 2). Mismatch: `PETG loaded` `CAPTION WARN`. |
| T5 | P2 | `r2-p07` | The slot picker codes the match by colour only (PETG amber, PLA green) with no words, unlike the rows (✓). | Second line `PETG · different` (`WARN`) / `PLA ✓` (`OK`) / `empty` (`TXOFF`). |
| T6 | P2 | `r2-q01` | Name wraps with an orphan ("…PRINT / FIRST"). | Balance 2-line names: break at the space nearest the middle when the second line would be < 40 % of the first. |
| T7 | P2 | `r2-q01` | The problem state has a dim primary and no forward path on the button; the fix lives in the row. | Keep the dim primary, but make the sub-label point there: `Start print` / `pick a slot above`. |

---

## 5. Filament (`r2-p09`, `p10`, `q10`)

| # | Rank | File | Problem | Fix |
|---|---|---|---|---|
| L1 | P1 | `r2-p09` | The spool bullseye (S-P1-2) is at its largest (88 px) here. | S-P1-2. |
| L2 | P2 | `r2-p10` | The empty tile says `Empty / Slot 4` while its corner already says `4`, which is redundant. | Second line `Put a spool in`, `CAPTION TX3`. |
| L3 | P2 | `r2-q10` | A selection from before the print persists (Slot 4 ringed) on a screen where nothing can be loaded. | While printing, select the active slot by default (accent ring) and show its status `Feeding`. |
| L4 | P2 | `r2-p09` | The detail row floats: 18 px under the tiles, 34 px above the actions, and the dryer status 248 px away on the right. | Detail row at y 316 is fine; put a 2-px `S2` divider at y 308 (x 120..784), so tiles / detail / actions read as three bands. |

---

## 6. Controls (`r2-p11`, `p12`, `p13`, `p14`, `q11`, `h23`)

| # | Rank | File | Problem | Fix |
|---|---|---|---|---|
| C1 | P2 | `r2-p11` | `Off` over `target` reads as the phrase **"Off target"**. | Overline above the value: `TARGET` `LABEL TX3` +1 at the top of the − … + group, then the value (`Off` / `220°`) centred under it. |
| C2 | P2 | `r2-p12` | When not homed, `Home all` is the one thing to do but it's a secondary button; the screen has no primary. | `Home all` = `pri` while not homed, `n` once homed. |
| C3 | P2 | `r2-p11`, `p12` | Tabs (2 × 176) leave 312 px of empty row and read as two loose buttons. | A real segmented control: one `S` r12 track 352×48 with 4-px inner padding, selected segment `S3` r8. Or 2 × 328 full width. |
| C4 | P2 | `r2-q11`, `h23` | The printing "Move" empty state has no mark (unlike every other empty state), the copy says "a **paused** print" while printing, and the 2nd line is an orphan ("print ends."). | Mark 48 `TXOFF` (`move` glyph) + `TITLE` + `CAPTION TX2` with a hand break: "Jogging would ruin the print. / Moves come back when it ends." |
| C5 | P2 | `r2-p11` | The Nozzle and Bed groups sit 40 px apart, while the system's group gap is 16/24. | 24 px between groups + a 2-px `S2` divider, and use the freed 16 px for the presets (72 tall, rule-compliant for a key action). |
| C6 | P2 | — | DESIGN.md's Controls rework also asks for extrude/retract, fans and a jog-distance segmented control. | Out of visual scope; flag to the lead so it's a decision, not an omission. |

---

## 7. Settings (`r2-p15`)

| # | Rank | Problem | Fix |
|---|---|---|---|
| G1 | P2 | The Wi-Fi card's title is the SSID `Lab`, which reads like a product name. | Title `Wi-Fi`, detail `Lab · 192.0.2.147 · strong`. |
| G2 | P2 | The note floats at y 250 with 100 px of void under it. | Move the note to just above the actions (cap-bottom at y 376), so it captions the buttons it explains. |
| G3 | P2 | `Anycubic screen / Hold · restarts` fills its 216-px button with ~8 px side padding (spec 12). | Label `Stock screen`, or drop the icon on this one button. |

---

## 8. Print, Paused, Tune (`r2-q06`–`q08`, `q13`, `h19`)

| # | Rank | File | Problem | Fix |
|---|---|---|---|---|
| P1 | P1 | `h19` | Tune `sel` white fill reads as a primary. | S-P1-1. |
| P2 | P2 | `r2-q07` | Action widths 208/200/176/160 look arbitrary, not ranked. | Primary 240 + three 168 (240 + 3×168 + 3×8 = 768). |
| P3 | P2 | `r2-q07` | The Filament button's sub-label `ACE Pro` says nothing (SPEC §4.7 says swatch + `Slot 2`). | Spool 28 + `Filament` / `Slot 2 · Black`. |
| P4 | P2 | `r2-q07` | Hero units are full size. | S-P2-7. |
| P5 | P2 | `r2-q07` | The FILAMENT block is off the hero's lines. | S-P2-2. |
| P6 | P2 | `r2-q13` | The paused reason is good. The hero time in `TX3` grey reads "dimmed" correctly, but the paused bar fill in `WARN` on an invisible track (S-P1-4) loses its extent. | S-P1-4. |

---

## 9. Done, Stopped (`r2-q14`, `q16`)

| # | Rank | Problem | Fix |
|---|---|---|---|
| D1 | P2 | Stopped: the hero `30m` has no meaning on its own (elapsed? left?). | Sub `30m printed · stopped at 52 %`, or hero = `52%` with sub `stopped after 30m`. |
| D2 | P2 | `Bed 48° → 35° to remove the print` reads like an equation. | `Bed 48° · cooling to 35° for removal`, then `Bed 31° · ready to remove` in `OK`. |
| D3 | P2 | 60 px void between the bed line and the actions; the right column ends at 264. | Thumbnail 256×**232** (72..304) so it ends on the bed line, or add the filament used (spool 32 + `27 g White PLA`) at y 316 on the right. |

---

## 10. Error screens and dialogs (`r2-p14`, `q04`, `q17`, `q18`, `p07`, `h19`)

| # | Rank | File | Problem | Fix |
|---|---|---|---|---|
| X1 | P1 | `r2-p14`, `q17`, `q18` | Raw Klipper text. | S-P1-7. |
| X2 | P1 | `r2-q17`, `q18` | Filled info card. | S-P1-8. |
| X3 | P2 | `r2-q17`, `q18` | Full-width error screens drop the Menu pill, so the top bar's left half is empty and the readings float. | Keep the Menu pill (it's the way out) or put the overline `PRINT FAILED` in the top bar at x 16, then move the headline up to y 72. |
| X4 | P2 | `r2-p14`, `q04` | The error card's single OK is `S2` grey on `BAD_S` maroon (1.27:1 surface step), which looks muddy. | OK = `pri` (white). It's the only action in the modal; the primary under the scrim doesn't count. |
| X5 | P2 | `r2-q04` | Punctuation: card bodies have no final period while banners do. | One rule: sentences end with a period in bodies, labels don't. |
| X6 | P2 | `r2-q17` | The headline "The print stopped with an error" is generic. | From the mapping table (S-P1-7): "The nozzle didn't heat up as expected". |

---

## 11. Boot and offline (`r2-q19`, `q20`, `q21`)

| # | Rank | Problem | Fix |
|---|---|---|---|
| B1 | P2 | The block (mark → text) is centred at y ≈ 176, so it sits high on an empty screen. | Centre the mark + headline + body block on y 200 (optically centred in 0..392, so the 45-s variant keeps the same position with no jump). |
| B2 | P2 | Boot mark = the bullseye spool. | The new spool bitmap (S-P1-2) at 56. |
| B3 | P2 | SPEC §5 says the readings keep their last values and the clock reads `reconnecting` while offline, but the offline screen has no top bar. | Either show the top bar (readings `TX3` = stale, clock `reconnecting`) or change the spec. I'd show it: it tells the owner the screen itself is alive. |
| B4 | P2 | Thin 48-px unplug mark. | S-P2-4. |

---

## 12. Render cost (single core, software rendering)

The system is already cheap: flat fills, baked thumbnails and an A8 icon pack. These are the remaining
hotspots:

1. **The dialog/error scrim (opa 204, full screen) over a live screen.** With the hero turntable, the clock,
   temperatures and the progress bar still updating underneath, every dirty rect is redrawn **and** re-blended
   through the scrim.
   - **Fix:** while a modal is open, freeze the screen underneath: pause the hero's frame timer, and skip
     `set_text` on hidden-behind values. Or make the scrim opaque `BG` (the spec already allows it).
2. **The hero tint masks** (3D report: LVGL ADDITIVE blending per slot mask). Blending 4 masks over a 320×428
   region on every turntable frame is the most expensive draw in the app.
   - **Fix:** composite the tinted frame once per ACE-state change into the decoded LRU entry, then blit it
     opaque.
3. **The hold sweep** resizes an r16 child over a 72-px-tall area every frame. The underline version
   (S-P1-5) redraws a 4-px strip.
4. **HERO 120 ExtraBold via tiny_ttf.** Each glyph is ~10 KB A8. Make sure the glyph cache holds `0–9 h m °`
   (≈ 13 glyphs, ~130 KB), so the minute tick never re-rasterises, or ship DESIGN.md's pre-rendered digit
   bitmap font.
5. **3-px outlines on 160×228 tiles** are fine, but avoid animating them.

---

## 13. What's good (keep it)

- **Tokens.** 20 colours, 8 type styles, a 4-px spacing grid, concentric radii; they are visible in every
  shot. The Home column's 8-px rhythm (72/232/240/312/320/388/396/464) is exact.
- **Icons.** One Lucide family, pixel-fitted, no fringes (`evidence/icons-*-4x`).
- **Thumbnails.** Sharp, cropped, never upscaled, baked corners (`evidence/thumb-*-after`).
- **Top bar.** No truncation; the title is the only 24-px item.
- **Disabled states.** They explain themselves (`slot is empty`, `nothing loaded`, `after the print`,
  `load filament first`).
- **The Print/Paused hierarchy** and the paused reason in `WARN`.
- **The error card's structure** (title + reason + one action, a 2-px `BAD` border on `BAD_S`).
- **The Settings info-card treatment.** Apply the same treatment to the error screens.
