# Senior design review, round 4 (sign-off gate): Kobra S1 screen, prototype r5 + 3D + boot

Reviewer: independent senior product/visual designer (report only). Date: 2026-12-02.

Inputs:
- The round-3 review (`review/design-r3/REVIEW.md`).
- `design/REPORT.md`, `APPLY.md` and `SPEC.md`.
- `design/after-proto/README.md`.
- All 82 headless `design/after-host/r5-*` frames, each viewed at 1:1.
- The 3D track: `design3d/REPORT.md`, `design3d/evidence/` (refs_vs_renders, printer/filament_cue, ace/*,
  host/*), `design3d/integ3d/home/checks/*/live-on-f000.png`, `design3d/integ3d/fil/REPORT.md` with
  `evidence/fresh/filament.png`, and `design3d/filament_mock/host/*`.
- The boot track: `perf/bootscreen/REPORT.md`, `panel/*.png` and `preview/*.png`.

Pixel samples and nearest-neighbour crops were made in WSL with a throwaway sampler. Nothing in the tree was
modified.

## 1. Verdict: **NOT YET**

**The r5 UI is at sign-off-with-nits quality.** Every round-3 finding landed, 15 of 16 fully, and the residue is P2.
This round adds no regression on the screens themselves.

**What doesn't exist yet is the product the owner described.** No single build, and no frame, shows all of
these together:
- the r5 visual system;
- the printer-alone Home hero in its filament colour;
- the ACE on the Filament screen;
- the boot handoff.

The pieces live on three tracks, and two of them disagree visually. On top of that, the r5 physical-panel
captures the README links don't exist.

### Blocking items

| # | Item | Fix, in one line | Frames |
|---|---|---|---|
| **B-1 (P0)** | No converged build; two visual systems ship side by side | Re-skin `FILAMENT.diff` to r5 (spec = `filament_mock/host/06-printing.png`). Swap the printer-only pack into r5 Home. Capture the full matrix on that one build. | `r5-02/35/54/63/65`, `r5-19/60/67`, `integ3d/fil/evidence/fresh/filament.png` |
| **B-2 (P0)** | The r5 physical-panel frames are missing | Run the panel capture, on the B-1 build, and commit the PNGs the README links | `after-proto/README.md` round-5 table; `design/evidence/r5-panel.log` (ends 20:40, still waiting in the FIFO) |
| **B-3 (P1)** | The Home hero doesn't show the filament colour at panel scale | Make the strand readable at 1:1 (spec in P1-1), or get the owner's explicit OK on "subtle" | `integ3d/home/checks/E53935/live-on-f000.png` vs `FFFFFF/…`; `evidence/printer/filament_cue_f000.png` |
| **B-4 (P1)** | Boot and the app's own startup/offline screens use two different compositions | The app's Startup and Offline screens adopt the boot layout. The hero never moves between boot and Home. | `perf/bootscreen/preview/01-starting.png`, `04-offline.png` vs `r5-01`, `r5-47`, `r5-48`, `r5-49` |
| **B-5 (P1)** | ACE spools read as flat colour slabs behind fog; the selected bay barely reads | Spool flange edges plus a winding sheen; remove streak and label artefacts; stronger LED halo (spec in P1-3) | `integ3d/fil/evidence/fresh/filament.png` x 120–450, y 110–350; `evidence/ace/ace_states_2x_nearest.png` |

Once B-1…B-5 are fixed and re-captured on the panel, I expect **SIGN-OFF WITH NITS** without another full pass
(re-capture list in §5).

Ranks are the same as previous rounds:
- **P0** = looks broken, misleads, or the gate can't be judged;
- **P1** = breaks the system or is clearly below the owner's bar;
- **P2** = polish.

---

## 2. Round-3 findings: status on r5 (headless frames; panel frames missing, see B-2)

| # | Finding | Status | Evidence |
|---|---|---|---|
| P0-1 | Offline top bar "41°reconnecting" | **FIXED** | `r5-48`, `r5-49`: `OFFLINE` overline in `TX3` at x 16, baseline y 40. The stale 23°/41° readings keep their own columns, and the clock column is empty. Background is `#000000` (sampled at 20,32). The runner reports a 19 px minimum gap. |
| P1-1 | Black Files dot reads as the hollow "problem" ring | **FIXED** (meaning), with a residual | Problem chips now lead with glyphs: red `circle-alert` "No ABS/PETG loaded" (`r5-04`, `r5-07`) and amber `triangle-alert` "Shared slot 3" / "Slot 2 isn’t PETG" (`r5-58`, `r5-52`). A ring no longer means "problem". The dark dot is a black fill (`#070809` at the centre) with a silver rim (`#757a80`) and a winding (`r5-04`, `r5-81` at 151,218). Residual: at 12 px it renders as a bullseye "◎" → **P2-1**. |
| P1-2 | Yellow or orange accent looks the same as `WARN` | **FIXED** | `r5-65/66/67` (yellow) and `r5-68/69/70` (orange): silver outline and silver "● Feeding". The spool bitmap keeps its true colour. Black is checked in `r5-71/72/73`. The ACE mock (`filament_mock/host/06-printing.png`) is fixed too. |
| P2-1 | Overline-to-name gaps | **FIXED** | `r5-29` (HEATING) and `r5-30` (STARTING): the name sits at x 132, with the STARTING gap ≈ 17. `r5-42` and `r5-44` flow. |
| P2-2 | ASCII apostrophes | **FIXED** | `r5-48` "printer’s / isn’t", `r5-28` "didn’t", `r5-46` "printer’s", `r5-58` "isn’t". The owner filename in `r5-79` is kept as written, which is correct. Nit: the truncated raw text in `r5-46` ends "overheating,..." (see nits). |
| P2-3 | Icon-less busy faces left-aligned | **FIXED** | `r5-60`, `r5-21`, `r5-54`, `r5-61`: both lines are centred on the button axis. |
| P2-4 | Progress bar full while feeding | **FIXED** | `r5-60` underline ≈ 51 % at feed start; `r5-77` holds at the 95 % cap; `r5-78` drops the bar. Residual wording mismatch → **P2-3**. |
| P2-5 | 3–4 tools fall back to a one-line meta string | **FIXED** | `r5-55` and `r5-80` keep the trio with label baselines at y 220. Residual crowding under a 2-line title → **P2-4**. |
| P2-6 | Mid-sentence breaks; CJK orphan | **FIXED** on the cited frames | `r5-14` puts one sentence per line. `r5-04`/`r5-52` break as "打印机外壳连接 / 支架加强版 V25". The same rule is **not** applied to the runout note in `r5-57` → **P2-2**. |
| P2-7 | "Starting" shown three times on Home | **FIXED** | `r5-54` "Heating bed / 41° → 60°", `r5-75` "Leveling", `r5-76` "Loading filament". |
| P2-8 | Runout action showed "Slot 2 · Black" | **FIXED** | `r5-57`: the Filament button reads "Slot 2 · ran out" in `WARN`, matching the FILAMENT block. |
| P2-9 | Disabled primary renamed "Printer busy" | **FIXED** | `r5-40`: play icon and "Start print / after the current print", all in `TXOFF`. |
| P2-10 | Idle loaded chip lost the colour name | **FIXED** | `r5-63`: "PLA / ● Black". |
| P2-11 | SPEC type table vs redlines | **FIXED** | `SPEC.md:86` assigns `TITLE` to in-page empty states (`r5-16`, `r5-17`, `r5-18`). |

### Round-3 §4 (3D/ACE preconditions)

| # | Item | Status | Evidence |
|---|---|---|---|
| 4.1 | ACE backdrop box not pure black | **FIXED** | `integ3d/fil/evidence/fresh/filament.png` and `06-printing.png` sample `#000000` at x 105/110/476, so the box edge is gone. |
| 4.2 | ACE materials don't match the printer (milky lid, flat spools) | **PARTLY** | The lid haze is lower and the backdrop is fixed. The spools are still flat slabs with no flanges, and the vertical streaks read as cracks → **B-5 / P1-3**. |
| 4.3 | Yellow accent = WARN | **FIXED** | `06-printing.png`, slot 2 row |
| 4.4 | "Slot 2 · feeding" copy | **FIXED** | `06-printing.png` "● Feeding" |
| 4.5 | ACE on top of the printer on Home | **FIXED in the 3D track, NOT FIXED in the sign-off frames** | The printer-only hero exists: `integ3d/home/checks/*/live-on-f000.png`, `perf/bootscreen/preview/10-home-ready-normal.png`. But every r5 Home frame (`r5-02`, `09`, `18`, `35`, `51`, `54`, `61`, `63`, `65`, `68`, `71`, `75`, `76`) still shows the superseded combo render with the ACE on top → **B-1**. |

### Round-3 §6 (premium list)

| # | Item | Status |
|---|---|---|
| 1–3 | Punctuation, overline column, honest busy states, skeleton | Done (`r5-53`'s skeleton is clean). |
| 4 | One lighting language | Not demonstrable until B-1 puts the printer and the ACE in the same build. They share a rig per the 3D REPORT, but the ACE still reads foggier (B-5). |
| 5 | Bake-time dither | Done for the hero and ACE packs (`dither6`); deferred for thumbnails (fine, see §4). |

---

## 3. New findings

### P0

**P0-1 · One product, one visual system: not yet true (B-1).**

What exists today:

| Build | What it shows | Frames |
|---|---|---|
| r5 design prototype | Lucide outline rail, glyph top bar, shaded spool bitmaps, US English. **Combo hero on Home; no ACE on Filament.** | `r5-02`, `r5-19` |
| integ L8 + `FILAMENT.diff` | **ACE on Filament, but the pre-r5 visual system** (list below) | `integ3d/fil/evidence/fresh/filament.png` |
| r5 Home + printer-only hero | Exists only as host checks | `integ3d/home/checks/E53935/live-on-f000.png`, boot preview `08`–`10` |

How the integ L8 Filament screen differs from r5:
- filled Material-style rail icons;
- text readings "Nozzle 0° Bed 0°" instead of the glyph readings;
- concentric-ring spool glyphs instead of the shaded spool bitmaps;
- UK "Grey" (r5 uses "Gray");
- a different Light pill, which sits 4 px higher.

Put next to r5, it looks like a different product.

**Fix:**
1. **Base:** apply `design/app/PATCH.diff` (r5) to the integ stack that ships (L8 + FRESH + HERO-HOOK + NICE + boot).
2. **Home:** in that tree, drop the combo still and attach `hero3d.py` with the printer-only pack `c52b0a1b…`.
   - Keep `HOME_HERO_RECT` (104, 52, 336, 428) and the 344-wide right column at x 440. That's already the
     r5 Home in `integ3d/home/checks`.
   - Re-flow the 168-wide chips as in that check.
3. **Filament:** re-skin `FILAMENT.diff`'s view to the mock, which already uses r5 tokens
   (`filament_mock/host/06-printing.png`):
   - Lucide rail and top-bar glyphs;
   - `S` rows 296 × 64 at x 488, with shaded 28-px spool bitmaps;
   - "● Feeding" in silver, "Gray";
   - the action row at y 392 with Load / Unload / Dry.
   - Keep the L8 widget/region plumbing as is. Only the view code changes.
4. **Guard:** add a runner check that rail icons, top-bar readings and spool glyphs are byte-identical across
   Home, Files, Filament, Controls and Settings, so the systems can't drift again.
5. **Capture:** re-capture the matrix on this build (§5).

**P0-2 · The r5 panel captures are missing (B-2).** The README's round-5 table links 23 physical frames
(`after-proto/r5-04-files.png` … `r5-73-…`). None of them exist in `design/after-proto/`; only the r1–r4 files
are there. `design/evidence/r5-panel.log` ends at 20:40 with the ticket still queued. `r5-host-panel.log` is a
host rehearsal.

This matters on this product:
- The glass is RGB666 and the dark-dot, `TX3` and hero-dither judgements depend on it.
- Round 3 measured surfaces on panel frames; I can only confirm r5 headless.

**Fix:** capture on the B-1 build (not on the r5 prototype, or it will have to be redone). Either replace the
README's physical column with real files, or mark it "pending". The README should never link files that don't
exist.

### P1

**P1-1 · The hero's "real filament colour" isn't visible at panel scale (B-3).**

**Evidence:**
- `integ3d/home/checks/E53935/live-on-f000.png` vs `FFFFFF/live-on-f000.png`, crop x 110–340, y 100–260 at 3×:
  the only difference is a faint pink cast on a roughly 2-px arc above the smoked top.
- At 1:1 on the full frame, red and white are indistinguishable. The orange on the toolhead is the printer's
  own trim, not filament.
- `evidence/printer/filament_cue_f000.png` shows the same for green, blue and orange (light off is weaker still).
- The 3D REPORT states it plainly: mask peak ≈ 100–110/255, "a confirming detail".

The owner's bar says *"a 3D hero showing the printer alone in its real filament colour"*. As built, the colour
comes from the chip, not from the hero.

**Fix:** pick one, and get the owner's decision in writing.
- **(a) Make the cue legible.** The tube above the top cover is outside the smoked glass in this camera, so it
  can carry the colour honestly. PTFE is translucent, and filament colour reads through it clearly in real
  photos.
  - Render that segment with PTFE transmission ≈ 0.9 and haze ≤ 0.05.
  - Raise the strand mask peak to ≥ 200/255, with a strand width ≥ 2 px at panel scale.
  - Continue the strand down through the toolhead's inlet, which is visible in f000, so the colour reaches
    the hot end.
  - **Acceptance:** a 1:1 sheet of f000 and f036 for empty, white, black, red, blue, green and orange. Each must
    be distinguishable from the empty tube by eye on the panel; target ΔE00 ≥ 15 on the strand's core pixels.
- **(b) Owner accepts the subtle cue,** with the chip carrying the colour. In that case, record it in
  PRODUCT-BAR.md so it stops reading as a miss.

**P1-2 · Boot → app waiting states use two compositions and two vocabularies (B-4).**

**What happens:**
- The boot player puts the printer at `HOME_HERO_RECT` with a right-column status at x 456 (`preview/01`, `02`,
  `04`; `panel/connecting.png`, `panel/handoff.png`).
- Home then keeps the hero in place, which is good (`preview/08`–`10`).
- But the app's own Startup (`r5-01`, `r5-47`) and Offline (`r5-48`, `r5-49`) screens are a centred glyph plus
  text with **no hero**. Per the boot REPORT, a warm restart with delayed status "reaches Offline past that
  deadline". So the printer that was standing on screen vanishes and the text jumps to the centre.

**Two "Starting up…" screens with different copy and glyphs:**
- boot: "Starting up…" with the **Wi-Fi** glyph;
- app: "Starting up… / The printer firmware is getting ready." with a **spool** glyph.

**Fix:**
- Give Startup and Offline the boot composition:
  - the hero at (104, 52, 336, 428), held at the boot's last frame;
  - a 24-px state glyph plus `TITLE` at x 456, baseline ≈ y 220;
  - a `BODY TX2` sub-line at +32;
  - the 4-px bar at y 276, x 456–768, **only for measurable progress**.
- On `r5-49`, the recovery actions go to the right column: two rows at x 440–784 using the Home button
  geometry, with Reboot "Hold 1 s" as the second row.
- Glyph per phase:
  - `wifi` only for the Wi-Fi phases;
  - `loader-circle` (static, at the Motion pulse amplitude) for "Starting up…" and "Loading…";
  - `unplug` for printer-unreachable.
- One vocabulary: "Starting up…" → "Connecting to Wi-Fi / <SSID>" → "Connecting to the printer…" → Home.
- Re-capture `r5-01`, `r5-47`, `r5-48`, `r5-49` and the boot `panel/*` set on the B-1 build.

**P1-3 · ACE spools read as flat slabs behind fog; selection doesn't read on the object (B-5).**

**Evidence:**
- Crop `integ3d/fil/evidence/fresh/filament.png` at x 120–450, y 110–350, at 2×.
- With the owner's palette (white, grey, charcoal), the spools are soft vertical bands with no visible flanges
  or hub.
- The vertical "winding streaks" read as cracks.
- Spool 1 carries a smeared label ghost.
- The lid's top band is still a bright horizontal bar across all four bays.
- The selected bay's LED (slot 1) is a few pixels of glow, so the "ring and LED change together" idea is
  invisible on the render.
- Compare `refs_vs_renders.png` (bottom row): the official photo has crisp dark flanges between colour bodies
  and a horizontal sheen on the windings.

**Fix (`render_ace.py`, then rebake):**
1. **Flanges:** model or expose them as a 2–3 px dark band at each spool side, with a 1-px specular edge on the
   key side.
2. **Sheen:** windings get anisotropic roughness along the winding direction, so the front view shows a soft
   horizontal highlight band about 30 % down the spool.
3. **Streaks:** replace the ±10 % axial streak noise with fine horizontal banding at ≤ ±4 %.
4. **Label ghost:** remove the slot-1 label.
5. **Lid:** cap the lid top-band peak at ≈ 120/255 (now ≈ 175), so it stops competing.
6. **LED:** raise the selected-bay LED halo to peak 0.7, σ 10 px, and add a 2-px lit lip under the bay, so
   selection reads at 1:1 from 60 cm.
7. **Acceptance:** with white/grey/charcoal/empty, each bay identifiable by colour and occupancy at 1:1, and the
   selected bay identifiable with the rows covered.

### P2

| # | Frames · area | What's wrong | Fix |
|---|---|---|---|
| P2-1 | `r5-04`, `r5-07`, `r5-81` tile 1 chip dot (x 145–158, y 211–225); `r5-74` four dark dots | At 12 px, black fill + rim + inner winding renders as a bullseye "◎" (or "CCCO" when overlapped in `r5-74`). It's a different glyph shape from every other dot, so it reads as a symbol, not a colour. | Drop the inner winding below 16 px: black fill + 1.5-px `DARK_RIM` only. Keep the winding on spool bitmaps ≥ 24 px. With problem chips now on glyphs, a rimmed black disc is unambiguous. |
| P2-2 | `r5-57` note y 238–278 | The runout note still breaks mid-sentence ("Load a new spool into / the ACE, then tap Resume."), against the P2-6 rule. | "Slot 2 ran out of filament." / "Load a new spool, then tap Resume." Apply the one-sentence-per-line rule to every multi-sentence status note via the shared helper, not per string. |
| P2-3 | `r5-60`, `r5-77`, `r5-82` tile status vs detail | Three state words for one operation: tile "Loading…", detail "Feeding…", button "Loading slot 2…". | The tile status mirrors the live phase: "Heating…" → "Feeding…". The button stays "Loading slot 2…". |
| P2-4 | `r5-80` x 392–784, y 64–160 | When the title wraps to 2 lines, the "Tap a row…" hint sits about 6 px under the descenders. With a 1-line title it's about 36 px (`r5-55`). | When the title wraps, drop the hint; the row chevrons already say it. Trio baselines stay at y 220. |
| P2-5 | `r5-26` | A red-bordered fault modal for a precondition on controls that are already disabled with an inline reason ("Not homed / Home first to move"). It also shows the raw "Must home axis first" and a log path. | A tap on a disabled jog pulses "Home all" (Motion's 3-px outline flash, 2 cycles), with no modal. If a modal stays, make it neutral with no red tint, and drop the raw line and log path. Reserve red for faults. |
| P2-6 | `r5-27`, `r5-39` About card | "Firmware ?" and a bare "?" under Rinkhals look broken. | Read the versions from Moonraker. If they're unavailable, use "Version unknown" in `TX3`. Never show a bare "?". |
| P2-7 | Boot `panel/handoff.png` "Loading…"; `preview/04-offline.png` | The Loading bar is drawn full-width while still loading. "Still looking for Wi-Fi." has a trailing period no other headline uses. "You can use the printer offline." promises something the screen offers no control for. | Indeterminate phases: a 96-px sweep segment on the Motion curve, or no bar. Headline: "Still looking for Wi-Fi". Sub: "The screen will open without it in a moment." (or add the action). |
| P2-8 | Boot `preview/10-home-ready-normal.png` vs `integ3d/home/checks/*/live-on-f000.png` | Home parks on the boot's last angle (frame 17, door turned away, toolhead hidden) instead of the canonical front three-quarter. | At the idle deadline, ease the shorter way round to f000 (≤ 1 s, Motion curve). Or phase the boot spin so that it lands on f000 at handoff. |
| P2-9 | `r5-41` | "Paused on the screen." is odd English. | "You paused the print." (or "Paused from this screen."). Amber stays: a user pause still needs attention. |
| P2-10 | `r5-50` | "This screen hit a problem" is casual, and the 1-line card leaves about 200 px of void. | "The screen app restarted after an error" / "The printer is fine and any print continues." Size the card to its content, with the actions at y 392 as now. |

### Nits (none blocking)

- **`r5-46`:** the truncated raw text ends with an ASCII "...". When the UI truncates, use "…" (U+2026), like
  everywhere else. The raw string itself ("MCU mcu shutdown") is Klipper's and can stay.
- **Filament tile selection rings:**
  - The selected and loading tile uses the white `TX` ring (`r5-60`); the feeding tile uses the silver accent
    ring (`r5-67`). The grammar is right, but the two whites sit close.
  - Consider the accent ring only while the ACE is actually moving filament.
- **`r5-27` Storage "986.8 GB free":** check that the live data path reports the printer's actual volume. The
  number is implausible for the S1's eMMC, so it's probably the fixture.
- **QR blocks** (`r5-45`, `r5-46`): pure `#ffffff` squares are the brightest thing on a dark screen. A `TX`
  (#f0f1f3) quiet zone is still scannable and less glaring.

---

## 4. Fresh whole-product pass: what's clean

- **Hierarchy and rhythm:**
  - M 16 / G 8 / ACT_Y 392 hold on every r5 frame I checked.
  - Print, Paused, Done and Stopped share one HERO / overline / sub / bar / action skeleton.
  - The top bar is stable across all states, offline included.
- **Typography:**
  - One Inter family at 8 instances; the HERO small units are correct.
  - Curly punctuation, true minus (`r5-24`), and CJK on the Latin baseline (`r5-52`).
- **Colour on 6-bit:**
  - Surfaces stay distinct; the hero and ACE fields are true `#000`.
  - The severity split is consistent everywhere: red blocks (`r5-13`, `r5-07`); amber overrides or needs
    attention (`r5-14`, `r5-58`, `r5-57`); green confirms (`r5-10`, `r5-43`).
  - The reserved-hue clamp now protects amber.
- **Icons:**
  - One Lucide family at consistent stroke weight; the nozzle and spool marks are crisp at 1:1 in r5.
  - The exception is the integ L8 Filament screen, covered by P0-1.
- **Thumbnails:**
  - Crisp and cropped to the object; dark plates are legible (`r5-10`, `r5-42`).
  - `image-off` is correct (`r5-04` tile 5); the skeleton loads cleanly (`r5-53`).
- **3D printer hero vs reference:**
  - `refs_vs_renders.png` and `integ3d/home/checks/*/live-on-f000.png`: an honest product shot.
  - Correct aluminium frame radii and highlights, the smoked door with legible logo, the orange toolhead base,
    and the hinged screen.
  - Light-off reads as a believable dark chamber, and the floor reflection fades to black above the bottom
    edge.
  - The body is a touch darker than Anycubic's studio silver. That's right against a black UI. Only the
    filament cue (P1-1) misses the bar.
- **State coverage:**
  - offline (`r5-48/49`), startup (`r5-01/47`);
  - printing, paused, runout (`r5-31`, `r5-41`, `r5-57`), done, cooled, stopped (`r5-42/43/44`);
  - print failed, controller stopped, screen error (`r5-45/46/50`);
  - empty Files/Home, file gone (`r5-16/17/18`), empty slot (`r5-20`), busy start (`r5-40`);
  - the heating, leveling and loading phases (`r5-54/75/76`).
  - Coverage is complete. The only gaps are the compositional mismatch with boot (P1-2) and the copy items
    above.
- **Dialogs and holds:** a uniform scrim with a frozen background (`r5-11`, `r5-26`, `r5-28`, `r5-32`), and the
  hold underlines in `r5-12`, `r5-15` and `r5-33`.

## 5. Re-capture list for sign-off (all on the B-1 build, physical panel)

- **Integration (B-1, B-3):**
  - Home idle, printing, starting and loaded, with the printer-only hero, in white, black, red and yellow
    (`r5-02`, `35`, `54`, `63`, `65`, `71`, plus a red Home);
  - Filament: owner, feeding, loading, empty slot and printing (`r5-19`, `20`, `60`, `67`, `73`, plus the
    owner-palette ACE).
- **Boot and waiting (B-4):** `r5-01`, `47`, `48`, `49`, plus boot starting, connecting, loading, handoff and the
  first Home on the panel.
- **ACE look (B-5):** a 1:1 owner-palette Filament frame and a 1:1 4-colour Filament frame, each with the selected
  bay visible.
- **P2s:** `r5-04`, `57`, `60`, `80`, `26`, `27`, `41`, `50`.

If those come back as specified, I'll sign off with the remaining nits and without another full matrix pass.
