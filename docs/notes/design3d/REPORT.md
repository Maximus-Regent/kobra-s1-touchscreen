# 3D hero + ACE Pro: design report (design3d track)

Owner bar: "super good, senior designer level good". The 3D has to look like a photo of the owner's machine,
sit natively in the new UI, and run smoothly on a single Cortex-A7 with no GPU.

**Scope change (2026-12-02, owner):**

> "I want to be able to do things with the model, like remove the ACE from the top, and have it show the
> actual color of the filament based on what's selected in software. I have my ACE next to the printer,
> so just having the printer show and the ACE somewhere else in the OS would look better."

What that turned into:

1. **The Home hero is the S1 alone.** It is re-framed larger, with the loaded filament visible in its real
   colour.
2. **The ACE Pro is its own asset on the Filament screen.** It shows each slot's real colour, empty bays and
   a lit tray LED on the selected slot.

The combo hero (the ACE on top) is superseded. Its history is in the appendix.

## Deliverables

| What | Path | Built by |
|---|---|---|
| Home hero: frames to ship (r4.1, pack `63aed96f…`) | `project/model3d/device/kobra_printer/` → `<app>/hero/kobra_printer/` | me |
| Home hero: lossless masters | `project/model3d/device/kobra_printer_master/` | me |
| Home hero: runtime + tint cache | [`hero3d.py`](hero3d.py), [`hero_tint.py`](hero_tint.py), patches per [`RUNTIME-REPORT.md`](RUNTIME-REPORT.md) §4 | Codex A |
| Home hero: printer-display layer runtime + status faces (r4) | [`integ3d/home/hero_display.py`](integ3d/home/hero_display.py), `libhero_display.so`, [`integ3d/home/status_faces/`](integ3d/home/status_faces/), contract [`DISPLAY-BAKE.md`](integ3d/home/DISPLAY-BAKE.md) | Codex A (faces: design review by me) |
| ACE Pro: still to ship (v5, pack `ce53f18d…`) | `project/model3d/device/ace/` → `<app>/assets/ace/` | me |
| ACE Pro: lossless masters | `project/model3d/device/ace_master/` | me |
| ACE widget (composite once per state change) | [`ace_widget.py`](ace_widget.py) | Codex C |
| Filament screen: layout proposal | [`FILAMENT-LAYOUT.md`](FILAMENT-LAYOUT.md) | me |
| Filament screen: mock + patch | [`proto_fil/`](proto_fil/), [`filament_mock/`](filament_mock/) (`host/`, `panel/`, `PATCH.diff`, `REPORT.md`) | Codex C |
| Stills | `project/model3d/renders/printer_hero_*_{1x,2x,detail}.png`, `renders/ace_owner_slots.png` | me |
| Evidence | [`evidence/`](evidence/) (see §5) | me |
| Pipeline docs | `project/model3d/README.md`, `project/model3d/build_all.sh` | me |

## 0. Round r4 (2026-12-03): design review r4 + three owner requests

**Inputs:**
- design review r4 (`scratch/review/design-r4/REVIEW.md`), items B-3/P1-1 (hero filament colour), B-5/P1-3
  (the ACE) and the memory gates;
- the owner, via the lead:
  - "more realistic lighting so it doesn't reflect on the screen as much, so you can see the screen";
  - "if the light is on in the printer, the light should be on in the model too";
  - "move the Ready onto somewhere on the printer screen… make it look elegant".

Everything landed in **one** printer re-render (one pack_id) and **one** ACE rebake.

### Audit findings (why the old look failed)
- **Screen glare.** The front strip and the key mirrored on the display and the door. Nothing excluded the
  screen from the rig, and its cover was a 4 % F0 gloss. In the old pack the r5 Home texture sat under a
  veiling highlight on the hero-angle frames.
- **The filament strand (B-3).** On the c52b0a1b baseline, Codex A's FWHM checker failed 4/24 on width,
  with peaks of 93–95.
  - A near-wall PTFE haze veiled the strand and capped the peak at ~125.
  - One uniform haze made black read like empty.
  - The single overhead tube accent lit the loop unevenly: bright where it runs under the light (hiding
    white), near-black elsewhere (hiding black).
- **B-3 on the live path (found after r4 shipped as 5c507c85).** Codex A's live-LVGL `check-colour.py` failed
  18/24 on p10. I had passed it on the master with my own probe, which was wrong in two ways:
  - **My probe skipped the checker's Black footprint**: patch alpha ≥ 80 % of its peak where the mask is ~0.
    The r4 patch alpha was a dilated binary change mask, so that footprint was a 1-px ring of unchanged
    pixels. Black measured ΔE ≈ 0 there (p10 0.0 at every pose).
  - **My probe modelled the tint as `d + c·m`, but LVGL lerps toward `min(255, d + c)`.** White comes out
    lower, and f036 measured p10 11.3 / 14.1 where my probe said 15.3.
  - **The deeper cause was the empty tube's lit glow.** The same chamber-tube run is nearest the camera at
    f000 and is the top of the loop at f036. Every tube-light setup that gave black its contrast at f000 hid
    white at f036. 15 configurations were rendered and checked with the real checker: tube-light powers, an
    interior/exterior split, a model-fixed front light, no glossy term, and a stronger accent. None passed.
- **The ACE (B-5).**
  - The "cracks" and the slot-1 "ghost" were the 0.42 mm winding ridges aliasing at 1:1. Hiding parts one
    at a time cleared the lid, the labels, the strand and the HDRI.
  - The bright vertical lines across every bay, which crossed the lid band at 175–182, were the lid's clear
    guide insert (`ACE_LidInsert`) mirroring the key.

### What changed (paths)
| Area | Change | Where |
|---|---|---|
| Lighting | Studio r4: AgX, 3×2 m soft key 300 W, fill 40 W, rims ×0.8, no strip, HDRI 0.30, low-reflectance acrylic (IOR 1.30) for door/top/ACE lid/insert, which is light-linked out of the rig, chamber LED 4000 K | `project/model3d/blender/kobra/studio.py` (new) |
| Display | Emissive display under an AR cover (1.0 % flat AR multilayer, rough 0.45), light-linked out of the rig. Base frames render it OFF; per-frame gain + uv layer | `kobra/studio.py` `screen()`, `render_turntable.py` (`--display-bake`, `display()`, `screen_geom()`, `uv_map()`, `glare_qa()`), `pack_device.py` |
| Strand (r4.1) | Far-wall haze (shadow-ray guarded), near haze 0, strand 3.0 mm, accent 600 W (strand only) + 60 W strand camera light. **No tube lights**: the empty tube glows from an even, camera-seen far-wall emission (0.9 chamber / 0.09 rear hub). **Minimal-alpha patch** | `kobra/printer_only.py` (`far_wall_haze(emit)`, `accent_light`, `FINAL`), `render_turntable.py` (`min_alpha_patch()`, `--ptfe-emit*`, `--patch-alpha`) |
| ACE | Studio r4; guide insert out of the rig; satin near-black flanges, Key-only (`only_key()`); 0.15 mm ridges; ±4 % horizontal banding; anisotropic sheen; halo 0.7/σ10 + 2-px lip | `project/model3d/blender/render_ace.py` |
| Stills | Studio r4 + the r5 Home on the screen | `render_stills.py` (wired; not re-rendered this round) |

### Results
**B-3, hero filament colour: pass on the live LVGL path, pack `63aed96f…` (r4.1).**
- Measured with Codex A's `check-colour.py`: hero3d draws every tile through the shipped tint path in LVGL,
  and its core/footprint/FWHM rules are applied. I ran it on the final pack; Codex A's record run:
  **pass 24/24**, lowest mean 17.69 and lowest p10 15.99 (blue). The native tint cache matched 432/432 live frame pairs (white, red, black) with the minimal-alpha patches and no runtime change (`evidence/printer/colour-acceptance/63aed96f/REPORT.md`).
- Output: `evidence/r41/colour/` (`metrics.json`, `hero-1x.png`, `strand-3x.png`).

| frame | light | peak | FWHM | ΔE00 mean / p10 (white, black, red, blue, green, orange) |
|---|---|---|---|---|
| f000 | on | 203 | 2 | 30.0/25.6, 25.0/18.1, 30.2/29.0, 17.7/16.2, 26.2/24.8, 31.5/29.7 |
| f000 | off | 204 | 2 | 30.2/25.9, 24.9/18.6, 30.2/29.1, 17.8/16.1, 26.1/24.8, 31.5/29.8 |
| f036 | on | 204 | 2 | 23.8/19.0, 27.0/21.8, 27.1/23.8, 20.5/16.0, 24.4/21.1, 26.9/24.1 |
| f036 | off | 205 | 2 | 26.4/23.1, 25.6/20.4, 27.9/24.1, 19.8/16.2, 24.8/21.1, 28.2/24.2 |

All 24 gates pass. The lowest p10 is 16.0 (blue) and the lowest mean is 17.7.

**History:**
- The r4 pack `5c507c85` passed my master probe but **failed the live check 18/24** (see the audit finding
  above). Black p10 was 0.0 at all four poses, and white f036 p10 was 11.3 / 14.1.
- I iterated with the real checker on hybrid packs: the master with f000/f036 swapped for each test render,
  then dither6 → pack → `check-colour.py`, ~3 min per config. That led to two changes, r4.1:
  - the minimal-alpha patch;
  - the empty tube's even far-wall glow in place of the tube lights.
- Baseline c52b0a1b had peaks of 93–95, and width failed 4/24.

**In-between angles (not gated, LVGL tint formula):**
- The mean ΔE is ≥ 16.4 for every colour at f009–f063.
- The p10 dips where the strand is seen end-on or tucked behind the bezel:
  - white f018 on 9.9, f027 9.2 / 11.1;
  - black f054 off 10.4, f063 13.2–13.5.
- In r4 these dipped to 5–14 (`evidence/r41/fil_inbetween_sheet.png`).

**Lighting + display (owner request 1, plus the door).** See `evidence/r41/before_after_*.png` (r4.1 bases; the r4 sheets are in `evidence/r4/`).
- The display is off in the base frames.
- The glare QA over all 72 frames × 2 variants: **max glare_frac 0.027** (limit 0.10) on all 36 frames where the display faces the camera (f000–f023, f060–f071), light on and off. The metric is the share of the active area (inside the quad, gain ≥ 50 % of its peak) where the display-off base is above 48/255.
  - The first full render **failed** at f014–16 and f066–69: a veil of about 85/255 over the display.
  - The cause was the HDRI. Light linking can't exclude the world, and a Fresnel cover mirrors it at grazing angles. With the world at 0 the veil went to 0.
  - Principled 1 % / rough 0.5 still left 42–48. A **flat 1.0 % AR reflector** (GGX F0 0.010, rough 0.45, no Fresnel rise) brought it to 20–40/255.
  - Only the on/off/disp passes were re-rendered; the filament layers cancel the display, so they were kept.
- In the before/after the door reads through to the lit interior, the toolhead and the strand.

**Chamber light (request 2).**
- Light-on: the LED (4000 K) lights the bed, toolhead and interior, with a warm glow through the door.
- Light-off: a dark chamber.
- The on/off pair at f000/f036 is in the before/after sheet.

**Live status on the printer's screen (request 3).**
- Bake: 36/72 frames carry `frames[i].display` (facing > 0.02 and gain > 3/255): f000–f023 and f060–f071.
  - Each entry has one A8 gain per light variant plus one uv file (8-bit homography uv) shared by both variants.
  - Rects are up to 86×66 px (≤ 5,412 px). A white texel's gain peak is 174–210.
  - Display layer: 0.22 MB of the 9.90 MB pack.
  - Composite: `out = min(255, base + (gain·tex + 127) // 255)` with the 200×120 face as tex.
- Faces (Codex A, `integ3d/home/status_faces/`): Ready (OK ring + check), Printing (accent arc + %, S3 track),
  Paused (WARN ring + bars), Heating (accent arc to target + "210°", S3 track), Error/Runout (BAD ring + "!"),
  Offline (TX3 ring at 40 %). All are SPEC tokens, with one cap height across the words.
- Design-review changes I made: Heating moved off WARN (a semantic clash with Paused); S3 tracks added;
  word sizes unified.
- Runtime: 0.168 ms per frame emulated A7 (0.027 ms host), +84 KiB RSS. The fallback when the display isn't
  visible is a compact status in the Home top bar (`checks/display/proof/fallback-topbar-*.png`).
- Real-layer proof: **pass**: 42/42 live-LVGL cases. That is 7 states (Ready, Printing 42 %, Paused, Heating 210°, Error, Runout, Offline) × f000, f012 and f036 × lamp on/off (`integ3d/home/checks/display/5c507c85/display-crops-1x.png`).
  - At f036 the screen faces away, and the top-bar fallback fits ahead of the nozzle reading.
  - Lean/print mode: going from 41 % to 42 % re-composites only the screen tile and reads no base frame (`lean-print-41-to-42-1x.png`).
  - At f012 a lamp toggle reuses one uv read across both gains.
  - At 1:1 the Printing arc (SILVER) reads against its S3 track, but subtly. Heating and Printing are told apart by their text (`210°` vs `42%`).

**B-5, the ACE.** Pack `ce53f18d…`.
- Each bay is identifiable at 1:1 in both test sets: owner white/grey/charcoal/empty and 4-colour.
- The selected bay reads by its LED, halo and lip.
- Lid top band: centre ≈65, max 97 across the bays. The only values above 120 in rows 60–85 are the lid's
  side-edge highlights (≤146).
- Grey-spool sheen: +12 % at 32 % down.
- Flanges: dark separators with a ~45/255 key-side edge.
- Codex B's exactness and 1:1 proof: **pass** on the L17.2 host build (`evidence/ace-b5/REPORT.md`, `SHA256SUMS`). The integrated widget matched the reference maths in 630 states with 0 pixel mismatches: 600 random transitions, all 16 occupancy combinations, and the reference and proof states. Every bay is identifiable at 1:1, with the rows hidden, in both palettes, including empty bay 4 (`owner-filament-1x.png`, `four-colour-filament-1x.png`, `*-ace-only-1x.png`). Host cost vs `06b5baa9`: selection composite p95 0.546 → 0.552 ms; four-colour redraw median 0.71–0.81 → 0.99–1.05 ms, one LVGL refresh per tap.

**Budgets:** Codex A, host + QEMU. r4.1 `63aed96f` re-run: `evidence/printer/colour-acceptance/63aed96f/` (`REPORT.md`,
`gates.log`).
- **Pass:** display 42/42; lean mode with no asset reads; warm host update 0.0248 ms median, +84 KiB RSS. The A7
  benchmark input is byte-identical to r4, so 0.213 ms stands.
- **Pass:** all 12 boot scenarios (fixture rebuilt from r4.1), wake, retained Home, and the 68/66/63 MiB memory
  gates.
- Same-session host cold init + attach is 7.642 / 7.837 ms (r4: 6.997 / 6.828). First-attach bytes are 84,188 /
  67,179 bare and 86,822 / 69,851 loaded-white. The pack is 9,923,091 B (r4: 10,014,197).

On 5c507c85 (`integ3d/home/DISPLAY-REPORT.md`):
- Real-layer display composite: median 0.053 ms on host and **0.213 ms on emulated A7**; the slowest variant averages 0.374 ms (budget 1 ms; storage I/O and scanout excluded). Host RSS +84 KiB.
- Cold host init + attach: 8.780 ms (on) / 8.934 ms (off), vs 7.735 / 7.342 ms for c52b0a1b in the same session. The **293.30 ms** panel cold start is the historical panel figure and wasn't re-measured; there was no panel hold this round.
- Pack +1.14 % (10,014,197 B). The largest first-attach byte increase is +3.41 %.
- **Pass:** all 12 boot scenarios, wake, retained Home, 288 tint comparisons, and the 68/66/63 MiB memory gates.
- The shared boot index (`scratch/perf/bootscreen/assets/hero.index`) still points at c52b0a1b, so release packaging needs a matching boot bake. Bootscreen has been told.

## 1. Home hero: the S1 alone

### Geometry (final)
- **Hero 336 × 428 at (104, 52)**, drawn 1:1 on pure black with no card. It is the bottom-most child of Home.
- **Right column at x 440, 344 wide.** This is the option UI SPEC §4.1 allows: the card and primary are
  344 wide, and the slot chips become 168 wide. Nothing else on Home moves.
- Without the ACE on top, the printer is the tallest thing in the frame. The camera moves to **elev 18°**
  (was 11°), so the top cover and the feed tube along the chamber roof read.
- The printer is **~13 % larger** on screen than inside the combo (lens 107.8 vs 95.5 mm).
- It is width-limited by its 360° diagonal: x 4..332 over all 72 angles, and the tightest side margin is
  4 px. The top is at y ≥ 13.7, and the floor reflection fades to black by frame row 418 (screen y 470).

### What's in the scene (`project/model3d/blender/kobra/printer_only.py`)
- **Hidden:** the ACE, its spools and its PTFE loop. The rear filament hub keeps its own tube up into the
  roof slot, which matches the official rear photo (`refs/official/s1_rear_with_filament_hub_official_827px.png`).
- **The loaded filament** is a 1.75 mm strand through the printer's own feed path: rear hub → roof tube →
  toolhead. With nothing loaded, the frame shows the empty tube.
- **Why the strand needed look-dev.** The scene's solid refractive PTFE lights a strand inside it only
  through caustics, so white and black filament rendered the same. Three changes fix it:
  - a thin-wall PTFE shader on the two feed tubes (T 0.8, haze 0.10);
  - the smoked top at T 0.32 (was 0.25), still inside what the photos show;
  - a light-linked accent light that only the tubes and the strand receive. A product photographer lights
    a feature the same way; nothing else in the frame changes.
- **v2 tube colour (QA catch).** In v1 the accent light crossed the cool smoked top twice (in, then back out
  to the camera). The milky tube rendered steel blue (72, 93, 129), and a red filament read mauve.
  - The accent is now also **shadow-linked**: only the tubes and the strand can block it.
  - The PTFE tint is faintly warm (0.90, 0.88, 0.84), as real PTFE is.
  - Result: the tube reads neutral milky (104, 114, 130), and red reads coral-red.

### Filament colour at runtime
- **Layers per frame and light variant.** A strand patch (the strand rendered black over the empty tube,
  straight ARGB, NORMAL) plus a tint mask (white − black through the same filter chain, ADDITIVE,
  recolour = the filament colour).
- **Input:** the active ACE slot's colour from Moonraker's MMU status. Codex A wired it read-only: an
  unknown filament or gate −1 means no strand.
- **Cost:** composited once per colour change into the tint cache, so a frame step stays one inflate.
- **Honest limit.** At the real S1's geometry the feed tube runs under the smoked top cover, so the cue is
  real but subtle: mask peak ≈ 100–110/255.
  - Saturated colours read clearly (red → rose, green → teal, blue).
  - White and light grey sit close to the empty milky tube, and charcoal darkens it.
  - The owner's slots today are white, grey, charcoal and empty, so on Home the strand is a confirming
    detail. The explicit colour lives in the UI (the active-slot chip) and on the ACE (the Filament screen).
  - A louder cue (e.g. a glowing tube) would no longer look like the real printer; I didn't do that.

### Device frames
- **Set:** 72 frames × light on/off + per-frame filament patch/mask (both variants).
- **Format:** `xrgb8888-zlib`, `a8-zlib`, `argb8888-zlib`, the same formats the panel benchmark selected.
- **Manifest:** carries `bytes` and `pack_id`, so start-up needs no per-file stat.
- **Sizes (v2, pack_id `c52b0a1b…`):** **9.90 MB** total = bases 9.21 MB + masks 0.15 MB + patches 0.48 MB.
  The format benchmark projected 16.96 MB for undithered bases; the 6-bit dither (§3) is what shrank them.
- **QA (`tools/frame_qa.py`):**
  - frame edges #000 on all 144 bases;
  - composite max 216 (budget 219 once dithered), last lit row 416 (budget 417);
  - filament layers on all 72 frames;
  - tightest side margin 4 px, top margin 12 px;
  - adjacent-frame difference: median 12, max 18 (frames 3→4).
- **Pack check:** every layer decodes exactly to its master, and every base and opaque patch pixel is on the
  6-bit lattice.
- **Rear views show the S1's own touchscreen** standing on its hinge at the top-front edge, seen from behind
  (dark plastic back). That is the real geometry; it is not a combo leftover.

## 2. ACE Pro asset + Filament screen

### The render (`project/model3d/blender/render_ace.py`)
- **Framing:** a straight front, ~10° above (the official product angle), **368 × 280**. It uses the same
  studio and look-dev as the printer, and stands on its own floor pool. Same post chain: 3× supersampled,
  Lanczos-3, unsharp, shoulder 216, dark-only static dither.
- **Layers:**
  - a base with every spool's filament black;
  - a per-slot additive tint mask;
  - an **empty-bay patch for every run of adjacent empty slots** (10 runs). Removing a spool reveals its
    neighbour's flange, so single-slot patches would paint each other back in;
  - a **per-slot tray-LED mask**: the light pipe lit at 80 W/m², a photographic bloom, plus a normalised soft
    halo on the lip (peak 0.4, σ 7 px), so the selected bay reads at panel scale.
- **Lid polish (v3, a design-review catch).**
  - **The bar.** The smoked lid is a near-mirror (roughness 0.02), and its 38 mm front-top fillet mirrored
    the Top softbox as a hard near-white bar (206/255) across the whole ACE. It competed with the LED
    highlight, while the official photo has a soft grey line there.
  - **How I found the source:** hiding parts. The insert changed nothing; the lid removed the bar.
  - **Fix:** the Top light no longer reaches the glass (Key, Fill and Strip already didn't), and a 0.2× copy
    of it lights only the lid through light linking. The bar is now a soft grey edge: max ~175, mean ~60
    (was 206 / 116).
  - **Dash:** the studio HDRI's hot spot also mirrored as a floating dash above bay 2. The HDRI is turned
    to 95° for this still.
  - Chassis and bay brightness are unchanged. Both are `render_ace.py` args (`--lid-kick`, `--world-rot`)
    and are recorded in the manifest.
- **v4: the senior design review r3 (`scratch/review/design-r3/REVIEW.md` §4).**
  - **Backdrop box.** The floor pool and reflection ran into the frame edges (column 0 up to 13/255), so
    the frame showed as a `#08090d` box on the 6-bit glass. `post.side_fade` now fades the outer 22 px of
    every layer to exact #000. The body spans x 25–342; RGB and mask values are faded with the base and
    alpha is kept, so the blend maths stays exact.
  - **"Milky lid, flat spools."** The rig and tone curve were already the Home printer's. The mismatch was
    the lid and the spools:
    - The lid's haze (0.06) veiled the spools, and it was darker (T 0.34) than the official front photo.
    - The real winding grooves (1.75 mm) average out at panel scale (~1.2 mm/px).
    - Fix: lid haze 0.02 at T 0.45. Haze 0 lost the lid's top against black, so 0.02 it is.
    - Fix: irregular axial winding streaks (±10 % albedo and roughness, 3 mm), the way real windings vary.
      The tint masks carry them.
    - A/B: `look/lk_sheet.png`, `evidence/ace/ace_vs_official.png`,
      `evidence/ace/ace_v3_vs_v4_owner_2x.png`.
- **Size (v4, pack_id `06b5baa9…`):** **295 KB**. A state change inflates 412 KB transiently; the resident
  cost is the one composited 412 KB image. Every layer decodes exactly to its master, on the 6-bit lattice.
  States: `evidence/ace/ace_states_1x.png`; lid v2 → v3: `evidence/ace/ace_lid_v2_vs_v3.png`; owner's slots:
  `project/model3d/renders/ace_owner_slots.png`.

### Layout (`FILAMENT-LAYOUT.md`)
- **Pairs with Home:** the ACE on the left at (104, 72) mirrors the printer on Home, with four 296 × 64
  slot rows on the right at x 488.
- **The render replaces the four 160 × 228 flat-spool tiles.** The rows carry the words: material, colour
  name, status.
- **Selection agrees in both places:** the TX ring on the row and the lit LED under the bay always change
  together, and tapping either selects.
- **The "fit" row is the spec.** The status sits on the material line, and the colour caption runs the full
  row width underneath. Codex C's host mock showed the first layout (status centred on the row) cutting
  "Slot 1 · Yellow" to "Yel…". It's the default in `PATCH.diff`, with no flag.
- **Unchanged:** the detail line moves to y 358, and the actions stay at y 392.
- **Composite once per state change** (colours, empty set, selection, LED colour) into one XRGB8888 image.
  It never animates and costs nothing per frame.

### Mock and panel
Host and panel screenshots: `filament_mock/host/`, `filament_mock/panel/`. Numbers: ⏳ (Codex C, §4).

## 3. Pipeline changes this round
- **`--layout printer` is the turntable default.** The scene comes from `printer_only.py`, shared by the
  turntable and the stills so they are the same product shot. `--layout combo` still builds the old hero.
- **`render_ace.py`:** new.
- **`dither6.py`: a bake-time 6-bit ordered dither.**
  - **Why:** the glass is RGB666. The lead confirmed plane XR24 → DPI `RGB666_1X18`; whether the VOP truncates
    or dithers is unknown.
  - **Method:** each RGB channel of the bases, and of the NORMAL patches, goes to an exact 6-bit level q,
    encoded `(q<<2)|(q>>4)`, with a frame-anchored 4×4 Bayer dither. Truncation and rounding both keep the
    value, so there's no double dither.
  - **Kept linear:** masks, LEDs and alpha.
  - **Runs** on the masters before packing (`build_all.sh` step 4). It's idempotent (`dither6` in the
    manifest).
  - **Size:** compressed size goes *down* about 44 %, since 6-bit levels replace 8-bit noise.
  - **Brightest value:** 216 now encodes as 219, the same displayed level.
- **`pack_device.py` is generalised.** It packs printer, combo and ACE manifests, adds per-file `bytes`, a
  `pack_id` and a `formats` dict, and `--frames` packs format samples.
- **`render_stills.py --layout printer`:**
  - the same camera as the device frames;
  - the filament in its true colour (`--filament`);
  - a red-filament shot, a nothing-loaded shot and a rear-hub shot.
- **`composite.py`** previews the printer and the ACE with LVGL's exact maths. **`build_all.sh`** builds both
  assets (~1.1 h).
- **Bug found and fixed: straight alpha.** OpenImageIO assumes RGBA is premultiplied unless told otherwise.
  - It divided our straight-alpha patch RGB by alpha when writing the master PNGs, and multiplied it back
    when the packer read them.
  - Result: PIL-based checks (`heroimg`, `ace_preview`) and the pack disagreed on feathered edges, by up to
    236 levels on partial-alpha pixels.
  - Every OIIO read and write now sets `oiio:UnassociatedAlpha`. The affected patches were re-derived from
    the kept 3× renders (alpha verified bit-identical).
  - Now pack = masters = `heroimg`/`ace_preview` = `composite.py`, with 0 diff.
  - The old combo empty-bay patches had the same defect; they are superseded.

## 4. Panel performance and RAM
### Home hero, printer v2 pack `c52b0a1b…` (Codex A, `RUNTIME-REPORT.md` "Full-pack panel measurements")
The panel hold ran on the design base (`scratch/design/app`, which rebuilds the whole screen on every update)
for 197 s. It restored the deployed UI (PID 3267). K3SysUi stayed present, and the lowest MemAvailable was
76.4 MB.

| | Panel (Cortex-A7) |
|---|---|
| 1:1 proof: frame 0 vs `heroimg.expected`, 4 captures | **exact (0 differing pixels)** |
| Cold init + first Home attach (file data evicted) | **243.8 + 49.5 = 293.3 ms** (target 150 ms, see §7) |
| Base inflate per frame, median / p90 | 10.1–11.8 / 33–66 ms |
| Filament mask inflate + copy, patch load | 1.1 / 2.4–3.9 ms, 1.3 / 3.2–3.9 ms |
| LVGL draw + flush per frame, median / p90 | 6.5–8.5 / 22–52 ms |
| Scrub (drag) presentation rate | 12.2–23.5 FPS at 30–51 % CPU |
| Intro: spin live / spin cached / reveal live / reveal cached | 13.3 / 7.6 / 8.5 / 8.4 FPS |
| Idle Home RSS, patched vs unpatched in the same hold | 30,240–31,088 vs 30,656 KiB (**−416 to +432 KiB**) |
| Peak RSS during the intro | 32,028 KiB |

- **The low intro and scrub rates come from the app, not the hero.** The design base rebuilds Home
  synchronously inside its periodic update (247–559 ms per pass), with LVGL handler passes up to 738 ms.
  The hero's own frame cost is about 11 ms inflate + 7 ms draw.
- **On the integ stack**, views are retained and only the changed Regions refresh. The intro is off there.
- **Reveal is the design-base default:** cached spin missed the 15 FPS bar.
- **Tap during the intro** (follow-up hold, about 20:00). A tap opened Filament on slot 2 and stopped the reveal:
  **278 ms** press → screen, **240 ms** release → screen. Both figures are on the design base, which rebuilds the
  screen and has no instant-nav. In the same hold the deployed UI was restored (PID 3392), and K3SysUi was
  present.
- **Cold attach, adapter vs old loader:**
  - Panel: 497 ms vs 270 ms, **one sample per arm, so inconclusive**.
  - Host, file data evicted: the median improved from 9.87 to 7.11 ms with the light on, and from 9.70 to
    8.07 ms with it off.
  - It needs a paired panel run (≥ 24 per arm) on the integ stack once the r5 Home port exists.
- **Captures:** `perf/final/design3d-home-printer-*.png` (rest on/off, white, red, drag, intro).

### Filament on the integ stack: panel scanout (Codex B, `integ3d/fil/evidence/panel-final/`)
The hold compared L8 + FRESH-DELTA (base) with L8 + FRESH-DELTA + `FILAMENT.diff` (candidate). Pixel time is
measured on the scanned-out KMS page with rp.py, the two arms interleaved. There are 24 samples per route and 48
per slot metric, per arm and mode. The fixture is an idle printer with an empty Files list. Times are
median / p95 ms.

| | Snapshots on (default): base → candidate | Snapshots off: base → candidate |
|---|---:|---:|
| **Home → Filament** (tab tap ≤ 60 ms p95) | 9.5 / 100.5 → **10.2 / 19.7** | 56.9 / 298.8 → 54.6 / 150.7 |
| **Files → Filament** | 9.8 / 30.3 → **8.3 / 18.8** | 53.5 / 119.1 → 55.9 / 98.9 |
| Slot tap → ring | 44.3 / 352.4 → **21.4 / 54.3** | 45.2 / 274.2 → 21.4 / 140.3 |
| Slot tap → ACE LED (pre-fix) | — → 48.9 / 289.6 | — → 47.0 / 163.9 |

- **The warm tab-entry target is met on the default path.** Instant-nav clears the bar. The retained root
  alone (snapshots off) is 99–151 ms p95. The 3D part's job is to keep the root and its snapshot cheap and
  valid.
- **Hidden colour change:** the first scanned-out Filament frame matched the updated ACE crop byte for byte.
- **Memory:** RSS rose 194 KiB with snapshots on and 210 KiB with them off. MemAvailable was 75.8 MB before,
  66.8 MB at the lowest sample, and 94.2 MB after.
- **Hold:** 6 min 24 s. It restored exactly one deployed `python main.py`, then released the lock.
- **The lead approved Filament for the r5 port.** There will be no confirmation hold: integ's post-r5 stack
  hold carries slot tap → ring + LED.
- **LED tail fix** (`integ3d/fil/FILAMENT-LED-DELTA.diff`, on top of the measured `FILAMENT.diff`; host proof
  only). Selection-only changes composite synchronously, so the ring and LED land in one frame. Colour and
  occupancy changes stay deferred. `snapshot_busy` is set while a composite is pending.
  - The root cause is still being traced. L8 already waits 2 s after the last touch before an idle capture,
    so "capture right after the tap" needs proof.
  - The lead's rule (no capture within ~600 ms of a frame, and none while the active view is busy) belongs in
    instant-nav's capture gate. It has been sent to that track.

### Filament on the integ stack, L8-pre-kms: host (Codex B, `integ3d/fil/REPORT.md`)
Native headless LVGL on WSL, L8 base vs L8 + `FILAMENT.diff`, 24 samples per arm. Times are median / p95 ms.

| | L8 base | L8 + Filament |
|---|---:|---:|
| First Filament prebuild inside `refresh_hidden()` | 2.44 | 5.26 |
| Warm hidden gate-colour refresh | 0.20 / 0.61 | 0.96 / 1.21 |
| Home → Filament attach, snapshots off | 2.91 / 4.00 | 2.23 / 3.40 |
| Files → Filament attach, snapshots off | 3.05 / 6.14 | 2.30 / 2.68 |
| Cached page submit (instant-nav) | 0.13 / 0.61 | 0.22 / 0.30 |
| Slot tap's `refresh_parts()` | 0.123 / 0.203 | 0.044 / 0.083 |

ACE update, full composite (v1) vs incremental dirty-rect (60 samples per transition type), median / p95 ms:

| Transition | v1 full | Incremental |
|---|---:|---:|
| LED | 1.61 / 2.20 | 0.54 / 0.90 |
| Colour | 1.60 / 2.18 | 0.61 / 0.88 |
| Occupancy | 1.61 / 2.95 | 0.78 / 1.46 |

- **Exactness:** 0 mismatches against the full composite over 600 random transitions, all 16 occupancy
  combinations and the 4 reference states.
- **Ordering:** the ring flushed before the LED on 24 of 24 taps.
- **Retained pixel data:** 897,196 B (base 412,160 + masks 72,876 + visible image 412,160).
- **Hidden gate-colour change:** after `refresh_hidden`, the first Filament snapshot is correct. If the tap
  comes *before* `refresh_hidden`, the snapshot is stale. That's an instant-nav hook gap (§7), routed to the
  lead.
- The panel scanout numbers (≤ 60 ms p95 target) come from Codex B's hold.

### Filament screen + ACE (Codex C, `filament_mock/REPORT.md`; panel run on ACE v3, same format as v4)

| | Panel (Cortex-A7) | Host |
|---|---|---|
| ACE composite per state change (40 warm changes) | **31.6 ms median / 104.5 ms p90** | 1.66 / 2.20 ms |
| Filament screen build, cold (first entry) | **471 ms** | |
| Filament screen build, warm (body / full render median) | **147 / 158 ms** | |
| RSS, isolated widget benchmark | −388 KiB (20,916 → 20,528 KiB) | +96 KiB |
| RSS, app Home → Filament | +44 KiB (26,236 → 26,280 KiB) | |
| MemAvailable before / after / lowest | 84.9 / 86.0 / 70.7 MB | |
| 1:1 proof: the 4 reference states on the panel vs `ace_preview` | **0 differing pixels** | 0 (v4) |

- **Composite time** includes the file reads and inflating the 412 KB base. The p90 tail is I/O and
  allocator noise, and the v4 base is smaller (63 KB vs 110 KB compressed).
- **A tap** costs about 180 ms in total (rebuild + composite). That's within one full-screen redraw on this
  panel (~7 fps, SPEC §7), and nothing animates.
- **Host v4 shots** (`filament_mock/host/`) match the masters in all 4 reference states, all 16 occupancy
  combinations and all 7 captures.
- **The owner's slots** came from a fixture palette (F2F2EE / 9EA6B4 / 212721 / empty), because the live
  Moonraker read differed at the time.
- **The all-empty full-screen capture** caught the previous frame (pre-repaint, marked). The isolated
  all-empty widget proof passed, and the capture guard now waits for the rendered view.

## 5. Evidence
- **Official photos vs our deliverables:** `evidence/refs_vs_renders.png`. Rows: S1 3/4 front-right, S1 rear
  with the filament hub, ACE Pro front loaded. The ACE row is the shipped 1× still, composited with the
  photo's spool colours (LVGL exact maths).
- **Stills (the printer alone, 384 spp, 1× / 2× / detail):** `project/model3d/renders/printer_hero_*`.
  - Shots: front-right (white filament), light off, red filament, nothing loaded, front-left, front,
    rear-right (hub).
  - Also `renders/ace_owner_slots.png` (the owner's slots, slot 1 selected).
- **Home frames:** `look/qa_printer_v2/contact_light_{on,off}.png`, all 72 angles with a red filament
  composited.
- **The filament cue:** `evidence/printer/filament_cue_f000.png` and `_f009.png`. Each is 1:1 plus a 3× zoom
  of the strand, for nothing loaded, the owner's three colours and four saturated colours, with the light
  on and off.
- **ACE:**
  - states (owner / photo colours + feeding LED / all empty / two empty + feeding LED):
    `evidence/ace/ace_states_1x.png`, `_2x_nearest.png`;
  - vs the official photo: `evidence/ace/ace_vs_official.png`;
  - review fixes: `evidence/ace/ace_v3_vs_v4_owner_2x.png`, `look/lk_sheet.png` (lid/spool A/B),
    `evidence/ace/ace_lid_v2_vs_v3.png`.
- **Filament screen:** host v4 in `filament_mock/host/`, panel (v3) in `filament_mock/panel/`, the 1:1
  proofs in `filament_mock/*/exactness.json`.
- **Home on the panel:** `perf/final/` (Codex A, §4).
- **Round r4 / r4.1 (2026-12-03):** in `evidence/r41/`:
  - `before_after_ready.png` and `before_after_r5home.png`: c52b0a1b vs r4.1 at f000/f036, light on/off, with
    a 3× display crop;
  - `status_states_preview.png`: every status face through the display layer at f000/f012/f066, light on/off;
  - `colour/`: the live B-3 sheet and metrics;
  - `fil_inbetween_sheet.png`;
  - `frame_qa/`.
  - Codex A's live proofs are in `integ3d/home/checks/display/<pack>/` and
    `evidence/printer/colour-acceptance/<pack>/`.
  - The ACE B-5 proof (Codex B) is in `evidence/ace-b5/`.

## 6. Integrate (the lead integrates; I never touched `project/app/` or the printer's app dir)

**Round r4.1 handoff (2026-12-03).** Ship these; they supersede c52b0a1b, 5c507c85 and 06b5baa9.

| What | Path | id / sha256 |
|---|---|---|
| Home hero pack | `project/model3d/device/kobra_printer/` → `<app>/hero/kobra_printer/` | pack_id `63aed96f15af30542b8431b8c878de7e6cf9e94ae288125f7e75346030a96a89`; manifest `a844018e…` |
| ACE pack (v5, B-5) | `project/model3d/device/ace/` → `<app>/assets/ace/` | pack_id `ce53f18d015ae8dd2257b34299b8ed52acaef4f1d40cb91fb1d9ee366e610b61`; manifest `13b81b21…` |
| Hero runtime | `integ3d/home/hero3d.py` | `6483480609fe…` |
| Display runtime | `integ3d/home/hero_display.py`, `libhero_display.so` (src `hero_display.c`) | **r4.2** `20cdf2c3…`, `344a4bf6…` (`06d9fe1e…`) unchanged |
| Status faces | `integ3d/home/status_faces/faces.bin`, `manifest.json` | **r4.3** `91cc95ba…` (same as r4.2), `75ea7a45…` (r4.2 manifest `90ae623e…`; r4.1 `01d37e11…`, `4982446d…`) |
| Contracts | `integ3d/home/HOOKS.md` (top-bar fallback: `display_status_text(status, compact=True)`), `DISPLAY-BAKE.md` | `ca150280…`, **r4.3** `0ee688e7…` |
| All of the above | `integ3d/home/SHA256SUMS` | **r4.3** `65310418…` |

**r4.3 status faces (walkthrough 2, n2).** Runout `BAD` → `WARN` (token only). It matches the app's amber runout; the icon
tells it apart from Paused. `faces.bin` and every other sample are byte-identical. 54/54 display checks pass. Evidence:
`integ3d/home/checks/display/63aed96f/faces-r43/`. The lead kept HEAT for Heating, and UX2 adopts HEAT in the app.

**r4.2 status faces (2026-12-03, lead follow-up on gap 5; faces only, pack 63aed96f unchanged).** At 1:1,
Printing 42 % and Heating read as one grey ring. Changes:
- Progress pen 8 → 14 px, with round caps.
- Track S3 → `S` 0x1c1f24. The manifest key `track` holds the track colour.
- Heating uses the new faces-local `HEAT` 0xff9038 and ignores the accent. It stays inside SPEC's reserved hue band and is distinct from `WARN`.
- Printing keeps the filament accent with the SILVER fallback, so it matches Home's bar. The lead confirmed this; no SPEC change.
- Ready, Paused, Error, Runout and Offline are byte-identical.

Codex A ran the checks:
- 54/54 pixel-exact host comparisons: the 42 original, 6 partial-heating at 150/210 = 71 %, and 6 blue-accent Printing.
- Boot 12/12, wake, retained Home, and the memory gates passed.
- Emulated A7 0.196 ms median, slowest variant 0.329 ms.
- faces.bin went from 734,832 to 743,919 B.

Evidence is in `integ3d/home/checks/display/63aed96f/faces-r42/`, the brief in `briefs/codex-a-faces-r42.md`, and the prototypes in `look-r4/faces-r42/`.
Bootscreen needs no change: their frames don't embed a face, and their live Ready face is byte-identical.

- Boot: the shared `perf/bootscreen/assets/hero.index` still points at c52b0a1b. Release packaging needs
  bootscreen's r4.1 re-bake (told directly).
- 5c507c85 was never handed over for integration (held after it failed the live B-3 check).

**Change of base (2026-12-02, 19:20, lead's ruling).** The integration target is now the speed sprint's integ
stack. The newest tip is `scratch/integ/stack/L8-pre-kms/app` (main.py sha256 `46b682ec…`; it has instant-nav,
startup, memory and moonclient). It already has retained
`View` roots, `Region` parts, idle prebuild, `refresh_hidden` and KMS, with instant-nav (cached snapshots,
flip) on top. 3D adds no retain system of its own.

- **Filament** (Codex B, `integ3d/fil/FILAMENT.diff` vs L8):
  - the layout from `FILAMENT-LAYOUT.md`, in L4b's primitives;
  - one AceWidget per retained root, with rows, detail, feed and dry as Regions;
  - in-place slot selection through one guarded handler;
  - an incremental dirty-rect ACE composite, synchronous on a hidden root and deferred on the active root.
    The hidden composite runs inside `refresh_parts()`, so FRESH's `View.snapshot_revision` bump
    re-snapshots it. A deferred composite that lands after the user leaves bumps the revision itself;
  - `ace_widget.py` takes the integ lifecycle API (`widget_event` / `delete_widgets`).
  - **`FILAMENT-LED-DELTA.diff` + `ace_widget.LED-DELTA.diff`** (Codex B, Sol-approved). These go on top of
    `FILAMENT.diff`:
    - A selection-only tap composites synchronously, so the ring and the bay LED land in one frame
      (24/24 on the host). Before this, the ring and LED showed up as two KMS pages.
    - `view.snapshot_busy = lambda: ace.pending` blocks capture while a deferred colour or occupancy
      composite is pending.

    I folded three more changes into the same delta: `presented()` now targets FRESH only (a revision bump;
    the `hidden_changed` fallback is gone), and review nits #14 and #15. I re-verified it on the host:
    `integ3d/fil/REPORT.md` "FRESH API fold". Both diffs apply to instant-nav's rebased NOFLASH trees with
    offsets only.
  - **`ace_widget.DARK-DELTA.diff`** (`91e0c6cf…`; walkthrough 2, n12; lead-approved; Codex B). It goes on top of
    the release widget, and the full file is `integ3d/fil/ace_widget.integrated-dark.py` `043479b2…`.
    - Change: spools with HSL lightness < 0.30 (the app's `DARK_RIM` test) get their recolour lifted by
      `+0x2c2e32`, so a Black spool no longer reads as an empty bay. There's no pack change: ACE stays `ce53f18d…`.
    - Proof: B-5 630 states plus 7 dark/boundary cases, 0 mismatches.
    - Cost: unchanged.
    - Evidence: `evidence/ace-dark/`. UX2 does not edit `ace_widget.py`.
- **Home (lead chose option (a)):** we deliver `integ3d/home/hero3d.py` on the integ lifecycle API, with the
  intro off (the sprint's no-entrance-cue rule; the live frame shows at once and matches the cached snapshot).
  We also deliver `integ3d/home/HOOKS.md`, which names the signals: Home active, modal open, dimmed, hidden
  tint, the snapshot rule, the attach/detach point and boot first present. Hidden tint means a retained part
  returns True, which bumps `View.snapshot_revision`. The snapshot rule is the `snapshot_busy` and
  `snapshot_key` providers. The integ track wires the attach when it ports Design r5. Codex A.
  - **HOOKS.md now targets the FRESH/HERO-HOOK API** that instant-nav is rebasing onto integ's NOFLASH tree
    (`perf/instant-nav/rebased/gate/`, base `integ/sprint-stack/L8-kms-idle-noflash-memgate-scaler`). The
    independent stack review found that HOOKS.md §4/§5 still told the porter to call `hidden_changed()` and
    to read `entry.damage`. FRESH removed both, so following the doc would have raised AttributeError. I
    rewrote both sections. Neither `hero3d.py` nor `hero_tint.py` uses either name.
  - **Review fixes in the adapter.**
    - Review #8: `detach()` now reaps the tint worker. It calls `terminate()` → `wait(0.2 s)` →
      `kill()` + `wait()`, so it leaves no zombie.
    - Review #12: the tint floor went from 60 to 68 MiB, above `kms_display`'s 67 MiB re-init guard. A tint
      job therefore never holds the memory that a KMS fallback recovery needs.
    - `check-host.sh` passes again on L8, and `check-tint-worker.py` now covers both changes.
  - **Delivered and checked on L8 `46b682ec`:** retained attach and delete on the real helpers, scrub and
    flick, worker resume and cancel, and 288 exact live-vs-cached comparisons. First attach reads only the
    current lamp's rest frame. Warm attach on the host is 16.5 ms.
  - **Missing hooks, routed to the lead:**
    1. the Design r5 printer slot (integ, r5 port);
    2. `SCREEN_UNLOADED` → `suspend()` (integ, r5 port);
    3. `mmu.filament` (+ `gate`, `gate_status`, `gate_color`) on every view. **Done** by moonclient,
       `perf/moonclient/PATCH-MMU-DELTA.diff`;
    4. a Home idle gate before capture, plus a snapshot freshness key `(frame, light, colour, assets)`.
       **Done** by instant-nav, `perf/instant-nav/PATCH-HERO-HOOK-DELTA.diff`: `View.snapshot_busy` and
       `View.snapshot_key`. The key holds the *desired* lamp and colour;
    5. the idle-return deadline. **Done** by the idle track, `perf/idle/PATCH-VIEWDEADLINE-DELTA.diff`:
       `View.wake_deadline` ← `hero.wake_deadline`. HOOKS.md has the exact contract.
  - **Boot handoff: merged** (`integ3d/home/BOOT-MERGE.md`, so the bootscreen track can retire
    `PATCH-HERO.diff`).
    - **API:** `adopt_boot_frame(receipt)` with a SHA-256 check of the decoded light-off frame;
      `release_boot_frame(resume=True)` steps 3 frames at the boot player's 125 ms period, then the 6 s idle
      dwell starts; `attach_home(root)` uses the shared `hero_layout`.
    - **Host checks:** on L8 the first Home frame matched all 384,000 RGB pixels in both of the boot team's
      capture modes. The pose held through the fade, and the KMS fixture kept fb0 intact until first scanout.
  - **`hero.wake_deadline()`: added.** It was checked on L8 + the idle delta (zero fuzz). There's no deadline
    during boot, drag, dim or a modal. A return that expired under a modal starts right after close +
    `request_update()`.
  - **Cold path:** deferring the worker-only imports cut a fresh-process import from 33.9 to 18.8 ms on the
    host.
- The design-base instructions below remain valid for `scratch/design/app` only. Steps 1–3 (assets and
  modules) are unchanged for either base.
- `scratch/design3d/ace_widget.py` now takes the integ lifecycle API (`widget_event` / `delete_widgets` as
  keywords). The design-base `INTEGRATE.diff` uses the previous widget, which is saved as `ace_widget.v1.py`.

1. **Home hero assets:** `project/model3d/device/kobra_printer/` → `<app>/hero/kobra_printer/`.
   `KOBRA_HERO_DIR` overrides the location.
2. **Home runtime:** `scratch/design3d/hero3d.py` + `hero_tint.py` → `<app>/`. The tint cache lives in
   `<app>/cache/hero/` (`KOBRA_CACHE` overrides). It keeps one colour at a time; finishing a new colour
   deletes the old one.
3. **ACE assets:** `project/model3d/device/ace/` → `<app>/assets/ace/`. `KOBRA_ACE_DIR` overrides the
   location.
4. **ACE widget:** `scratch/design3d/ace_widget.py` → `<app>/`.
5. **Code:** apply `scratch/design3d/INTEGRATE.diff` (Home + Filament, rebased by Codex A on the UI fix
   round's `main.py`/`moon.py`; the mtime is in `RUNTIME-REPORT.md` §4). The alternative is the two feature
   diffs in order: `PATCH.diff` (Home), then `filament_mock/PATCH.diff` (Filament). Both diffs also make the
   log and pid paths overridable (`KOBRA_LOG_PATH`, `KOBRA_PID_PATH`). The defaults stay
   `/tmp/kobra-ui.log` and `/tmp/kobra-ui-app.pid`.
6. **Fail-safe:** if either asset dir is missing or corrupt, Home shows its controls with no image and the
   Filament screen shows its rows with no ACE. Each logs one warning.
7. **Resident memory:**
   - hero: 2 × 575 KB frame banks + 2 × 2 filament-layer banks + one inflate buffer, allocated once;
   - ACE: one 412 KB composited image (+412 KB transient while recompositing).
   - Panel RSS: §4.

## 7. Remaining gaps (honest list)
**Round r4 / r4.1 (2026-12-03):**
- **The hero hasn't been seen on the panel this round.** Every number is from the host or emulated A7
  (Codex A). There was no panel hold. The 293 ms panel cold start is the historical figure; on the host,
  cold attach went from 7.7 to 8.8–8.9 ms vs c52b0a1b.
- **B-3 is gated at f000/f036 only.** At other angles the mean ΔE stays ≥ 16.4, but p10 dips to 9–13 where
  the strand is seen end-on (white f018/f027, black f054/f063).
- **The empty tube's glow is a stylised emission,** not light transport: an even, camera-seen far-wall glow.
  It reads as the milky tube it replaced. Not every bounce sees it, by design.
- **The printer display is visible on 36/72 frames** (f000–f023, f060–f071). On the rest it faces away and
  the status moves to the Home top bar (Codex A's fallback).
- **The Printing face's 42 % arc (SILVER on an S3 track) reads, but softly, at 1:1 on the hero.** It's a
  candidate for a brighter arc if the owner wants it bolder.
- **The ACE lid's side edges read 146–152** in rows 60–85 (highlight edges, not the band). The band itself
  is ≤ 97.
- **Stills weren't re-rendered** for studio r4. `render_stills.py` is wired; it needs about 30 min of GPU.
- **Bootscreen:** the shared boot index (`perf/bootscreen/assets/hero.index`) still points at c52b0a1b,
  whose screen showed a baked UI. The r4.1 base has a dark screen plus the display layer, so the boot frames
  need a re-bake (bootscreen has been told).

**Earlier rounds:**
- **Instant-nav can submit a stale cached page.** If a hidden tab's data changes and the user taps the rail
  before `refresh_hidden` has run for it, the cached page is out of date. The cause is that L8's
  `show_view()` submits the cached page before `refresh_parts()`, and `prepare_snapshot()` refreshes only the
  labels. Codex B reproduced it on the host for Filament, but it affects every tab. It has been routed to the
  instant-nav owner through the lead. 3D didn't patch it. **Fixed by instant-nav:**
  `scratch/perf/instant-nav/PATCH-FRESH-DELTA.diff` on L8. The repro fails on L8 and passes with the delta.
  Both arms of the Filament panel hold use L8 + this delta. `FILAMENT.diff` stacks on top with an offset only.
- **Not ours, and the fixes belong in other tracks' layers** (found by the independent stack review):
  - **#1, fx60's layer.** While fx60's pipelined transition pauses flushes, any `lv.refr_now()` loses its
    area. hero3d (`_step`, `after_refresh`) and the ACE `present_pending(flush_input=True)` both call it.
    The review's fix, `_paused → _redraw = True` in `flush`, belongs to fx60. The default `cut` transition
    is unaffected.
  - **#8, bootscreen's code.** `BootReveal` uses raw `add_event_cb` and `obj.delete()`, which bypass
    `widget_event` / `delete_widgets`.
- **The NOFLASH rebase is still in progress.** HOOKS.md §4/§5 anchor to instant-nav's
  `perf/instant-nav/rebased/gate/` as of 20:22. The names are the contract, but line numbers may move. That
  tree doesn't carry VIEWDEADLINE or MMU yet.
- **The LED delta has host proof only,** and its A7 composite cost is an estimate (about 7–10 ms). Per the
  lead, integ's post-r5 stack hold will measure slot tap → ring + LED on the panel.
- **Hero cold init + attach is 293 ms against a 150 ms target.** Codex A is profiling it and cutting it while
  adapting the module: only the current light variant's rest frame at attach, and lazy per-frame manifest
  entries. On the integ stack this cost lands in startup (cold start ≤ 4 s), not in tab taps.
- **Hero scrub is 12–23 FPS** on the design base, which rebuilds the screen every update. It hasn't been
  measured on the integ stack yet. If it stays below ~30 FPS there, the lever is a small ring of decoded
  neighbour frames (about 4 MB) filled in idle time. That needs a decision before anyone builds it.
- **The filament cue is subtle by physics** (§1). White and light grey are nearly invisible in the tube.
- **One render size for the ACE.** A smaller ACE in the slot-picker dialog would need its own render (about
  4 min). It isn't needed for the owner's request.
- **Fine detail that doesn't show at panel size is still simplified:** cable-chain links, wiring, label
  text, connectors. The wordmark is Century Gothic Bold, not Anycubic's stencil logotype.
- **The gantry rails read slightly brownish** at panel size.
- **The additive tint is display-space.** Saturated colours come out a little brighter than a true render.
  On white filament, LVGL saturates before coverage, so highlights are a touch dull.
- **The studio look is a product shot** (black seamless, light-linked feed tubes), not the owner's room.
- **Two UI-component issues, outside this track (sent to the lead for the UI design lead):**
  - **Home chip.** The 168-px chip truncates "In toolhead" to "In toolh…": Inter SemiBold 18 is 97 px
    against 92 available (`perf/printer-sample/chip-fit.json`). The proposed copy is "Loaded" (65 px).
  - **Dry button.** On the Filament "Dry 4 h" button, the glyph collides with long sub-labels
    ("45° · PLA+PETG+ABS"). That lives in `button()`.

## 8. Who did what
- **Design lead (me, Claude Opus):**
  - every look and layout decision;
  - the printer-only scene, filament strand and its look, the re-frame and the hero geometry;
  - `render_ace.py`, the LED/halo design, the Filament-screen layout;
  - `pack_device.py`, `render_stills.py`, `composite.py`, `build_all.sh`;
  - the straight-alpha fix, the QA, the stills and the evidence;
  - the reviews of the agents' code; this report and the model3d README.
- **Codex A (GPT-6.2 Sol):**
  - `hero3d.py` + `hero_tint.py`: the printer pack with the filament layer, the MMU colour wiring,
    manifest-only start-up, the deferred intro and readahead;
  - all Home panel sessions and measurements (`RUNTIME-REPORT.md`).
  - On the integ stack (`integ3d/home/`): the lifecycle-API adapter, the boot-handoff merge,
    `wake_deadline()`, the cold-import cut, and the Home panel holds. No printer access after its hold
    consumed Codex B's FIFO line.
- **Codex B (GPT-6.2 Sol), integ round** (`integ3d/fil/`):
  - the incremental, integ-API `ace_widget.py` and `FILAMENT.diff` against L8;
  - the stale-snapshot repro that led to instant-nav's FRESH delta;
  - the panel hold, with scanout pixel time: Filament 19.7 / 18.8 ms p95 with snapshots on;
  - the queue-tooling fixes;
  - the LED delta and its root-cause trace.
- **Design lead, integ round:** the plan, the review and steering of both agents, the HOOKS.md contracts and
  their FRESH migration, the FRESH-API fold, review fixes #8, #12, #14 and #15, and the host re-verification.
- **Codex C (GPT-6.2 Sol):** `ace_widget.py`, the Filament-screen mock (`proto_fil/`), host and panel
  screenshots and measurements (`filament_mock/`).
- **Round r4 / r4.1 (2026-12-03):**
  - **Me:**
    - the r4 audit; studio r4 (`kobra/studio.py`); the AR display cover and its glare QA;
    - the display bake (gain + exact uv) in `render_turntable.py` / `pack_device.py`;
    - the B-3 strand look, the r4.1 fix (even far-wall glow, minimal-alpha patch) and the 15-config live-checker
      iteration;
    - the ACE v5 look for B-5; the face design-review changes;
    - this report and the README.
  - **Codex A:**
    - the status faces (`status_faces/`), `hero_display.py` + `libhero_display.so`, and the top-bar fallback;
    - `check-colour.py` and its LVGL tint parity;
    - the live B-3 runs (which caught the r4 failure);
    - the real-layer 42-case display proof, lean mode, budgets, boot and memory gates.
  - **Codex B:** the ACE B-5 proof on the L17.2 host build: 630 states with 0 mismatches, 1:1 sheets, costs.
- **Earlier this day:** Codex B (GPT-6.2 Sol) did the Windows / Blender 5.3 / OptiX port (`port/PORT.md`).
  Codex A ran the frame-format benchmark.

---

## Appendix: the combo hero (earlier on 2026-12-02, superseded for Home)
The look-dev, post pipeline and review fixes below carry over unchanged to both new assets.

- **Audit of v1** (`audit/before/`):
  - rendered at 1× and soft;
  - the white toolhead clipped;
  - the glass didn't read and the light-off door was a black hole;
  - flat CG plastic, flat filament bands;
  - a hard-cut floor reflection, banding;
  - only 48 of 72 frames with no manifest;
  - 304 × 404; Mac-only fonts.
- **Look-dev v2** (`kobra/look.py`):
  - real-object materials (brushed/bead-blast grain, anodised parts, wound-filament sheen);
  - a glossy-only sheen card for the smoked glass;
  - chamber fills 5.5/3.5 W;
  - an elliptical floor pool (frame edges exactly #000 at every angle);
  - Century Gothic wordmark.
- **Post** (`post.py`):
  - 3× supersampling, Lanczos-3 in display space, unsharp σ 0.8/0.25/1.5-LSB;
  - a hue-preserving highlight shoulder (knee 0.72, peak 216/255), so nothing in the hero outshines the
    white Print button;
  - a static dark-only TPDF dither, a toe to #000;
  - a bottom fade ending at frame row 418.
- **Review r1:**
  - H1 empty slots → empty-bay patches by run;
  - H5 light on/off sets;
  - H7 the fade ending by y 470;
  - highlights ≤ #d8dbe0;
  - our Home on the printer's own screen texture;
  - composite once per colour change (tint cache);
  - pause under a modal.
- **Frame format** (panel benchmark, `RUNTIME-REPORT.md` §1): XRGB8888 + zlib inflated into two fixed
  banks; a8-zlib masks expanded into pre-filled ARGB8888. PNG decode was 30 ms median / 176 ms p90 and
  grew RSS. RGB565 dithering changed 61–66 % of pixels.
- **Motion** (`hero3d.py`):
  - rest on frame 0;
  - one 360° intro (4.2 s, cubic in-out);
  - a 45° rotate-in on wake (1.1 s);
  - drag at 7 px per 5° frame after an 8-px slop;
  - flick 280 ms + a 220 ms spring settle;
  - return to rest after 6 s idle;
  - never animates while dimmed, off Home, printing or under a modal.
