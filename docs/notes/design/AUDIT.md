# Visual audit of the baseline app (v2, `scratch/perf/baseline/`)

Method: every screen and state captured on the real panel through the fake Moonraker harness
(`scratch/design/before/`, a* = browse screens, b* = start/print family, dialogs, errors, offline), read at 1:1
and zoomed 4×. Judged against DESIGN.md (text ≥ 18 px, buttons ≥ 64 px, one primary per screen,
filled = tappable) and PRODUCT-BAR.md ("premium", no truncation or layout jumps, a deliberate look for every
state).

Ranking: **P0** looks broken or misleads, **P1** clearly below the bar, **P2** polish. Each finding names the fix,
and the fix is in `SPEC.md` (token or component) and in the prototype (`scratch/design/app/`).

---

## 0. System-wide (fix once, every screen improves)

| # | Rank | Finding (where you see it) | Fix |
|---|---|---|---|
| 0.1 | P0 | **Top-bar readings truncate**: `Nozzle -10…` on Home (a01) when the reading is negative or 3 digits. Words + numbers don't fit the slot, and the cut hides the one number that matters. | Readings become icon + number blocks (nozzle/bed glyph 24 + `BODY_S` value in a fixed 48-px right-aligned label). 76 px per block covers `-10°` to `300°`. No words, so nothing truncates. |
| 0.2 | P1 | **Top bar competes with the screen title.** `Nozzle 23°  Bed 20°` is `BODY_S` white, same weight as the title `Files`, so the eye has two equal anchors. | Title = `TITLE` 24 Bold. Readings = `BODY_S` with `TX3` glyphs; the clock is `BODY` in `TX2`. Title is the only 24-px item in the row. |
| 0.3 | P1 | **Mixed icon family**: Material filled icons (home, folder, gear, trash, flame) next to outline glyphs (tune sliders, chevrons), at 5 sizes (24–34). Filled glyphs read heavier than Inter SemiBold. | One family: Lucide outline, pre-rendered pixel-fitted bitmaps at exactly 24 and 28 (+48 for empty/offline marks). Stroke matched to Inter (2 px at 24). `assets/README.md`. |
| 0.4 | P1 | **Rail sits on its own muddy panel** (`#0a0b0d` strip + `#1c1f24` selection) – two near-blacks that band against the pure-black content. | No rail panel. Items 88×72 at x 8 on pure black; selected = `S` fill + `TX`, others `TX3`. |
| 0.5 | P1 | **Non-concentric radii**: 14-px thumbnails inside 16-px tiles with 6–8 px padding; pills r14, buttons r16, chips r10. Corners look "almost aligned". | Radius scale 20 / 16 / 12 / 8, inner = outer − padding (§1 tokens). Thumbnails in tiles r8 at 8 px inset. |
| 0.6 | P1 | **Disabled = hairline outline** (Unload in a12, Load in a20). An outline means "selected" elsewhere, so a disabled button reads as chosen. | Disabled = `DIM` fill, `TXOFF` label, no outline, sub-label says why. |
| 0.7 | P1 | **Ad-hoc colours and sizes**: ~30 literal hex values, ~18 text font instances (sizes 18/19/20/22/24/26/28/30/34/40/44/52/56/60/64/96/120 across weights). | 8 type tokens, 20 colour tokens (`SPEC.md §1`). The prototype has no hex literals outside the token block. |
| 0.8 | P2 | **Overlines inconsistent**: some `ls=1` caps, some sentence case; status colours used for decoration. | Overlines = `LABEL` caps +1 tracking, `TX3` (or the status colour when it *is* the status). |

## 1. Home (a01, b01, b05, b06, b11, b18)

| # | Rank | Finding | Fix |
|---|---|---|---|
| 1.1 | P0 | **Thumbnails are tiny and soft**: the newest-file preview is a 128-px plate image scaled up into a 440×176 well, and the recent-file cards show 64-px objects in 200-px wells. The object fills ~15 % of its box. | Thumbnails from the largest embedded plate image (512²), cropped to the object, downscaled once to the exact slot size with an area filter, baked corners (§6). Home card 128×128 shows the object at ~110 px. |
| 1.2 | P1 | **No hierarchy between the three file cards**: newest file, two recents and "All files" are four similar grey boxes. The primary "Print" floats under a name that isn't the card. | Home = 3D hero left (the printer, 304×404, pure black) + one right column: last-print card (thumb + name 2 lines + meta), the one primary under it, slots 2×2. Recents move to Files, where they already are. |
| 1.3 | P1 | **Names truncate** (`Lid V29 LED TUNN…`) in the recents. | The card name gets `TITLE` 2–3 lines in 184 px; Files tiles get 2 lines. |
| 1.4 | P1 | **Empty slot shows `+`**, which reads as an "add" button (it isn't one). | Empty slot = hollow `TXOFF` ring + `Empty` in `TX3` + `Slot 4`. |
| 1.5 | P2 | Pressed primary (b01) darkens to a mid grey that looks disabled. | `PRI_P #c8cbd0`: pressed stays clearly "white button, pressed". |

## 2. Files (a08, a09, a09b, a10)

| # | Rank | Finding | Fix |
|---|---|---|---|
| 2.1 | P0 | **Loading placeholder flashes**: tiles without metadata show a disc icon plus `…` (a08 row 2), then jump to the real thumbnail and meta line. | Loading = plain `WELL` (no glyph, no `…`). The meta chip simply isn't there yet. Text positions never move when data lands. |
| 2.2 | P1 | **Tiny objects in big wells** (same cause as 1.1); dark filaments (Base plinth) nearly vanish on the grey well. | Crop + exact-size downscale; well `WELL #111316` (darker than the tile) so dark-grey renders keep their highlights. |
| 2.3 | P1 | **Names wrap into the meta line area**: a 2-line name pushes `PLA · 1h 05m` down, so rows of tiles don't align. | Meta moves into a chip overlaid on the thumbnail's bottom-left (colour dots + `PLA · 1h 05m`, or the problem in red). Name gets 2 fixed lines under the thumbnail. All tiles align. |
| 2.4 | P1 | **Pager buttons look disabled when they're not** (outline on `<` at page 1 = disabled, filled `>` = enabled) and the `1 / 8` count floats. | 56×48 buttons, disabled = `DIM` fill; `1 / 8` right-aligned next to them in `CAPTION TX2`; sort pill left with the file count. |
| 2.5 | P2 | File count `43 files` is `BODY TX2` at the same visual weight as the sort pill label. | `CAPTION TX3`. |

## 3. Start (a11, b02–b04)

| # | Rank | Finding | Fix |
|---|---|---|---|
| 3.1 | P1 | **Dead space**: a one-line name leaves a 40-px hole above the meta line, and 120 px of nothing between the filament row and the actions. | Name wraps (2 lines max), the meta line and the note follow it in the head column; the thumbnail grows to 256×144; filament rows are 64 tall (full width when there's one) and start under it. |
| 3.2 | P1 | **Three actions, two of them redundant**: Cancel duplicates the `< Files` pill. | Actions: Delete (hold, `dng`, 216) + Start print (primary, 440). Cancel removed. |
| 3.3 | P1 | Problem text and the slot row use the same red at the same weight; the "why" is hard to find. | Problem rows get a 3-px `BAD` outline; the single explanation line under the rows is `LABEL BAD`; the primary changes to `Start anyway` (hold) or disabled with the reason. |
| 3.4 | P2 | The slot column (`Slot 3` / `PLA ✓`) and the problem text compete in one line; `No slot` truncates. | Slot column 104 wide (`Slot 3` over `PLA ✓`, or `No slot` over `pick one` in `BAD`). The `✓` stays, in `OK` at the caption's weight: it's the non-colour cue that the slot matches. |

## 4. Filament (a12, a13, a19, a20, a21, b12)

| # | Rank | Finding | Fix |
|---|---|---|---|
| 4.1 | P1 | **`Color #FFFFFF`** as the detail line: a hex code means nothing to the owner. | Detail = `Slot 1 · White PETG` + where it is (`In the ACE, ready to load` / `In the toolhead`). |
| 4.2 | P1 | **Dryer status orphaned** at the far right (`Dryer off`), not visually tied to the Dry button. | Dryer line right-aligned on the detail row with its icon (`TX3` off, `WARN` drying) and the live `Drying 45° · 3h 12m left`. |
| 4.3 | P1 | **Empty slot `+`** (see 1.4). | Hollow ring. |
| 4.4 | P1 | Disabled Unload = outline (see 0.6). | `DIM`. |
| 4.5 | P2 | Slot numbers `1 2 3 4` are `LABEL TX3` in the corner and compete with nothing; fine, but they sit 10 px from the corner while the content is centred. | Keep, at 14/10 inset (matches the r16 corner). |

## 5. Controls (a14, a15, b13, b14)

| # | Rank | Finding | Fix |
|---|---|---|---|
| 5.1 | P1 | Temperature readouts at 56 px and target at 40 px fight; `target` label floats. | Reading `DISPLAY` 56 left (live, `TX`), target `HEADLINE` 32 between − and + (72×72), `target` caption under it. One row = 144 px (72 + 8 + 64 presets). |
| 5.2 | P1 | Move: disabled jog buttons are hairline outlines (see 0.6), and "not homed" is a grey sentence. | Disabled `DIM`; status `Not homed` in `WARN` `BODY_S` + `Home first to move`. |
| 5.3 | P2 | Tabs: selected tab uses the same `S` as the unselected one plus white text; the difference is weak. | Segmented tab: selected `S3` + `TX` icon/label, unselected `S` + `TX3`. |

## 6. Settings (a17)

| # | Rank | Finding | Fix |
|---|---|---|---|
| 6.1 | P1 | Info rows are filled `S` cards, so they look tappable (they aren't). | Info cards: no fill, 2-px `S2` hairline. Filled = tappable stays true. |
| 6.2 | P2 | Reboot is a red-filled button at rest. Red fill at rest shouts on a screen you visit to read versions. | Destructive = `S` fill + `BAD` label/icon, hold fill sweeps `BAD`. |

## 7. Print family, dialogs, toasts, errors, offline (b07–b25)

See the b* shots; findings below were confirmed on the panel.

| # | Rank | Finding | Fix |
|---|---|---|---|
| 7.1 | P1 | **Paused reason is cramped**: a long runout message wraps into the layer line. | Sub line is 2 lines max in `WARN` (y 236–284); layer/% row starts at 304. |
| 7.2 | P1 | Four print actions with four different widths and no visual order (`Pause` primary, `Stop` red fill). | Pause/Resume primary 208, Filament 200 (spool swatch + `Slot 2`), Tune 176 (`Speed 100%`), Stop `dng` 160 hold. 8-px gutters. |
| 7.3 | P1 | **Info toast covers the top bar's pills** (x 120–680), so a tap meant for Light lands on the toast. | Banner x 152..648 only, `S3` r12, 1–2 lines, never over pills or buttons. |
| 7.4 | P1 | **Error card**: the whole sentence is one paragraph (`Homing didn't work: Must home axis first: …`); no title. | Title (`TITLE`, the part before the colon) + body (`BODY TX2`, the reason); `BAD_S` surface, 2-px `BAD` border, warning glyph, OK 64. |
| 7.5 | P1 | Error screen: message in raw `TX2` with no container, 760 px wide (long lines are hard to read). | Message in an `S` card that hugs the text, 736 px measure, max 8 lines; headline above, actions below. |
| 7.6 | P2 | Offline: brand line `Kobra S1` with a spool reads like a splash, not a status. | Mark (unplug 48, `TX3`), `HEADLINE` status, `BODY TX2` explanation; after 45 s, the address and three recovery buttons. |
| 7.7 | P2 | Done: thumbnail tiny; `Finished at` and bed temperature in the same grey. | Done mirrors Print (overline, HERO duration, sub line) + a 256×192 thumbnail; the bed line gets its icon. |

## 8. What to cut (PRODUCT-BAR: "cut anything that can't be premium")

- **Recents on Home** (two small cards + All files): duplicates Files and can't be made premium at that size
  next to the hero. Cut.
- **Cancel on Start**: duplicate of the back pill. Cut.
- **Hex colour line** on Filament. Cut.
- **Icon fonts** (Material at 6 sizes). Cut; bitmaps instead.
- Keep everything else; nothing else is broken enough to hide.
