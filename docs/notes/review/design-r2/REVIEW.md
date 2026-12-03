# Senior design review, round 2: Kobra S1 screen redesign (prototype r3)

Reviewer: independent senior product designer (report only). Date: 2026-12-02.
Inputs: the round-1 review, `design/REPORT.md`, `SPEC.md`, `APPLY.md`, every `after-proto/r3-*` panel frame (55)
at 1:1, `before/` for contrast, `evidence/`. Zoomed crops (2–4×, nearest) and contrast/extent measurements are in
`review/design-r2/crops/`, `crops.py`, `crops2.py` and `measure.py`.

## Verdict: **CLOSE, one short punch list from sign-off**

The fix round was real, not cosmetic:
- All 4 evidence gaps are closed. All 55 states are on the panel and none is a duplicate or hidden by a dialog
  by mistake.
- Both round-1 P0s are fixed: chips are single-line and measured, and the stale error card is gone.
- 6 of the 8 system P1s are fully fixed. The other 2 (the spool, and one filament symbol) are fixed for every
  colour except black. The selection grammar, progress tracks, hold underline, white status
  word, mapped error copy and outline info cards all now read as one system.
- Print/Paused/Done is now genuinely premium: small units on the HERO, aligned overlines, a visible track and a
  clean hold. The Controls segmented track and target overline are good.

What still stops a sign-off. Every item is local; none needs a rethink:
1. **P0: the degree sign on the heating hero looks broken.** `60°` reads as "60 •" (a small ring at mid-height).
2. **A black spool still reads as "empty slot"**, and its hub reads as a loading spinner. Round-1 S-P1-2/3 is
   fixed for light filaments only, and black is the owner's most common filament.
3. **Live progress is set in the disabled colour** (`TXOFF` on `DIM`, 2.9:1). This affects "Heating bed 41° →
   60°" and "Loading slot 2…", the only feedback the user has for 1–2 minutes.
4. **Severity colours are mixed.** One mismatch row is red and amber at the same time, and a problem chip
   truncates its own message ("Colours share …").
5. **The new hotend glyph reads as a power plug**, on every screen and next to the "unplugged" mark.
6. **The stock-screen action has two names** ("Stock screen" / "Anycubic screen").
7. **Start still has an 80-px dead band** in the common 1-filament case (T1 is only partly fixed).

Fix these, re-capture the affected frames (listed per finding), and I'd expect to sign off without another
full round. The P2s can land during integration.

Ranks: **P0** = looks broken or misleads · **P1** = clearly below the bar or breaks the system · **P2** = polish.
Deferred and not judged: Home hero imagery and live spool tint (H1/H5/H7), missing Controls features (C6), and
motion.

---

## 1. Round-1 verification (checked on the r3 panel images)

✅ = verified on the panel · ◐ = partly fixed (a follow-up is in §2/§3) · ⏸ = deferred by the lead, not judged

| R1 # | Claimed | Panel evidence | Verdict |
|---|---|---|---|
| E1 duplicate frames | Fixed | `r3-03` ≠ `r3-02`; Controls Temperature/Move while printing are distinct (`r3-37`/`r3-38`) | ✅ |
| E2 states under dialog | Fixed | `r3-28` card over Home, then `r3-29` HEATING "41° → 60°" with no card | ✅ |
| E3 Tune | Fixed | `r3-32` | ✅ |
| E4 missing states | Fixed | Home/Files empty, gone, anyway + hold, busy, loading, dryer, Settings while printing, fallback, 2-line banner, wake, first frame, CJK are all present (`r3-01`…`r3-55`) | ✅ |
| S-P0-1 chip wrap/clip | Fixed | Single line, measured, all regression strings fit (`r3-04`, `r3-07` 4-dot `PLA · 12h 05m`) | ✅. But the problem chip now ellipsizes its message by design → **N-P1-4** |
| S-P0-2 stale error card | Fixed | `r3-29`/`r3-30` are clean | ✅ |
| S-P1-1 selection treatments | Fixed | Rail and tabs use `S3`. Tile, picker and Tune use a 3-px `TX` outline (`r3-11`, `r3-19`, `r3-32`) | ✅. The sort pill outline is questionable → P2 F-5 |
| S-P1-2 bullseye spool | Fixed | White/grey spools are lovely (rings, hub, flange highlight, `crops/fil-tiles.png`). **Black has no visible rings and a spinner-like hub** | ◐ → **N-P1-1** |
| S-P1-3 one filament symbol | Fixed | The spool is everywhere (Start rows, Print button, picker) | ◐. Black still reads hollow = "empty" → **N-P1-1** |
| S-P1-4 progress tracks | Fixed | Print `S2` on `BG` 1.54:1, Home `S3` on `S` 1.47:1; visible at `r3-31`, `r3-35`, `r3-41` | ✅ |
| S-P1-5 hold sweep | Fixed | 4-px underline, `S2` pressed fill (`r3-12`, `r3-15` TX, `r3-33`) | ✅ |
| S-P1-6 status colour | Fixed | `● Printing` is a white word with a `SILVER` dot; the overline is `TX2` | ✅ |
| S-P1-7 raw Klipper text | Fixed | Mapped headline + plain sentence + raw text in 3 lines + log (`r3-26`, `r3-45`, `r3-46`) | ✅. The copy is context-blind in one card → P2 X-1 |
| S-P1-8 filled info card | Fixed | Outline card on the error screens | ✅ |
| S-P2-1 overline casing | Fixed | `Nozzle`/`Bed` are TITLE row titles | ✅ |
| S-P2-2 cap alignment | Fixed | Start title cap top y 71 vs thumbnail 72; FILAMENT is on the PRINTING row | ✅ |
| S-P2-3 top-bar baselines | Fixed | Title, status, readings and clock share one baseline (`crops/topbar.png`) | ✅ |
| S-P2-4 48-px marks | Fixed | 3-px strokes (`r3-48`, `r3-17`, `r3-38`) | ✅ |
| S-P2-5 glyph semantics | Fixed | Rinkhals = layers ✅, "Back to print" has no icon ✅. **Hotend reads as a plug; the spool rail glyph reads as a steering wheel** | ◐ → **N-P1-5**, P2 S-3 |
| S-P2-6 DIM | Fixed | `#15171b`; the jog grid holds its shape (`r3-24`) | ✅ |
| S-P2-7 HERO units / words | Fixed | `1h 05m` small units are excellent. Heating uses the target in HERO, **but the ° is broken** | ◐ → **N-P0-1** |
| H1, H5, H7 | Skipped | 3D track | ⏸ |
| H2 Home name | Fixed | BODY_S, 2 lines | ✅ |
| H3 triple redundancy | Fixed | No banner while starting (`r3-54`) | ✅ |
| H4 live step | Partly | "Heating bed 41° → 60°" is on the button, **set in `TXOFF`, 2.9:1** | ◐ → **N-P1-2** |
| H6 Feeding | Fixed | `r3-35` chip outline + "Feeding" | ✅ |
| F2 no-thumbnail glyph | Fixed | Glyph shown (`r3-04` tile 5) | ✅. The glyph is a *folder* → P2 F-2 |
| F3 truncation | Fixed | The suffix is kept, but the cut is mid-word ("Thread R … Ring V25") | ◐ → P2 F-3 |
| F4 small plates | Skipped | 32-px band retained | ⏸ (accepted; revisit with the thumbnail cache) |
| F5 pager hit areas | Fixed | Face 64×48 looks right; hit areas can't be verified from images | ✅ (visual) |
| F6 fade-in | Skipped | Motion | ⏸ |
| F7 dark thumbnails | Fixed | Base plinth on Start/Done is lifted but still murky grey-on-well | ◐ (P2, F-6) |
| T1 Start dead band | Fixed | Rows are bottom-anchored and the thumbnail is 256×160, **but y 232–312 is still an empty full-width band with 1–2 tools** | ◐ → **N-P1-7** |
| T2 primary first | Fixed | Start print 440 left, Delete 216 right | ✅ |
| T3 swatch → spool | Fixed | Spool 32 left, slot + match right | ✅ |
| T4–T7 | Fixed | `Matches ✓` OK 24-px check, `PETG · different` in the picker, balanced titles, "pick a slot above" | ✅ |
| L2–L4 | Fixed | "Put a spool in", active slot while printing, divider at 308 | ✅ |
| C1–C5 | Fixed | TARGET overline, Home all = pri until homed, segmented track, Move empty state, 72-px presets + divider | ✅ |
| C6 | Skipped | Lead deferral | ⏸ |
| G1–G3 | Fixed | Wi-Fi title, note above actions, "Stock screen" | ✅. But other screens still say "Anycubic screen" → **N-P1-6** |
| P1 Tune selection | Fixed | `r3-32` outline | ✅ |
| P2 action widths | Partly | 240/176/160/168, which reads ranked enough | ✅ (accepted) |
| P3–P6 | Fixed | Spool 28 + "Slot 2 · Black", small units, aligned block, visible paused track | ✅ |
| D1 Stopped meaning | Fixed | "30m / Printed · stopped at 52%" is understandable but clunky | ◐ → P2 D-1 |
| D2 bed wording | Fixed | "Bed 48° · cooling to 35° for removal" → "Bed 31° · ready to remove" in OK | ✅ |
| D3 Done void | Fixed | Thumbnail 256×232 ends at y 303, but the bed line sits at 306–326 (on no shared line) and a 66-px void remains | ◐ → P2 D-2 |
| X3–X6 | Fixed | Overline in the top bar, OK = pri, periods, mapped headline | ✅ |
| B1–B4 | Fixed | Block centred ~y 200, shaded boot spool, stale readings + `reconnecting`, 3-px unplug mark | ✅. `reconnecting` overflows its column → P2 B-1 |

**Score:** 48 table rows (about 70 individual round-1 items). 34 rows are verified fixed, 10 are partly fixed
(carried into §2/§3), and 4 are deferred by the lead and not judged.

---

## 2. New and remaining findings: system-wide

### P0

**N-P0-1 · The heating hero's degree sign looks broken** (`r3-29`, `crops/heat-hero.png`).
- **What's wrong:**
  - `hero_readout` sets `°` as a DISPLAY 56 "unit" on the HERO baseline. The digits' cap top is y 115, but the °
    ring sits at y 163–182, mid-height beside the digits.
  - It reads as "60 •" or "60." on the screen the owner watches for 1–2 minutes at every print start.
- **Fix:**
  - Treat `°` as a HERO glyph, not a unit. Inter's degree sign is already superscript at cap height.
  - Render it in `HERO` 120 with 0 px gap after the last digit, and add `°` to `warm_hero_font()` (11 glyphs).
  - If the bitmap-font budget forbids it, keep DISPLAY but top-align it: `y = digit_cap_top (115)`, so the
    ring occupies y 115–134, with a 4-px gap.
  - Re-capture `r3-29`.

### P1

**N-P1-1 · A black filament spool reads as an empty slot, and its hub reads as a loading spinner**
(`r3-02`/`r3-35` Home chips, `r3-10` Start row, `r3-19` tile 2, `r3-31` FILAMENT block, Print Filament button;
`crops/home-chips.png`, `crops/fil-tiles.png`, `crops/print-fil.png`, `crops/fil-btn.png`).
- **Measured:** the `#0b0b0b` body is 1.19:1 on `S` and 1.07:1 on `BG`. Only the 1.5-px silver flange
  registers, so Black PLA and "Empty · Slot 4" are the same silhouette, a light ring around a dark centre,
  side by side on Home.
- The −6/−10 % winding rings are invisible on black.
- The hub's three cut-outs render as three gaps in a thin arc, which is exactly the iOS/Material indeterminate
  spinner. On the Print screen that says "still loading".
- **Fix (dark-filament variant of the baked shading; filament lightness < 30 %):**
  - Body = filament colour lifted to a floor of `#1a1b1e`.
  - **Invert the ring polarity:** draw the 3 winding rings *lighter*, at +10 %/+16 %/+10 % (≈ `#2c2e32`/
    `#36393e`/`#2c2e32`), 1 px at 0.78/0.66/0.54 R.
  - Flange `DARK_RIM #9aa0a8` at 2 px, with a top-left highlight `#c9ced6` over 90° of arc.
  - **Hub (all colours):** a solid `WELL` disc with a *continuous* 2-px `#5c626b` rim. Show the 3 spokes as
    short radial ticks (2×4 px, `S3`) *inside* the hub, never as gaps in the rim.
  - Result: the black spool is a textured disc and the empty slot is the only hollow ring.
  - Re-capture `r3-02`, `r3-10`, `r3-19`, `r3-31`.

**N-P1-2 · Live progress is set in the disabled colour** (`r3-54` "Starting… / Heating bed 41° → 60°", `r3-21`
"Loading slot 2… / heats the nozzle; a minute or two", `r3-53` "Reading file…").
- **What's wrong:**
  - All three use the `dim` kind, with `TXOFF #5c626b` on `DIM #15171b` at **2.92:1**.
  - SPEC §1.1 itself says `TXOFF` is "not for information", and this is the only feedback during the longest
    wait in the app.
  - At an angle it vanishes.
  - "Busy" and "unavailable" are different states and currently look identical (compare `r3-40` "Printer busy").
- **Fix:** a `busy` button kind.
  - Fill `S #1c1f24` (not `DIM`), label `TX` `BODY_S`, and the live sub-label `TX2` `CAPTION` (8.85:1).
  - No icon.
  - Plus a 4-px `TX3` progress underline in the hold-underline position (y h−10, x 16→w−16) that tracks the
    real ratio when known (bed 41→60 = 0 %→100 %). Motion can make it indeterminate.
  - Keep `dim` strictly for "can't act now".
  - Re-capture `r3-21`, `r3-53`, `r3-54`.

**N-P1-3 · Mismatch severity mixes red and amber on one row** (`r3-14`, `r3-15`).
- **What's wrong:**
  - The row has a 3-px `BAD` outline and a `BAD` note ("Slot 1 has PETG, this file wants ABS…"), yet its own
    detail "PETG loaded" is `WARN`, and the action is the allowed "Start anyway".
  - Red means "blocked/error" everywhere else (No slot in `r3-13`, Stop, error card).
  - A mismatch the owner may deliberately override is an *attention* state.
- **Fix:** two severities.
  - **Blocking** (no slot, empty, missing) stays as is: `BAD` outline, `BAD` note, dim primary, as in `r3-13`.
  - **Override-able** (mismatch, shared slot): a 3-px **`WARN #ffc35a`** outline, the note in `LABEL WARN`, and
    the detail `WARN`.
  - Files chips follow the same split: "No ABS loaded" keeps `BAD_S`/`BAD`. Mismatch/shared chips use `S`
    fill + a hollow `WARN` dot + `WARN` text, so no new token is needed.
  - Re-capture `r3-14`, `r3-15`, `r3-04` tile 4.

**N-P1-4 · A problem chip truncates its own message** (`r3-04`, `r3-06`, `r3-08`, `r3-52` tile "Four-colour PLA
housing": "○ Colours share …").
- **What's wrong:**
  - `main.py:1667` rewrites "2 colours share slot 3" to "Colours share slot 3", which then exceeds the 184 cap
    and ellipsizes.
  - The only problem text in the grid loses its meaning ("share" what?).
- **Fix:**
  - Problem-chip copy must fit unclipped. Budget ≤ 160 px CAPTION after the dot.
  - Use **"Shared slot 3"** (≈ 112 px) and "Slot 2 isn't PETG" (≈ 150 px).
  - Add both to the chip regression strings, with an assert in the runner that a problem chip never takes the
    DOTS path.

**N-P1-5 · The hotend glyph reads as a power plug** (top bar of every screen, `crops/topbar.png`; most obvious in
`r3-48`, where the readings sit above the "unplugged" mark).
- **What's wrong:** the shape is a circle with two prongs and a stem, the international plug pictogram. A nozzle
  reading next to an "unplug" glyph tells the owner something about power.
- **Fix:** redraw the 24-px hotend on the Lucide grid, 2-px stroke, round joins:
  - a heater block, a rectangle 14×8 r2 at y 6–14;
  - two 1-px-gap fin lines above it (y 3, x 8–16);
  - a nozzle cone under it, a trapezoid 8 px → 2 px wide from y 14 to y 20 ending in a point;
  - no circle and no side prongs.
- The silhouette must taper *down* to a tip. That's the one feature that says "nozzle" at 24 px.
- Re-render `IC_S`/`IC_L` and re-capture `r3-02` and `r3-48`.

**N-P1-6 · The stock-screen action has two names.**
- **Where:** Settings says "Stock screen" with the note "…into the Anycubic interface" (`r3-27`). Printer stopped
  (`r3-46`) and Offline after 45 s (`r3-49`) say "Anycubic screen".
- **What's wrong:** it is the same command with the same hold. One product says one thing.
- **Fix:** "Stock screen" / "Hold · restarts" everywhere (`main.py:2372`, `2396`; it fits 256 and 384). Keep
  the Settings note as the one place that explains it.

**N-P1-7 · Start still has a dead band with 1–2 filaments** (`r3-10`, `r3-13`, `r3-14`, `r3-40`, `r3-53`; T1 is
only partly fixed).
- **What's wrong:**
  - The head ends at y 232 (thumbnail) and y 153 (text), and the row starts at y 312.
  - That leaves a 664×80 empty band plus a 392×80 void under the meta: 25 % of the content area is empty on the
    second most-visited screen, in its most common configuration.
  - With 3–4 tools (`r3-55`), the opposite problem: the head-to-rows gap is 8 px (a sibling gutter), not the
    16-px group gap.
- **Fix:**
  - **1–2 tools:** thumbnail **256×224** (y 72–296), rows at y 312 (a 16 gap).
  - Turn the head column's meta into a **stat trio** at y 176: three 120-wide columns, each with the value in
    `BODY_S TX` (`1h 05m`, `27 g`, `119`) over a `CAPTION TX3` label (`Time`, `Filament`, `Layers`). Keep the
    note/problem text at y 120.
  - **3–4 tools:** thumbnail **256×152** (y 72–224), rows at y 240 (a 16 gap).
  - Both are new baked sizes in `thumbs.py`; no runtime scaling.

### P2 (system)

| # | Files | What's wrong | Fix |
|---|---|---|---|
| S-1 | `r3-04`/`r3-06` tiles, `r3-17` hint, `r3-26` card | The two-line balance rule was applied to the Start title only. Orphans remain: "PETG fixture for ten / hours", "…send it to the / printer.", "…moving the / axes." | Apply the balance rule (break nearest the middle when line 2 < 40 % of line 1) to every `wrap()` with ≤ 3 lines: Files titles, empty hints, card bodies. |
| S-2 | `r3-30` "Leveling", `r3-04` "Colours share", `r3-19` "Grey" with a 12-h clock | The UI copy mixes US and UK spelling. | Pick one locale. With the 12-h clock, US: "colors", "Gray", "Leveling". Filament names stay as the data gives them. |
| S-3 | rail Filament, Settings ACE card (`crops/rail-filament.png`) | The custom spool silhouette (ring + 3 spokes) reads as a steering wheel at 28/24 px. | Use the same hub language as the bitmap spool: an outer ring + an inner ring (r 4) + 3 short ticks between them; or a side-view spool (two flanges + core). |
| S-4 | `r3-07` tile 4, `crops/four-dots.png` | The overlapping 4-dot group has no separation, so grey and blue merge, and the black dot reads hollow (as in N-P1-1). | Give each dot after the first a 1.5-px `S` ring (the chip fill) so they read as stacked coins; give the black dot the `#9aa0a8` rim on a `#1a1b1e` fill. |
| S-5 | `r3-24` jog | "-10" / "-1" use a hyphen-minus, while Temperature uses a true minus. | U+2212 `−10`, `−1`. |
| S-6 | `r3-22` | The dryer flame is coloured `WARN`. SPEC §1.2 allows only the Light sun to be coloured, and amber means "attention". | Flame `TX` when drying, `TX3` when off; the text carries the state. |
| S-7 | `r3-34` | The two-line banner is 68 tall at y 8 and hangs to y 76, 2 px above the PRINTING overline, so it crowds the body. The copy is also long. | Banners are one line (48 tall). Rewrite: "Loaded into the toolhead. Printing continues." The rule: ≤ 44 characters at `LABEL` in a 460-px banner. |
| S-8 | `r3-35`, `r3-36` | With the neutral accent, the "Feeding" outline (`SILVER`) and the selection outline (`TX`) differ by 1.58:1, so the active slot looks merely "selected". | When the accent falls back to `SILVER`, add a 10-px `SILVER` dot before "Feeding" (the same dot as the top-bar status) so the active state has a second cue. |

---

## 3. Per-screen findings (P2 unless marked)

### Home (`r3-02`, `r3-09`, `r3-18`, `r3-35`, `r3-51`, `r3-54`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| H-1 (P1) | `r3-02`, `r3-35` | Black spool = the empty-slot look. | **N-P1-1** |
| H-2 (P1) | `r3-54` | Live step in `TXOFF`. | **N-P1-2** |
| H-3 | `r3-18` | The empty-state hint differs from Files empty: "Send one from OrcaSlicer or Anycubic Slicer Next." vs "Slice in OrcaSlicer or Anycubic Slicer Next and send it to the printer." | One string on both: "Slice in OrcaSlicer or Anycubic Slicer Next / and send it to the printer." (hand break). |
| H-4 | `r3-18` | The only action ("Files") is `n`. Every other screen with an action has a primary, and the error-card OK was promoted by the same logic (X4). | Files = `pri` 360×72 when there are no files. |
| H-5 | `r3-54` | "Heating bed 41° → 60°" here vs "The bed: 41° → 60°" on Print (`r3-29`): two phrasings of one fact. | Both: `Heating bed · 41° → 60°`. |

### Files (`r3-03`–`r3-08`, `r3-17`, `r3-52`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| F-1 (P1) | tile 4 | Truncated problem chip. | **N-P1-4** |
| F-2 | `r3-04` tile 5, `r3-06` tile 1 | The no-thumbnail glyph is a **folder**, which inside a file tile says "this is a folder". | Lucide `image-off` (or `box`) 28 `TXOFF`. |
| F-3 | "Anycubic Paper Thread R … Ring V25" | The middle ellipsis cuts mid-word ("R …"). | Drop whole words from the middle: `Thread Reel … Ring V25`. Cut inside a word only if it keeps ≥ 4 characters. |
| F-4 | `r3-52` | CJK line-2 glyphs sit 2 px lower than Latin line 2 in the neighbouring tile (ink 441–457 vs 439–456): the Noto line box differs. | Force the CJK fallback to Inter's `lh()` (line_space so line 2 lands on the same y) and verify baselines match ±1. |
| F-5 | all Files frames | The sort pill always wears the 3-px "choice" outline. Alone, it reads as a keyboard focus ring, not a choice. | Plain `S` pill (it's a button that cycles). Show the choice outline only inside a sort menu, if one is added. |
| F-6 | `r3-10`, `r3-42` | Dark plates still read murky (the gamma lift is too gentle). | γ 0.7, and clamp object pixels to a min luma of 0.18 before flattening. |
| F-7 | `r3-17` | With 0 files the sort pill stays live and outlined, sorting nothing. | Sort = `dim` with no sub when the list is empty. |

### Start (`r3-10`–`r3-16`, `r3-40`, `r3-53`, `r3-55`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| T-1 (P1) | `r3-10` etc. | Dead band / 8-px head gap. | **N-P1-7** |
| T-2 (P1) | `r3-14`, `r3-15` | Red + amber on one row. | **N-P1-3** |
| T-3 | `r3-14` | "Slot 1 has PETG, this file wants ABS. Tap the row to change." is a comma splice, and "to change" is vague. | "Slot 1 has PETG; this file needs ABS. Tap the row to pick another slot." |
| T-4 | `r3-40` | "Printer busy" while the file being printed is *this* file, yet Delete stays live. | When `start_file == print_stats.filename`: Delete `dim` + sub `in use`. |
| T-5 | `r3-53` | "Reading the file…" (meta) and "Reading file…" (button) duplicate each other. | Button = `Start print` busy (N-P1-2) with sub `reading the file`; drop the meta line or keep it, not both. |
| T-6 | `r3-16` | "That file is gone" has two identical exits (the `‹ Files` pill and the full-width "Back to files" `n`) and no primary. | "Back to files" = `pri` 664×72 (the one forward action). |

### Filament (`r3-19`–`r3-22`, `r3-36`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| L-1 (P1) | tile 2 | Black spool. | **N-P1-1** |
| L-2 (P1) | `r3-21` | Busy label in `TXOFF`. | **N-P1-2** |
| L-3 | `r3-21` | While loading, tile 2 still says "Ready" and the detail says "ready to load". | Tile status `Loading…` (`LABEL TX`), and detail `Heating the nozzle · 140° → 220°` (live), then `Feeding…`. |
| L-4 | `r3-19`, `r3-22` | The dryer status isn't on the content edge, and it moves with state: ink 572–676 when off, 532–762 when drying. | Right-align icon + text to x 784 (measure the text, place the icon 8 px left of it). |
| L-5 | `r3-19` | There's no primary. Load is the screen's job but is styled `n`. | Load = `pri` (216×72) when the selected slot can load; `dim` + reason otherwise. |
| L-6 | `r3-22` | Flame in `WARN`. | S-6. |

### Controls (`r3-23`–`r3-26`, `r3-37`, `r3-38`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| C-1 | `r3-23` | "Off" appears three times per heater: the state caption, the target and the preset, so 6× on screen. | State caption: `Heater off` (`TX3`) when off. While heating: `Heating · 2 min` / `Holding` / `Cooling`. |
| C-2 | `r3-26` | The error card says "Open Controls, then tap Home all…" while the user is on Controls → Move. | Context-aware body: on Controls, "Tap Home all, then try the move again." Elsewhere, the current string. |
| C-3 | `r3-24` | Hyphen-minus. | S-5. |

### Settings (`r3-27`, `r3-39`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| G-1 (P1) | `r3-27` vs `r3-46`/`r3-49` | Stock / Anycubic screen naming. | **N-P1-6** |
| G-2 | `r3-27` | The round-1 G2 fix moved the void, not removed it: 112 px empty between the cards (ends y 232) and the note (y 352). | Add a third info row at y 240 (2×76): `Storage · 12.4 GB free` and `Screen · dims after 3 min`, or the Rinkhals/app version split. Information people actually ask for, not filler. |

### Print, Paused, Tune (`r3-29`–`r3-34`, `r3-41`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| P-1 (P0) | `r3-29` | Degree sign. | **N-P0-1** |
| P-2 (P1) | `r3-31`, `r3-41` | Black spool in FILAMENT and in the Filament button. | **N-P1-1** |
| P-3 | `r3-29` | "The bed: 41° → 60°" | `Heating bed · 41° → 60°` (H-5). |
| P-4 | `r3-41` | Paused for runout on slot 2, but the FILAMENT block still shows a healthy "Black PLA / Slot 2". | When paused for runout: the spool becomes the 3-px hollow `WARN` ring, the caption `Slot 2 · ran out` in `WARN`. |
| P-5 | `r3-34` | Two-line banner crowding. | S-7. |

Tune (`r3-32`) is clean: the outline selection, `s2` values, full-width Close and frozen background are all right.

### Done, Stopped (`r3-42`–`r3-44`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| D-1 | `r3-44` | "30m / Printed · stopped at 52%". "Printed" capitalised as a sentence doesn't continue the hero the way Print's "left · done 5:31 PM" does. | `printed · stopped at 52%` (lowercase continuation, same pattern as Print). |
| D-2 | `r3-42`, `r3-43`, `r3-44` | The bed line (ink 306–326) sits on no line: the thumbnail ends at 303, and a 66-px void is left above the actions. | Put the bed row so its text bottom lands on y 303 (row top y 284, `BODY_S` centred on 294), aligned with the thumbnail bottom. The column then reads hero / sub / bed, closing on the image's edge. |

### Error screens, dialogs, banners (`r3-25`, `r3-26`, `r3-28`, `r3-45`, `r3-46`, `r3-50`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| X-1 | `r3-26` | Context-blind copy + orphan. | C-2, S-1. |
| X-2 | `r3-45`, `r3-46` | A 100–120-px void between the info card and the actions. DESIGN.md asks for a QR to the log. | 96-px QR (log URL) right-aligned in the card (x 672–768, card padding 16), with the raw text column narrowed to 624. This fills the card height and the void. |
| X-3 | `r3-50` | The fallback uses a third layout: no top-bar overline, the mark at the left, and the log path wrapping mid-token ("capture_ / fallback)"). | The same frame as §4.10: overline `SCREEN ERROR` `LABEL WARN` in the top bar, HEADLINE at y 72, an outline info card with "The printer is fine." `BODY TX2`, and the log path `CAPTION TX3` on its own line, start-ellipsized (`…/design/app.log`), never wrapped. Actions unchanged. |

### Boot and offline (`r3-01`, `r3-47`, `r3-48`, `r3-49`)
| # | File | What's wrong | Fix |
|---|---|---|---|
| B-1 | `r3-48`, `r3-49` | `reconnecting` (ink 569–694) overflows the 112-px clock column (right edge 656) into the Light-pill slot. | Right-align it to x 656 like the clock (it then starts at ~531, clear of the bed reading at 520). |
| B-2 | `r3-49` | "Anycubic screen" | N-P1-6. |

Boot (`r3-01`/`r3-47`) is right: a calm, centred block with the shaded silver spool. It is the best light-spool
rendering in the app.

---

## 4. Re-capture list for sign-off

After the P0 and P1 fixes, re-capture these frames. I will sign off from them plus a glance at the rest:
`r3-02`, `r3-04`, `r3-10`, `r3-14`, `r3-15`, `r3-19`, `r3-21`, `r3-27`, `r3-29`, `r3-31`, `r3-46`, `r3-48`,
`r3-49`, `r3-53`, `r3-54`, `r3-55`.

Add 3 fixture states:
- Start with 1 tool, showing the stat trio;
- Paused for runout, showing the FILAMENT block warning;
- a mismatch problem chip in `WARN`.

## 5. What's now genuinely at the bar (keep it)

- **Print/Paused/Done composition.** HERO digits with small units on one baseline, the neutral overline, the
  FILAMENT block on the overline row, the visible track and the 4-px marker. This is the Bambu-class screen.
- **The selection grammar.** `S3` for navigation, a 3-px outline for choice, the hold underline for
  confirmation. It's consistent in all 55 frames.
- **Error handling.** A mapped plain headline, an outline info card, the raw text capped at 3 lines, and the
  stale card gone. It's calm and trustworthy.
- **Light-colour spools.** The rings, flange highlight and hub are a real material object now (`crops/fil-tiles.png`).
- **Disabled states that explain themselves** ("after the print", "slot is empty", "Presets unlock after the
  print"), and the Controls segmented track and TARGET treatment.
- **The capture discipline.** 55 distinct, verified panel frames make this review trustworthy.
