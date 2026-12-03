# Senior design review, round 3 (sign-off gate): Kobra S1 screen, prototype r4

Reviewer: independent senior product/visual designer (report only). Date: 2026-12-02.

Inputs:
- `PRODUCT-BAR.md`, `design/SPEC.md`, `design/AUDIT.md`, `design/REPORT.md`, the round-1 and round-2 reviews.
- All 64 `after-proto/r4-*` panel frames, viewed at 1:1. I compared them with r3 and `before/` where it helped.
- For context only: `design3d/` (FILAMENT-LAYOUT.md and `filament_mock/host/*`).

Zoomed crops (nearest, 2–6×) are in `review/design-r3/crops/`. The scripts are `crops.py`, `px.py` (pixel
sampler) and `extent.py` (ink extents and gaps), all run in WSL. Every number below was measured on the PNGs.

## 1. Verdict: **CLOSE (not yet)**. Sign-off needs 1 P0 + 2 P1, then re-capture ~10 frames

This round is a big step. All 7 round-2 P1s landed, and most of them cleanly. Print, Paused and Done are now
at the Bambu-class bar. The busy-state grammar works, the severity split (red blocks, amber can be overridden)
reads correctly everywhere, and the black spool is now a real object at 40–88 px.

I can't sign off yet, for three reasons:

1. **P0 (regression):** the offline top bar reads **"41°reconnecting"** with no gap (`r4-48`, `r4-49`). The
   round-2 B-1 fix moved the word into the bed reading. It looks broken on a screen every owner sees at
   boot and after Wi-Fi drops.
2. **P1:** the **black filament dot in Files chips is still a hollow ring**, and a hollow ring is the
   *problem* dot. The fill `#1a1b1e` sits on the chip's `S #1c1f24` at 1.02:1. This is my round-2 spec
   (S-4) failing, not an implementation miss.
3. **P1:** `accent()` doesn't clamp **yellow/orange** away from `WARN`. A yellow spool that is feeding gets
   an amber outline and amber "Feeding", which looks the same as an overridable mismatch. It's visible in the
   ACE mock (`06-printing.png`) and will happen on Home and Print too.

All three are local fixes. After those plus a re-capture of the frames in §5, I expect to sign off with nits.
The P2s are short and can land in the same Codex round.

Ranks: **P0** = looks broken or misleads · **P1** = breaks the system or is clearly below the bar · **P2** = polish.

---

## 2. Round-2 findings: status on the r4 panel

### N-P0 / N-P1

| # | Finding | Status | Evidence |
|---|---|---|---|
| N-P0-1 | Heating degree sign looks broken | **Fixed** | `r4-29`. The ° is superscript at cap height in HERO and reads as "60°" (`crops/heat-hero.png`). |
| N-P1-1 | Black spool reads as empty / spinner hub | **Partly fixed** | Spool bitmaps are fixed at every size: rings, solid hub with ticks and a silver flange (`r4-19`, `r4-11`, `r4-31`, `r4-02`; `crops/spool-*.png`). **Not fixed in the Files chip dot** (`r4-04`, `r4-06`, `r4-07`, `r4-52`, `r4-58`; `crops/files-dots.png`) → new **P1-1**. |
| N-P1-2 | Live progress in the disabled colour | **Fixed** | `r4-21`, `r4-53`, `r4-54`, `r4-59`, `r4-61`. The `S` fill has a `TX` label, a `TX2` sub-label and a live underline (50 % in `r4-59`). One follow-up, the bar is full during feeding → P2-4. |
| N-P1-3 | Red and amber mixed on one row | **Fixed** | `r4-14`/`r4-15` are amber throughout; `r4-13` is red throughout. The chips split the same way (`r4-04` "No ABS loaded" red vs "Shared slot 3" amber; `r4-58`). |
| N-P1-4 | Problem chip truncates itself | **Fixed** | "Shared slot 3" (`r4-04`), "Slot 2 isn't PETG" (`r4-58`), both unclipped. |
| N-P1-5 | Hotend glyph reads as a plug | **Fixed** | `r4-02` top bar. It has a heater block, fins and a tapered tip (`crops/topbar-glyphs.png`) and reads as a nozzle. |
| N-P1-6 | Stock screen / Anycubic screen naming | **Fixed** | `r4-27`, `r4-46` and `r4-49` all say "Stock screen / Hold · restarts". |
| N-P1-7 | Start dead band | **Fixed** (1–2 tools), **partly** (3–4) | `r4-10`/`r4-56` use a 256×224 thumbnail with the stat trio. `r4-55` uses a 152-px thumbnail with a 16-px gap, but the trio becomes a one-line meta string → P2-5. |

### Round-2 P2s

| # | Status | Evidence / note |
|---|---|---|
| S-1 balance | **Partly fixed** | The Latin titles are balanced. The mismatch note still breaks mid-sentence ("…ABS. Tap the / row…", `r4-14`) → P2-6. The CJK tile leaves an orphan ("…加强 / 版 V25", `r4-04` tile 6) → P2-6. |
| S-2 US English | Fixed | "Four-color", "Gray", "Leveling" (`r4-04`, `r4-19`, `r4-30`). |
| S-3 rail spool glyph | Fixed (acceptable) | `crops/rail-filament.png` |
| S-4 dot separation | Partly fixed | The coin separators work (`r4-07`), but the black dot reads hollow → **P1-1**. |
| S-5 true minus | Fixed | `r4-24` |
| S-6 neutral flame | Fixed | `r4-22` |
| S-7 one-line banner | Fixed | `r4-34`: 48 px tall, with 16 px to the Menu pill and to the Light pill. |
| S-8 Feeding dot | Fixed | `r4-35`, `r4-36` |
| H-3, H-4, H-5 | Fixed | `r4-18` (shared hint, Files primary), `r4-29`/`r4-54` (one heat-up phrasing). |
| F-2, F-3, F-5, F-7 | Fixed | `r4-04` image-off glyph, "Thread … Ring V25", plain sort; `r4-17` dimmed sort. |
| F-4 CJK baseline | Fixed (visual) | `r4-04` tile 6 vs tile 5 |
| F-6 dark plates | Fixed (acceptable) | `r4-10`, `r4-42`: dark grey on `WELL`, legible at 1:1 (`crops/thumb-start.png`). |
| T-3, T-4, T-5, T-6 | Fixed | `r4-14` copy, `r4-40` "Delete / in use", `r4-53` single message, `r4-16` primary "Back to files". |
| L-3, L-4, L-5 | Fixed | `r4-21` "Loading…" + nozzle temps; `r4-22` dryer right edge at 784; `r4-19` Load primary. |
| C-1, C-2 | Fixed | `r4-23` "Heater off", `r4-62` "Heating · 2 min", `r4-37` "Holding"; `r4-26` "Tap Home all, then try the move again." |
| G-2 | Fixed | `r4-27` Storage and Screen cards. |
| P-4 | Fixed | `r4-57` amber hollow ring + "Slot 2 · ran out". Follow-up on the action button → P2-8. |
| D-1, D-2 | Fixed | `r4-44` "printed · stopped at 52%"; `r4-42` bed line ink ends at y 303 with the thumbnail. |
| X-2, X-3 | Fixed | `r4-45`/`r4-46` QR inside the card; `r4-50` uses the error frame and a short log path. |
| B-1 reconnecting overflow | **Regressed** | → **P0-1** |

---

## 3. New findings

### P0

**P0-1 · The offline top bar collides: "41°reconnecting"** (`r4-48`, `r4-49`; `crops/offline-topbar.png`).
- **Measured:** the right cluster's ink runs from x 499 to 654 with no gap of 6 px or more anywhere. The bed
  reading "41°" and "reconnecting" touch.
- **Why:** "reconnecting" in `CAPTION` is about 127 px wide, but the clock column is 112 px (544..656).
  Right-aligning it to 656 (the B-1 fix) pushed its left edge into the bed slot (444..520 + °).
- **Fix:** use the error-screen grammar.
  - Put the state in the **left** status slot as an overline: `OFFLINE`, `LABEL` with +1 tracking, `TX3`,
    x 16, baseline y 40. That's the same position and style as `PRINT FAILED` and `SCREEN ERROR` (`r4-45`,
    `r4-50`).
  - Leave the clock column empty, or keep the stale clock in `TX3`.
  - Keep the stale nozzle and bed readings in `TX3` as they are now.
  - Add a runner assert: every top-bar item has ≥ 16 px of ink gap to its neighbour, in every fixture.
  - Re-capture `r4-48` and `r4-49`.

### P1

**P1-1 · The black filament dot reads as a hollow "problem" dot** (`r4-04`/`r4-08`/`r4-52`/`r4-58` tile 1 chip:
dot at x 145–158, y 211–225; `r4-06` tile 2; `r4-07` tile 4 four-dot group; `crops/files-dots.png`).
- **Measured:** dot fill `#1a1b1e` on chip `S #1c1f24` (1.02:1). Only the 1.5-px `#949aa2` rim shows. The
  chip grammar uses a hollow ring for *problems* (red "No ABS loaded", amber "Shared slot 3"), so "○● PLA"
  reads as "one material missing" on the owner's most common file.
- **Fix (two parts, both needed):**
  - (a) **Problem chips lose the hollow dot.** Lead with a 16-px Lucide glyph instead: `circle-alert` in
    `BAD` for blocking, `triangle-alert` in `WARN` for overridable. Use the same 8-px gap to the text. A ring
    then never means "problem".
  - (b) **Dark-filament dot (lightness < 30 %):**
    - fill `#000000` (darker than the chip, so it reads as filled, not as a hole);
    - a 1.5-px `DARK_RIM #9aa0a8` rim;
    - a 1-px `#5c626b` inner ring at r − 3.5 (one winding), the same cue as the spool bitmap.
  - Update SPEC §1.1, where `DARK_BODY` is documented as the dot fill.
  - Re-capture `r4-04`, `r4-07` and `r4-58`.

**P1-2 · A yellow or orange filament accent looks the same as `WARN`** (`design/app/main.py:223`;
`design3d/filament_mock/host/06-printing.png`, slot 2 row x 488–784, y 144–208: "Feeding" text `#f4cc2d` and a
yellow 3-px outline).
- **What's wrong:**
  - `accent()` sends red (h ≤ 15 or h ≥ 335), green (90–160), near-black and near-white to `SILVER`, but not
    the amber band.
  - A yellow, gold or orange spool therefore gets an accent within about 10° of `WARN #ffc35a` (and close to
    `LIGHT`). The "Feeding" outline on Home and Print, and the active-slot ring, then look exactly like an
    overridable mismatch (`r4-14`).
  - Amber must mean "attention" only.
- **Fix:**
  - Add `25 <= h <= 65` to the `SILVER` fallback in `accent()`. SPEC §1.1 already says "filament accents are
    clamped away from reserved hues", and amber is one of them.
  - The *spool bitmap* keeps its true colour, because that's data. Only the accent (outline, status word,
    progress) falls back.
  - Add a fixture with a yellow spool feeding (Home chip, Print FILAMENT block, Filament tile) and capture
    it as `r4-65`.

### P2

| # | Frames · pixel area | What's wrong | Fix |
|---|---|---|---|
| P2-1 | `r4-29`/`30`/`31`/`41` overline row y 74–91; `crops/overlines.png` | The filename sits in a fixed column at x 129, so the overline-to-name gap is 26 (HEATING), **13** (STARTING), 19 (PRINTING) and 35 (PAUSED). Done and Stopped flow at 14. That's two rules, and neither is on the grid. | Print family: a fixed column at **x 132** (STARTING ink ends at 115 + a 16 gap), so it never jumps between states. Done family: flowing, with a **16** gap (not 14). |
| P2-2 | Copy in `r4-28`, `r4-45`, `r4-46`, `r4-48`, `r4-58` ("didn't", "printer's", "isn't") | ASCII `'` in UI copy. At HEADLINE 32 the straight tick is obvious and cheap-looking. | Use U+2019 `’` in every UI string (`main.py` 515, 516, 1760, 1879, the offline sentence, etc.). Filenames are left as given. Add a runner assert that no ASCII `'` appears in rendered non-filename labels. |
| P2-3 | `r4-21`, `r4-59`, `r4-60` busy face x 120–560 (text starts at x 215); `r4-54`/`r4-61` x 424–784 (text at x 500) | A busy face has no icon, but its lines stay left-aligned in a centred block. Because the two lines differ in length, the block looks shifted right, as if an icon were missing (`crops/busy-face.png`). | When a button has no icon, centre each line (`align='center'`) on the button's centre x. This applies to the `busy` kind and to any icon-less face. |
| P2-4 | `r4-60` underline full (x 136–544) while the detail says "Feeding…" | The progress bar shows 100 % while the task still runs. | Map heat-up to 0–50 % and feeding to 50–100 % (elapsed ÷ the expected ACE feed time). Cap at 95 % until the load completes, then hide the bar. |
| P2-5 | `r4-55` meta y 179–195: "12h 05m · 27 g · 119 layers" | With 3–4 tools, the stat trio reverts to a one-line string. That's two treatments of the same data on one screen type. | Always use the trio. With the 152-px thumbnail, put the label baselines on **y 220** (flush with the thumbnail bottom, the Done D-2 principle). A 2-line title still fits: title 72–130, hint 136–158, trio 168–222. |
| P2-6 | `r4-14` note: line 1 ink runs to x **780** and breaks "…ABS. Tap the / row…"; `r4-04` tile 6 "…加强 / 版 V25" | Mid-sentence breaks and orphans. `r4-13` already breaks one sentence per line, so the two problem notes disagree. | Problem and status notes: one sentence per line, hand-broken: "Slot 1 has PETG; this file needs ABS." / "Tap the row to pick another slot." CJK: run the balance rule by character count ("打印机外壳连接 / 支架加强版 V25"). |
| P2-7 | `r4-54`, `r4-61` Home while starting | "Starting" appears 3 times: the top-bar status, the card overline and the busy button "Starting…". This is round-1 H3 again, moved onto the button. | Busy button label = the live step: "Heating bed" (`BODY_S TX`), sub "41° → 60°" (`TX2`). For later steps: "Leveling", "Loading filament". The status and the overline keep "Starting". |
| P2-8 | `r4-57` Filament action x 264–440 | When paused for runout, the action still says "Slot 2 · Black", while the FILAMENT block above says "Slot 2 · ran out". | The sub-label reads "Slot 2 · ran out" in `WARN`. This is the action the owner needs next. |
| P2-9 | `r4-40` primary x 120–560 | The disabled primary is renamed "Printer busy" and loses its play icon. Everywhere else a disabled control keeps its name and icon and explains why in the sub-label ("Start print / pick a slot above" `r4-13`, "Stock screen / after the print" `r4-39`). | "Start print" plus the play icon in `TXOFF`, sub "after the current print". |
| P2-10 | `r4-63` Home chip x 608–784, y 320–388 | The idle loaded slot replaces the colour with "Loaded", so the chip no longer says *which* PLA. On a black spool, the colour name is the main cue. | Sub-label "● Black": the 10-px `SILVER` dot (the Feeding grammar without the outline). It stays within the 92-px budget. |
| P2-11 | `SPEC.md:85` vs §4 redlines | The type table assigns `HEADLINE` 32 to empty states. The redlines (and the panel: `r4-16`, `r4-17`, `r4-38`) use `TITLE` 24. | Fix the table: empty states use `TITLE`. The panel is right; the doc is wrong. |

Checked and clean, with no finding:
- **Spacing:** M 16, G 8, ACT_Y 392 and the 16-px group gaps hold on every frame I measured.
- **Radii:** concentric throughout.
- **Icons:** one Lucide family at 24/28/48 with consistent strokes. The hotend and image-off glyphs are fixed.
- **Numerals:** fixed-width slots in the top bar and Controls. Small units on HERO.
- **Contrast on RGB666:** all surface tokens stay distinct after 6-bit truncation (`BG` 0,0,0 · `WELL` 4,4,5
  · `DIM` 5,5,6 · `S` 7,7,9 · `S2` 10,11,13). The Home hero's non-black area is bounded at x 112–415 on a true
  `#000` field, with no frame edge. The live text (`TX`/`TX2`) is ≥ 8.9:1.
- **Dialogs:** a uniform scrim (`#ffffff` → `#323232` under it, at 204 opacity), and frozen backgrounds
  (`r4-11`, `r4-26`, `r4-28`, `r4-32`).
- **Pressed and hold states:** `r4-09`, `r4-12`, `r4-15`, `r4-33`.
- **First frame and wake:** `r4-01` and `r4-47` match; `r4-51` = `r4-02`.
- **Thumbnails:** sharp at 1:1, cropped to the object. The no-thumbnail glyph is correct.
- **Edge cases:**
  - long names keep the suffix and break on whole words;
  - 4 tools (`r4-55`), 1 tool (`r4-56`), CJK (`r4-52`) and the empty states all render cleanly.

---

## 4. 3D hero and ACE work (context only; it isn't integrated, so it doesn't count toward this verdict)

The ACE Filament mock (`design3d/filament_mock/host/01-owner.png`, `06-printing.png`) **belongs to the same
product**. It uses the same rail, top bar, action row, `S` rows with `R_CARD`, the 3-px selection ring, the
shaded spool bitmaps and the same copy grammar. The layout in FILAMENT-LAYOUT.md is sound. Fix these before it
is integrated:

1. **The backdrop isn't pure black** (`06-printing.png`: `#08090d` at x 105 vs `#000000` at x 103; the box is
   about x 104–472). On the 6-bit glass that's (2,2,3) against (0,0,0), a visible rectangle in a dark room. It
   breaks SPEC §1.4 "pure black, no frame".
   - Fix: at bake time, clamp luma below 4/255 to 0, and alpha-fade the outer 24 px of the floor pool.
2. **Its material and contrast don't match the Home printer.**
   - The ACE lid is milky and low-contrast.
   - The spools are flat colour blocks with no visible winding or sheen. The owner's image bar names
     "visibly wound filament strands with sheen".
   - The Home printer is crisp and high-contrast.
   - Fix: one lighting rig and one tone curve for both renders, with the Home printer's as the reference.
   - Apply an ordered dither at bake time, before the RGB666 quantisation, for the lid and floor gradients.
3. **Yellow accent = WARN** (P1-2 above).
4. **Copy:** the mock says "Slot 2 · feeding" where r4 says "Feeding" (`r4-36`). Use "Feeding".
5. The r4 Home static hero (`r4-02`) and `design3d/evidence/v2_*` still show the ACE **on top of** the printer.
   The owner's scope says the printer alone. That belongs to the 3D track, but it has to land before Home can
   be signed off as a whole.

---

## 5. Re-capture list for sign-off

- After P0-1 and P1-1: `r4-48`, `r4-49`, `r4-04`, `r4-07`, `r4-58`.
- After P1-2: a new `r4-65`, yellow spool feeding (Home `r4-35` layout, Print `r4-31` layout, Filament `r4-36`
  layout).
- After the P2s: `r4-14`, `r4-29`, `r4-30`, `r4-40`, `r4-54`, `r4-55`, `r4-57`, `r4-60`, `r4-63`.

If those come back as specified, I'll sign off without another full 64-frame pass.

---

## 6. What would make this feel more premium (cheapest first; all worth doing before launch)

1. **Typographic punctuation and one overline column** (P2-1, P2-2). Curly apostrophes and a single,
   on-grid gap rule. It's an hour of work, and it's the first thing a type-literate eye notices on the error
   and Print screens.
2. **Busy states that tell the truth:**
   - centred lines (P2-3);
   - a bar that only moves forward and never reads full before the work is done (P2-4);
   - the live step instead of a third "Starting" (P2-7).
   The longest waits in the product are where "premium" is won or lost.
3. **Skeleton instead of void on Start loading** (`r4-53`). Draw the stat trio as three 64×20 `S` bars and
   the filament rows as empty `S` rows at their final y. When data arrives it then *fills in* rather than
   popping into an empty 392×200 area. It's the same bitmap budget, with no new tokens.
4. **One lighting language for every rendered object.** The Home printer, the ACE and the spool bitmaps
   should use the same key-light direction, tone curve and pure-black floor (§4). This matters more to the
   "one product" feel than any remaining UI nit.
5. **Bake-time dither for all rendered imagery** (hero frames, ACE, thumbnails): an ordered 4×4 dither at the
   6-bit boundary. It costs nothing at runtime, and it stops the smooth lid, floor and plate gradients from
   banding on the RGB666 glass.
