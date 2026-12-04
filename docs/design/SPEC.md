# Kobra S1 screen: visual system (SPEC)

This is the single source of truth for colour, type, spacing, components and screen redlines. Motion timing
(easing, durations, press response, gestures) lives in `app/ui_motion.py`; see [DESIGN.md](../DESIGN.md#motion).

Status: **r5.1**, the shipped visual system. §1 defines the shared tokens, §2 the grid, §3 components, §4 screen
redlines, §5 state rules, §6 the thumbnail pipeline and §7 performance.

Panel facts that drive the system: 800×480, ~217 PPI (18 px ≈ 2.1 mm), framebuffer XRGB8888 (colors land
exactly, no 565 banding), single Cortex-A7 with software rendering. A full-screen redraw is ~7 FPS and a small
one ~14–17 FPS (measured before the retained-view and KMS work). Every token below is chosen to be cheap to draw:
flat fills, no shadows, no gradients, no blur, no runtime image scaling, few alpha layers.

---

## 1. Tokens

Paste-ready constants. They keep the baseline's names where they exist, so a restructured `main.py` can
adopt them with little churn. New names are marked `# new`.

```python
# ---- color: surfaces (darkest to lightest). Flat fills only.
BG     = 0x000000   # screen background; also the 3D hero's backdrop (pure black, so the hero needs no frame)
WELL   = 0x111316   # thumbnail wells and spool hub
S      = 0x1c1f24   # cards, tiles, secondary buttons, pills
S2     = 0x2a2e35   # surface-raised: pressed S; secondary buttons *inside* a dialog; hairlines
S3     = 0x363b43   # surface-top: pressed S2; selected segment; info banner
# ---- color: text (on any surface above)
TX     = 0xffffff   # primary text, live readings, titles, icons on buttons
TX2    = 0xb9bec6   # secondary: metadata, sub-labels, captions        (8.9:1 on S)
TX3    = 0x8a9099   # tertiary: hints, unselected rail/tab, overlines   (5.1:1 on S; never on S2/S3)
TXOFF  = 0x5c626b   # new: disabled labels and icons only               (not for information)
# ---- color: actions
PRI    = 0xf2f3f5   # primary button fill (one per screen)
PRI_P  = 0xc8cbd0   # new: primary pressed
ONPRI  = 0x000000   # new: label/icon on PRI
ONPRI2 = 0x4a4f57   # new: sub-label on PRI (7.4:1)
DIM    = 0x15171b   # disabled button fill
# ---- color: status (reserved hues; filament accents are clamped away from them)
OK     = 0x4fd88a   # ready, done, material matches
WARN   = 0xffc35a   # paused, not homed, overridable material mismatch or shared slot
BAD    = 0xff4d64   # error, Stop/destructive, blocked filament assignment
BAD_S  = 0x2b1419   # new: error-card surface (BAD at ~12% on black, as a flat fill)
LIGHT  = 0xffd66b   # new: the Light pill's sun when the chamber light is on (only use)
SILVER = 0xc9ced6   # neutral fallback for dark, red, yellow/orange, green and near-white filament
DARK_RIM = 0x9aa0a8 # dark filament flange
DARK_BODY = 0x1a1b1e # minimum channel values in shaded spool bitmaps
# accent(c): yellow/orange hues 25°–65° inclusive use SILVER like the other reserved hue bands.

# ---- spacing: 4-px base, use only these
SP = (0, 4, 8, 12, 16, 24, 32, 48)
M      = 16         # new: outer margin to the screen edge, all four sides, all screens
G      = 8          # new: gutter between sibling cards/buttons/tiles
PAD    = 16         # new: inner padding of cards and dialogs (12 in chips/rows ≤ 64 px tall)
RAIL_W = 104        # nav rail width (browse screens only)
X0     = RAIL_W + M # 120: content left edge on browse screens; content width = 800 - 120 - 16 = 664
TOP_Y, TOP_H = 8, 48     # new: top bar row (pills 48 px tall, 64 px touch via ext_click_area 8)
BODY_Y = 72              # new: first content row (top bar + 16)
ACT_Y, ACT_H = 392, 72   # new: bottom action row (480 - 16 - 72); the primary action is always 72 tall

# ---- radii: concentric (inner radius = outer radius - padding)
R_DLG  = 20         # dialogs, error card
R_CARD = 16         # cards, tiles, buttons and rows ≥ 64 tall, rail items, slot tiles, Start thumbnail
R_CTL  = 12         # controls under 64 tall: pills, toolbar buttons, segmented tabs, info banner
R_IN   = 8          # things inset 8 px inside a card: thumbnails in tiles, swatch chips
# circles: LV_RADIUS_CIRCLE (spools, status dots, color dots)

# ---- strokes
HAIR   = 2          # new: hairline width for "information, not a button" cards (color S2)
SEL_W  = 3          # new: selection ring (outline, pad 0, color TX); error ring same width in BAD
```

### 1.1 Type scale (Inter via `tiny_ttf`, 8 instances total)

Each `(size, weight)` pair is one `tiny_ttf` font instance with its own glyph cache, so the set is fixed at
these eight. The baseline creates about 18 text instances plus 6 icon-font sizes. Never call `font()` with
anything else; the CJK fallback (Noto Sans CJK, for Chinese file names) is created lazily at these sizes only.

| Token | Inter size / weight | Letter-spacing | Use |
|---|---|---|---|
| `HERO` | 120 ExtraBold | −4 | time, elapsed duration, heating target digits and degree sign |
| `DISPLAY` | 56 ExtraBold | −1 | live temperature readouts, small time units, and Starting |
| `HEADLINE` | 32 ExtraBold | −1 | full-screen titles: error, offline and fallback |
| `TITLE` | 24 Bold | 0 | screen titles in the top bar, dialog titles, in-page empty states, Start file name, slot material |
| `BODY_S` | 20 SemiBold | 0 | button labels, top-bar readings, row titles, values |
| `BODY` | 20 Medium | 0 | sentences: dialog/error text, clock, status sentences |
| `LABEL` | 18 SemiBold | 0 (+1 for overlines) | rail labels, pill/chip labels, tile titles, caps overlines |
| `CAPTION` | 18 Medium | 0 | metadata lines, button sub-labels, hints |

Rules:
- Floor 18 px (DESIGN.md). Live readings ≥ 20 px in `TX`, never gray.
- One weight step between neighbors in a stack: title (24 Bold) over caption (18 Medium); never two bold
  lines of the same size stacked.
- Line boxes use `lh()`. Align the first cap top beside a thumbnail by offsetting TITLE by −5 px,
  BODY by −4 px or LABEL by −3 px. Align title, status, temperature readings and clock to baseline y 40.
- Numbers that tick (temps, %, clock) are right-aligned or centered in a fixed-width label, so changing digit
  widths never shift neighbors.
- Files and Start names get two measured lines. Home gets three. Use a middle ellipsis on the last
  line if it overflows. Preserve the suffix and drop whole words when possible. Keep at least four
  characters when cutting inside a word. Balance short CJK line endings by character count. Use US
  English and curly apostrophes in interface copy. Preserve printer filenames and material strings.

### 1.2 Icons

- One family: **Lucide** (ISC license), 24-unit grid, round caps/joins, outline style. It matches the approved
  mockups and Inter's stroke weight.
- Shipped as **pre-rendered, pixel-fitted alpha bitmaps** at exactly the sizes used, so they're pin-sharp (no
  runtime scaling, no font hinting, no fractional strokes). Colored at draw time with `image_recolor`
  (opa 255), so any color token works. They're loaded once into RAM as `lv.image_dsc_t`, about 1 KB each.
  Details and loader: [`tools/icons/README.md`](../../tools/icons/README.md).
- Sizes: **`IC_L` 28 px** (rail, 72-px buttons, error card) and **`IC_S` 24 px** (pills, chips, rows,
  banners, inline, top-bar readings), **16 px** for problem chip glyphs, and **48 px** for large marks (empty folder, unplugged,
  alert, power and move). Stroke is 2 px at 24, 2.25 px at 28 and 3 px at 48.
- Color follows the text it sits with (`TX` on buttons, `TX3` unselected rail, `BAD` on destructive, `ONPRI`
  on primary, `TXOFF` disabled). The only colored icon is the Light pill's sun (`LIGHT`) when the light is on.
- Icon + label gap: 8 px in pills, 12 px in buttons. Icons are optically centered: each bitmap is a square
  canvas with the glyph already centered, so placement is just geometric centering of the square.
- The Filament rail glyph has concentric circles around the hub and three short winding ticks. The hotend
  has fins, a rectangular heater block and a tapered nozzle. Use `image-off` for an unavailable thumbnail.
  Filament content uses shaded spool bitmaps at 28/32/40/48/56/88 px.

### 1.3 States (color rules; timing and easing come from MOTION TOKENS)

| Element | Rest | Pressed | Selected | Disabled |
|---|---|---|---|---|
| Primary button | `PRI`, label `ONPRI` | `PRI_P` | — | `DIM` fill, label `TXOFF`, no outline |
| Secondary button / tile / card | `S`, label `TX` | `S2` | `S` + 3 px `TX` outline | `DIM` fill, `TXOFF` |
| Button inside a dialog | `S2` | `S3` | `S2` + 3 px `TX` outline | `DIM` |
| Destructive (Stop, Delete, Reboot) | `S`, label + icon `BAD` | `S2` and 4 px `BAD` hold underline | — | `DIM`, `TXOFF` |
| Busy control | `S`, label `TX`, sub-label `TX2`, progress `TX3` | — | — | — |
| Pill (top bar) | `S` | `S2` | Light on = sun in `LIGHT` | — |
| Rail item | none, icon + label `TX3` | `S2` | `S3`, icon + label `TX` | — |
| Segmented tab | `S`, `TX3` | `S2` | `S3`, `TX` | — |
| Slot (spool) tile | `S` | `S2` | 3 px `TX` outline; active spool in a print = 3 px accent outline | empty: `S`, hollow ring, `TX3` text |
| Problem row | `S` + 3 px `BAD` outline for blocking, `WARN` for overridable | `S2` | — | — |
| Info card (Settings) | no fill, 2 px `S2` hairline | not pressable | — | — |

- "Filled = tappable". Plain text = information. Outline = selection, a problem, or an info card.
- Pressed color changes must land on the touch-down frame (motion owns how).
- A control that can't act right now is shown disabled with a sub-label that says why ("after the print",
  "slot is empty"), never hidden, so layouts never jump between states.

### 1.4 Images

- **Thumbnails** use the largest embedded plate image (Orca/Anycubic `.gcode.3mf`: `Metadata/plate_N.png`,
  512×512; `.gcode`: the largest thumbnail Moonraker lists), **cropped to the object's bounding box** (+6 %
  padding), **flattened onto `WELL`**, and **downscaled once with an area/Lanczos filter to the exact pixel size
  of the slot it's shown in**, never upscaled (a small source is centered at 1:1 instead). Rounded corners
  (`R_IN` or `R_CARD`) are baked into the cached pixels, so drawing is a plain opaque blit: no `set_scale`,
  no `clip_corner` mask, no alpha. Cached on flash next to the app (`cache/`), keyed by file + mtime + size.
  Pipeline and how-to: §6.
- **3D hero** frames: pure black backdrop (no frame, no card), drawn 1:1. Layout in §4.1.
- Spools have native-size shading assets. Composite the filament, hub and silhouette coverage over
  the relevant surface once and draw the resulting XRGB bitmap. Pressable surfaces use a pressed variant.

### 1.5 Performance rules that are part of the look

- Flat fills, with the dialog scrim at `BG` opacity 204. Suspend live value changes, signature-driven
  rebuilds and any running Home frame timer under an open dialog. A mode change can replace its screen.
- No `clip_corner` on anything that redraws (thumbnails get baked corners instead).
- `outline` (selection rings) and `border` (hairlines) are fine: they're cheap and don't change layout.
- Radius on 72-px buttons is fine (cheap AA corners). Avoid radius on objects that animate size every frame.
- Live values update in place (`set_text` only when changed). No layout reflow when a value changes.

---

## 2. Grid

Two frames. Every screen uses one of them; nothing is placed off these lines.

```
BROWSE (Home, Files, Start, Filament, Controls, Settings)      FULL WIDTH (Print, Paused, Done, Error, Offline)
x 0   8        96 104 120                               784 800    x 0  16                                   784 800
  ┌──┬──────────┬───┬─────────────────────────────────────┬──┐       ┌──┬───────────────────────────────────────┬──┐
  │  │ rail     │   │ top bar     y 8..56  (TOP_H 48)     │  │       │  │ top bar  y 8..56 (Menu pill left)     │  │
  │  │ 88×72    │   ├─────────────────────────────────────┤  │       │  ├───────────────────────────────────────┤  │
  │  │ items    │   │ body        y 72 (BODY_Y)           │  │       │  │ body  y 72                             │  │
  │  │ at y 8,  │   │ content x 120..784 (CW 664)         │  │       │  │ content x 16..784 (FW 768)             │  │
  │  │ 88, 168, │   │                                     │  │       │  │                                        │  │
  │  │ 248;     │   ├─────────────────────────────────────┤  │       │  ├───────────────────────────────────────┤  │
  │  │ Settings │   │ action row  y 392..464 (ACT_H 72)   │  │       │  │ action row y 392..464                  │  │
  │  │ y 400    │   │                                     │  │       │  │                                        │  │
  └──┴──────────┴───┴─────────────────────────────────────┴──┘       └──┴───────────────────────────────────────┴──┘
```

- Margins 16 on every side, gutters 8 between siblings, 16 between groups, 24 inside dialogs.
- Columns on the browse frame: 1 (664), 2 (328 + 8 + 328), 3 (216 × 3 + 2 × 8), 4 (160 × 4 + 3 × 8).
- Columns on the full frame: Print/Done = 496 left (x 16..512) + 256 right (x 528..784).
- The action row is always y 392, 72 tall, primary first (leftmost) and widest.
- Top bar, right to left: Light pill 672..784 · clock 544..656 (right-aligned) · bed 444..520 · nozzle 352..428.
  The left part holds the title (`TITLE`, x 120) or a 120-px back/Menu pill, then 16, then a status.

## 3. Components

Every component is a function in the prototype (`main.py`, "widget primitives"). Sizes in px.

### 3.1 Text placement
- `lh(t)` = line box of token `t` = round(size × 1.21). `ty(cy, t)` = top y that centers one line on `cy`.
- `text(p, s, x, y, t, color, width, align, lines)`: fixed-width labels use `DOTS` with a fixed height of
  `lines × lh`, so a long string never pushes anything. `wrap(...)` hugs content up to `max_lines`. Wrapped
  content up to three lines and filenames rebalance a final second line shorter than 40% of the first.
- Any string with a CJK character switches to Noto Sans CJK at the same size (lazy, only when needed).
  Apply Inter's baseline and line pitch to the fallback.

### 3.2 Button
| Kind | Fill / pressed | Label, icon / sub | Use |
|---|---|---|---|
| `pri` | `PRI` / `PRI_P` | `ONPRI` / `ONPRI2` | the one primary per screen |
| `n` | `S` / `S2` | `TX` / `TX2` | secondary |
| `s2` | `S2` / `S3` | `TX` / `TX2` | secondary inside a dialog or card |
| `dng` | `S` / `S2` + `BAD` underline | `BAD` / `TX2` | Stop, Delete, Reboot (hold 1 s) |
| `busy` | `S` / none | `TX` / `TX2`, no icon | a command or file read underway |
| `dim` | `DIM` / none | `TXOFF` / `TXOFF` | can't act now; the sub-label says why |

- Heights: 72 (action row, rail-level), 64 (dialog buttons, presets), 48 (pills, toolbar, tabs; 64-px touch via
  `ext_click_area 8`). Radius 16 at ≥ 64 tall, 12 below.
- Content: centered row, icon (28 at ≥ 64 tall, 24 below) + 12 + a column of label (`BODY_S`) and optional sub
  (`CAPTION`). Center each line independently when the icon is absent. Horizontal padding 12. Labels never wrap.
- Hold buttons show their sub-label `Hold 1 s` / `Hold · restarts` / `Hold · ends print`.
- Hold feedback is a 4 px underline from x 16 to w−16 at y h−10. Use fixed r2 end caps and a square
  strip that grows linearly. Use `BAD` for destructive actions or `TX` otherwise and `S2` on touch-down.
- Busy uses the same underline geometry, with an `S2` track and `TX3` fill. Unknown progress leaves the track
  unfilled. ACE load maps heat-up to the first half and estimates feeding over the second half, up to 95% while busy.

### 3.3 Pill (top bar, toolbar)
48 tall, `S` r12, icon 24 at x 12 + 8 + `LABEL`. Widths: back/Menu 120, Light 112, sort 148. Pressed `S2`.
The sort pill cycles between Newest with descending bars and A to Z with `arrow-down-a-z`.
Both glyphs use native 24 px bitmaps with 2 px strokes.
The Light pill's sun is `LIGHT` when on, `TX` when off; nothing else in the app is yellow except `WARN` states.

### 3.4 Rail item
88×72 at x 8, r16. Icon 28 at y 9, `LABEL` centered at y 41. Selected `S3` + `TX`; others transparent + `TX3`;
pressed `S2`. Order: Home, Filament, Files, Controls (y 8/88/168/248), Settings pinned at y 400.

### 3.5 Top-bar reading
Glyph 24 (`TX3`) + 4 + value `BODY_S` `TX` in a 48-px right-aligned label. Clock `BODY TX2` ends at x 656.
Top-bar items keep at least 16 px of visible clearance. Offline moves its state to `OFFLINE`, an overline
in `LABEL TX3` with +1 tracking at x 16 and baseline y 40, and leaves the clock column empty.

### 3.6 Cards and tiles
- Card / tile: `S` r16, padding 16 (tiles 8 around a thumbnail, 12 for text).
- Info card (not tappable): no fill, 2-px `S2` border, r16.
- Problem: 3-px outline with matching detail and guidance. `BAD` denotes a blocking issue. `WARN` denotes a
  mismatch or shared spool that can be overridden.

### 3.7 Spool and slot
- `spool(s, color)` uses a shaded native-size bitmap. The flange is 1.5–2 px, with top-left highlights
  up to 18%. Three winding rings have values −6/−10/−6% at .78/.66/.54 R. Below 30% lightness, lift
  the body to `DARK_BODY`, bake +10/+16/+10% lighter 1 px rings, and use a 2 px `DARK_RIM` flange
  with a 90° top-left `SILVER` highlight. All spools have a solid `WELL` hub with a continuous 2 px
  `TXOFF` rim and three short `S3` ticks inside. Empty, missing and runout use 3 px hollow rings in
  `TXOFF`, `BAD` and `WARN`, respectively.
- Slot chip (Home, 2×2): 176×68, spool 40 at x 12, `BODY_S` material + `CAPTION` color name. The idle
  toolhead slot leads its color name with a 10 px `SILVER` dot. When printing, use a 3-px accent outline and
  `LABEL` `Feeding` in the accent. Add a 10 px dot when the accent is `SILVER`.
- Slot tile (Filament): 160×228, number `LABEL TX3` at 14/10, spool 88 at y 36, `TITLE` material at y 136,
  `CAPTION TX2` color, `LABEL` status (`Ready` `TX3`, `In toolhead`/`Feeding` accent, `Loading…` `TX`).
  Selected = 3-px `TX` ring. Active neutral feeding uses the same dot as Home.

### 3.8 Progress bar
Print uses a 768×16 `S2` track with a 4 px `TX` marker that extends 6 px on either side. Home uses a
184×8 `S3` track. Fill with accent or `WARN` when paused. Move the Print marker and fill after a 3 px
change or at either endpoint. Both use fixed rounded caps and a square fill strip.

### 3.9 Thumbnail
Pre-baked bitmap at the exact slot size (§6). Sizes: Home card 128×128 (r8, on `S`), Files tile 200×100 (r8,
on `S`, **band 32**: the object is fitted into the top 68 px and the bottom 32 stay plain `WELL`, so the meta chip
never sits on the object), Start 256×224 or 256×152 (r16, on `BG`), Done 256×232 (r16, on `BG`).
Loading shows the plain `WELL`. When an image is missing or its conversion fails, show 28 px `image-off` in `TXOFF`.

### 3.10 Dialog
Scrim `BG` at opa 204 over the screen (tap outside closes). Panel `S` r20, centered, padding 24; `TITLE` at
(24, 20); content from y 68; buttons inside are `s2` (64 tall), with a `TX` outline on the chosen value. Close is a full-width
`s2` button at the bottom (24 from the edge). Sizes: slot picker 640×312, Tune 600×256.

### 3.11 Info banner (command result)
On `layer_top`, in the top bar row (y 8, 48 tall), `S3` r12, always ending at x 656 (before
the Light pill). Start x: 120 on browse screens with a title (the banner covers title and readings for its 6 s),
248 on Start (after the `‹ Files` pill), 152 on full-width screens (after the Menu pill). It never covers a pill
or a button. Icon 24 `TX2` at x 12 and one line of `LABEL TX` from x 44. Keep fixed command copy short
enough for a 460 px banner, including the icon and padding. Stays 6 s; a tap dismisses. Motion uses banner entry/exit tokens.

### 3.12 Error card (a command failed)
Scrim `BG` opa 204. Card 560 wide, `BAD_S` r20 with a 2 px `BAD` border, centered with padding 24.
Warning glyph 28 `BAD` beside the mapped `HEADLINE`, then a plain sentence in `BODY TX2`. Below a
2 px `S2` divider, show the original Klipper message, minus coordinate tuples, in `CAPTION TX3`
with up to three lines and the log path. OK is primary, 512×64. Dismiss when the user leaves the view,
or when a start error's job changes or enters printing or paused. Exit is immediate.

### 3.13 File meta chip (on a Files thumbnail)
24 tall, `S` r8, at (16, 80) in the tile, inside the 32 px band. Use up to four 12 px dots and a
6 px gap before `CAPTION TX2`. Space dots 2 px apart, with a 3 px overlap and a 1.5 px `S` separator
for each following dot in a four-dot group. Below 30% lightness, use `#000000` fill and a 1.5 px `DARK_RIM`
rim. The 12 px markers lose their inner winding in r5.1. Full spool bitmaps retain their winding treatment.
Blocking problems use `BAD_S`, a 16 px Lucide `circle-alert` and text in `BAD`. Overrides use `S` with a
16 px `triangle-alert` and text in `WARN`. Leave 8 px between the glyph and text. Measure within the
152 px text budget with `lv.text_get_size`, and use CLIP and SIZE_CONTENT for problem chips.
Ordinary metadata uses DOTS only if needed within the 192 px thumbnail-band cap.

### 3.14 Segmented tabs (Controls)
Track 352×48 in `S` r12, with 4 px inset. Two 172×40 segments, r8. Selected `S3` + `TX` and
unselected `S` + `TX3`. Centre the 24 px icon, 8 px gap and `LABEL`.

### 3.15 Empty / full-screen marks
48-px glyph in `TXOFF` (empty) or `TX3` (offline) or `WARN` (fallback), then 16, `TITLE` (in-page empty) or
`HEADLINE` (full screen), then 4–8, `CAPTION`/`BODY` `TX2`, centered in the content area.

## 4. Screen redlines

All numbers are the prototype's (`main.py`); "→" = the baseline value it replaces.

### 4.1 Home (browse frame)
```
top bar   title "Kobra S1" TITLE x120 · status BODY_S TX and 10 px dot (Ready OK / Printing accent / Paused WARN / Error BAD)
hero      3D printer: frame 320×428 at (104, 52) = the 304×404 render at (112, 64) + 8/12 px of black padding;
          pure black, no frame, drawn 1:1 (`app/hero3d.py` fills this box; it ends at x 424, y 480)
right     column x 424..784 (360 wide)
  card    (424, 72) 360×160, S r16: thumb 128×128 at (16,16) · overline LABEL TX3 "LAST PRINT"/"NEWEST FILE"/
          "STARTING" at (160,14) · name BODY_S ≤3 lines at (160,40) · meta CAPTION TX2 under it
          printing: name BODY_S ≤3 lines at (160,11),
          meta "38%" and "1h 05m left" on two fixed CAPTION lines below the name, inside the 16 px inset;
          bar at y 136 (accent; paused WARN); the card opens Print
  primary (424, 240) 360×72: "Print again"/"Print" (pri) · "Back to print" (pri) · current preparation step (busy)
  slots   2×2 chips 176×68 at y 320 and 396, 8 apart
empty     no files: card shows the folder mark 48, "No print files yet", the shared slicer hint; Files (pri)
```
The hero gets the whole left area under the top bar (x 104..424, y 52..480; its black padding may overlap the
top bar's bottom 4 px, which is empty there). If the hero needs more width, the right column can shrink to
344 (x 440, hero frame up to 336×428) without changing anything else; the slot chips then become 168 wide.

### 4.2 Files
```
toolbar   y 72..120: plain sort pill 148 (dim when empty) · "43 files" CAPTION TX3 at x 284 ·
          "1 / 8" CAPTION TX2 right-aligned · ‹ › faces 64×48 at x 648, 720
          Each arrow has its own 64×64 hit area at y 64..127, with an 8 px gap between targets.
grid      3×2 tiles 216×164 from (120,128), 8 apart. Tile: thumb 200×100 at (8,8), band 32 · meta chip in the band ·
          name LABEL 2 lines at (12,116), width 192
empty     folder mark 48 centered at y 192, "No print files yet" TITLE, shared hint CAPTION TX2:
          "Slice in OrcaSlicer or Anycubic Slicer Next / and send it to the printer."
```

### 4.3 Start
```
top bar   "‹ Files" pill 120 at x 120, then the readings
head      thumb 256×152 at (120,72), r16 on BG, from the first frame.
          head column x 392, width 392: name TITLE ≤2 lines at y 67. Guidance starts at y 120 or below
          the title. A wrapped title omits the routine row hint. Problem notes remain visible.
          If the title is shortened, the 64×64 info button opens the full filename in a scrollable dialog.
          Three 120 px columns use BODY_S TX over CAPTION TX3 (Time, Filament, Layers), with
          CAPTION baselines at y 220. Metadata loading uses three 64×20 S placeholders for the values.
rows      filament rows 64 tall at y 240 and y 312. Full width (664) for one, 2 columns × 328 for 2–4, 8 apart.
          While loading, each position uses BG with a 2 px S2 border and no action. The group shows
          "Reading filament requirements…" in CAPTION TX2. Available choices use S r16.
          Left: spool 32 at x 16 · material BODY_S over color name CAPTION TX2 at x 60.
          Right: "Slot 3" LABEL over "Matches" CAPTION OK + check 24, or "PETG loaded" in WARN.
          A missing slot says "No slot" / "pick one" in BAD. Chevron 24 TX2 at w−36.
          Problem row: 3-px BAD outline if blocked, WARN if the user can override.
actions   Start print (pri) 440 at x 120 · Delete (dng, hold) 216 at x 568
          Start variants: "Start anyway" (n, hold) when the material differs · "Start print" dim + "pick a slot
          above" · "Start print" dim with play + "after the current print" · "Start print" busy + "reading the file"
          Delete stays dim with "in use" for the active print file.
gone      the file vanished: folder mark, "That file is gone", "Back to files" (pri, full width)
```

### 4.4 Filament
```
tiles     4 slot tiles 160×228 at y 72 (§3.7)
detail    divider at y 308. "Slot 1 · White PETG" BODY_S + "In the ACE, ready to load" CAPTION TX2 at y 316.
          Dryer glyph 24 followed by CAPTION "Dryer off" / "Drying 45° · 3h 12m left", right-aligned to x 784.
          Icon is TX3 off and TX while drying. Busy detail shows the nozzle heat-up then Feeding… or Retracting….
actions   Load (pri when available) 216 · Unload 216 · Dry 4 h 216 (sub "45° · PETG+PLA").
          When the material list exceeds the available sub-label width, show the count, as in "45° · 3 materials".
          While printing, Load/unload is one dim 440 button "after the print".
          While loading, "Loading slot 2…" busy with a wait estimate and the live heating progress underline.
```

### 4.5 Controls
```
tabs      Temperature / Move on a shared 352×48 track at y 72
temp      two rows at y 136 and 312: TITLE TX · DISPLAY reading · CAPTION state. Divider y 299.
          "Heater off" TX3, or Heating, Holding, Cooling in TX2. Add a heating ETA after a measured rise.
          right part x 344..784: − 72×72 · "TARGET" LABEL TX3 above HEADLINE value · + 72×72 ·
          presets 3 × 72 tall at y+80 (Off / PLA 220 / PETG 250). Presets are dim while printing.
move      Home all (pri until homed, sub "X Y Z") 216×72 · Motors off 216×72 · status "Homed XYZ" BODY_S / "Not homed" WARN
          + "Home first to move" CAPTION TX3 · jog rows X/Y/Z at y 232/312/392: axis TITLE (Z + "bed") 96 wide,
          four steps −10 −1 +1 +10 (136×72, dim until homed). During a print: move mark 48 and centered explanation.
```

### 4.6 Settings
```
cards     Six info cards 328×76 (2×3) at y 72/156/240, 2-px S2 hairline. Wi-Fi shows SSID, address and signal.
          Storage shows available space on the print file volume. Screen shows the configured dim interval.
note      CAPTION TX3 at y 352 explains Stock screen
actions   Restart screen (n) · Stock screen (n, hold) · Reboot (dng, hold), 216 each; dim + "after the print"
```

### 4.7 Print and Paused (full frame)
```
top bar   Menu pill 120 at x 16, then readings
overline  "PRINTING" / "PAUSED" / "HEATING" / "STARTING" LABEL TX2 +1 at (16,72), file name LABEL TX2 at x 132
hero      digits HERO 120, time units DISPLAY 56, baseline y 205. TX (paused: TX3).
          On heat-up, show target and degree sign together in HERO with no extra gap. Use DISPLAY for "Starting".
sub       y 236 BODY TX2 "left · done 4:12 PM"; heating "Heating bed · 41° → 60°"; paused: reason in WARN, 2 lines.
          Home's busy button uses the heat-up step as its label and the temperatures as its detail.
filament  right block x 528..784: "FILAMENT" LABEL TX3 at y 72, spool 56, TITLE "White PLA" +
          CAPTION TX2 "Slot 2" beside it, followed by the accent Feeding label while printing.
          On runout, show a hollow WARN ring and "Slot 2 · ran out" in WARN, including on the Filament action.
progress  "Layer 48 / 119" BODY TX2 at y 304 · "38%" BODY_S right-aligned · bar 768×16 at y 340
actions   Pause/Resume (pri) 240 · Filament (n, spool 28 + "Slot 2 · Black") 176 · Tune (n, "Speed 100%") 160 · Stop (dng, hold) 168
          after a tap: the primary becomes "Pausing…"/"Resuming…"/"Stopping…" (busy) until the state changes
```

### 4.8 Tune (dialog 600×256)
`Print speed` TITLE; five 104×72 `s2` buttons 50/75/100/125/150 % at y 68 (current has `TX` outline); Close `s2`
552×64 at y 168.

### 4.9 Done and Stopped (full frame, mirrors Print)
```
overline  "DONE" OK / "STOPPED" TX2, followed by a 16 px gap and name LABEL TX2
hero      elapsed duration, HERO digits + DISPLAY units on baseline y 205
sub       y 236 BODY TX2 "Finished at 4:12 PM · 25 g" / "printed · stopped at 52%"
bed       center y 294: bed glyph 24 TX3 + BODY_S "Bed 48° · cooling to 35° for removal" / "Bed 31° · ready to remove" in OK
thumb     256×232 at (528, 72), r16 on BG
actions   Print again (pri) 376 · Files (n) 188 · Home (n) 188
```

### 4.10 Error (full frame)
```
overline  "PRINT FAILED" / "PRINTER STOPPED" LABEL BAD in the top bar on baseline y 40
headline  mapped HEADLINE at y 72
message   outline card r16, 2 px S2 hairline, inset 16. Plain BODY TX2, divider, up to three lines of
          raw CAPTION TX3, then the log path. With a LAN address, use a 624 px text column and a 96 px
          QR on the right at x 672 for Moonraker's read-only Klipper log URL.
actions   OK (pri) 376 + Files (n) 384  /  Restart firmware (pri) 376 + Stock screen (n, hold) 384
```

### 4.11 Offline and boot
```
mark      unplug glyph 48 TX3 (offline) / shaded SILVER spool 56 (booting)
headline  "Connecting to the printer…" / "Starting up…" HEADLINE, with the block centered around y 200
text      BODY TX2 centered, 560 wide, 2 lines broken by hand at the clause so both lines balance:
          "The printer’s software isn’t answering yet. / This usually clears within a minute."
          (print was running: "A print was running. It keeps going on its own; / controls come back with the connection.")
top bar   OFFLINE overline at x 16, stale readings TX3, clock column empty
after 45 s  address CAPTION TX3 centered at y 300 + Restart screen 248 · Stock screen 256 (hold) · Reboot 248 (dng, hold)
```

### 4.12 Fallback (a screen raised an exception)
Full-width error frame with `SCREEN ERROR` in `LABEL WARN` and `HEADLINE` at y 72. In the outline card,
show "The printer is fine." in `BODY TX2` with the shortened log path on its own `CAPTION TX3` line.
Home (pri) 376 + Restart screen (n) 384.

## 5. States

| State | Look | Rule |
|---|---|---|
| **First frame after boot** | Black + shaded spool 56, `Starting up…`, `The printer firmware is getting ready.` | The first frame contains all three elements. |
| **Loading (data)** | Plain thumbnail `WELL` and no metadata chip. Start shows outlined pending choices and a busy `Start print` with `reading the file`. | Start reserves the four-tool layout from first paint. Files tiles keep their geometry throughout. |
| **Empty** | Folder mark 48 `TXOFF` + `TITLE` + one helpful `CAPTION`. Empty slot = hollow ring, `Empty`, `Slot N`. | Says what to do next ("Slice in OrcaSlicer … and send it"). |
| **Busy (command running)** | The action uses `busy` with a progress verb and a readable sub-label when available. | The underline tracks known progress. Other controls that would conflict are dim with a reason. |
| **Disabled** | `DIM` fill, `TXOFF`, sub-label says why (`after the print`, `slot is empty`, `nothing loaded`). | Never hidden: layouts don't jump between states. |
| **Error (command failed)** | Error card (§3.12). | Dismiss on OK, navigation, or when the start error resolves. |
| **Error (print/printer)** | Error screen (§4.10). | One primary that gets the user moving again. |
| **Offline** | §4.11; after 45 s the recovery actions appear in the action row. | `OFFLINE` fills the left status slot. Readings keep their last values. |
| **Dimmed / wake** | Backlight fades to 70/255 after 3 min idle (browse, print, done). A touch wakes the display and is consumed until lift. Attention changes, including a late filament runout, wake the screen. Brightening starts after the refreshed frame is complete. | |
| **Pressed** | Fill change on the touch-down frame (§1.3); motion owns the release. | |
| **Selected** | 3 px `TX` outline for a choice, `S3` for navigation. Active filament can carry its accent outline. | |

## 6. Thumbnails: how and where

**Source.** The largest image the file carries: `.gcode.3mf` → `Metadata/plate_N.png` (512×512), extracted once
to `cache/` by `moon._meta_3mf`; `.gcode` → the largest `thumbnails[]` entry Moonraker lists (≤ 640 wide, only to
bound decode time). Never the `_small` image.

**Conversion (once per file revision and slot size)**, `thumbs.py`, run as its own process:
`nice -n 19 python thumbs.py SRC DST W H RADIUS WELL OUTSIDE [BAND]`
1. Decode the PNG in pure Python (zlib + unfilter; the printer has no PIL), RGBA.
2. Crop to the alpha bounding box of the object, pad 6 % on each side, fit the aspect of the slot (of W × (H −
   BAND) when a band is set; the band is filled with `WELL` and the corners still round the full W × H).
3. If object samples average below 20% luma, apply gamma 0.7 and a minimum luma of 18% to the
   covered colour at final size. Preserve resampled alpha coverage when compositing onto `WELL`.
4. Downscale with FFmpeg `scale=flags=area` (the printer's own `/ac_lib/lib/third_bin/ffmpeg`) to exactly W×H.
   Never upscale: a smaller crop is centered at 1:1 on the well.
5. Bake the rounded corners: anti-aliased against `OUTSIDE` (the surface the thumbnail sits on: `S` in cards and
   tiles, `BG` on Start/Done).
6. Write an LVGL 9 `.bin` (XRGB8888, 12-byte header) atomically to `cache/thumbs/<path-digest>_<mtime>_<W>x<H>_r<R>_<well>_<outside>[_b<BAND>]_v3.bin`.

Measured on the printer: 1.2–3.4 s wall per conversion, ~1.0 s CPU, 11.5 MB peak RSS (separate process, freed on
exit), 74–77 KB per file.

**Scheduling** (`ThumbCache` in `main.py`): the UI asks for (file, size); a hit is loaded into RAM
(`thumbs_lv.load`, LRU of 12 decoded images) and drawn with a plain blit; a miss queues one job on a single
worker thread, one conversion at a time, and the UI shows the `WELL` placeholder. When a job finishes, the
metadata version bumps and the screen redraws once. Failed jobs retry after 60 s.
**Memory guard**: a job starts only while `MemAvailable` ≥ 72 MB (the converter peaks at ~11.5 MB and the
printer must keep 60 MB free); otherwise it is requeued and the slot keeps its `WELL` placeholder. On this
printer `MemAvailable` sits at 68–98 MB with the stock firmware running, so conversions can wait a while when
memory is tight; that's deliberate.
**During a print**, conversions run only for what's on screen (no background sweep), under the same guard.

**Drawing**: `lv_image` with the in-RAM `lv_image_dsc_t`, no `set_scale`, no `clip_corner`, no alpha.

## 7. Performance and RAM

| Item | Baseline | Prototype |
|---|---|---|
| Text font instances (`tiny_ttf`) | ~18 (Inter at 14 size/weight pairs + extras) | 8 (+ CJK at the same sizes only if a name needs it) |
| Icon fonts | Material Icons at 6 sizes | 111 pre-rendered A8 icons and four chip masks (~81 KiB pack). Spool variants use an independent bounded XRGB cache. |
| Thumbnails | PNG decoded by LVGL at runtime, scaled with `set_scale` + `clip_corner` every redraw | Exact-size XRGB8888 blits, 64–232 KiB each, LRU 12 (≤ 2.8 MiB) |
| Hero | — | one 304×404 XRGB8888 frame, 491 KB (the turntable frames and their budget are owned by `app/hero3d.py`) |
| Alpha layers | toast scrim, overlay scrim, hold fill at opa 80 | dialog/error scrim at opa 204 with underlying live updates frozen |
| Shadows / gradients | none | none |

Warm the ten HERO digits and degree sign in the 20-glyph Tiny TTF cache at startup. Live labels update only on change.
Progress uses retained widgets with fixed-radius end caps and a rectangular fill. Blit thumbnails and spool
variants at their native sizes.
