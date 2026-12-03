# Filament screen with the ACE Pro hero: layout proposal (3D design lead, 2026-12-02)

**Owner's request:** "I have my ACE next to the printer, so just having the printer show and the ACE
somewhere else in the OS would look better."

Home shows the printer alone (the 3D hero on the left, information on the right). The Filament screen gets
the same composition with the ACE Pro: a photoreal ACE on the left, a slot list on the right. The two screens
read as a pair, and the same lighting is used in both renders.

This proposal changes only the body of SPEC §4.4. The browse frame, rail, top bar, action row, tokens,
copy and state rules stay as in SPEC.md. Nothing in `scratch/design/` is edited; the lead integrates.

```
x 0      104             472 488                               784 800
  ┌──────┬────────────────────┬──────────────────────────────────┬─┐ y 8   top bar "Filament" (unchanged)
  │ rail │ ACE Pro 368×280     │ ┌ slot row 1  296×64 ──────────┐ │ y 72
  │      │ at (104, 72)        │ └──────────────────────────────┘ │
  │      │ pure black, 1:1     │ ┌ slot row 2 ──────────────────┐ │ y 144
  │      │ bays = tap targets  │ └──────────────────────────────┘ │
  │      │ selected bay: LED   │ ┌ slot row 3 ──────────────────┐ │ y 216
  │      │ lit under it        │ └──────────────────────────────┘ │
  │      │                     │ ┌ slot row 4 ──────────────────┐ │ y 288..352
  │      ├─────────────────────┴──┴──────────────────────────────┘ │
  │      │ detail CAPTION TX2 (x 120)          dryer 24 + CAPTION ─┤ y 358
  │      │ [ Load 216 ] [ Unload 216 ] [ Dry 4 h 216 ]             │ y 392..464 (unchanged)
  └──────┴─────────────────────────────────────────────────────────┴─┘
```

## Redlines (replaces SPEC §4.4 "tiles" and "detail")

```
ace       ACE Pro hero 368×280 at (104, 72): ace_widget.AceWidget, drawn 1:1, pure black, no frame
          (like the Home hero, it may sit in the 16-px gutter left of X0). The ACE body spans
          x 128..448, y 107..338 on screen; its floor pool fades to black by y 352.
          Bays: manifest "bays" (x0..x1, y0..y1, image coordinates) + (104, 72). Each bay is a tap
          target that selects its slot. Hit boxes split the gaps between bays at the midpoint, so the
          four boxes tile x 158..418, y 129..322 with no dead zone. Taps are disabled while printing
          or busy (same rule as today's tiles).
          State in the image:
            loaded slot  spool in its real colour (gate colour from Moonraker; the image uses the raw
                         colour, not accent())
            empty slot   empty bay (no spool, holder and guide visible)
            selected     the tray LED under that bay lit with a soft halo: TX (white) when idle;
                         accent(c) while that slot is printing, loading or feeding
rows      4 slot rows 296×64 at x 488, y 72/144/216/288 (gutter 8; the last ends at 352, level with
          the end of the ACE frame). S, r16, PAD 12 (row ≤ 64 tall).
            spool 40 at (12, 12)  (shaded bitmap, same function as the Home chip)
            material BODY_S TX at x 64, colour line CAPTION TX2 under it: "Slot 1 · White"
              (two lines, 24 + 22 = 46, block top at y 9)
            status LABEL on the MATERIAL line (centred on it), right-aligned to x 284; the material
              clips to the width left of the status (minus 8), the colour line runs the full width
              64..284 underneath, so "Slot 1 · Yellow" never shares its line with "In toolhead"
              (Codex C's host mock: the v1 layout, status centred on the row, cut it to "Yel…"):
              Ready TX3 · In toolhead accent · Loading… TX · Feeding accent (+10 px dot when the
              accent is SILVER, as on Home)
            empty: hollow ring 40 (TXOFF), "Empty" BODY_S TX3, "Slot 3 · put a spool in" CAPTION TX3
            selected = 3-px TX ring; while printing, the active slot = 3-px accent ring (unchanged rule)
            whole row = tap target (same as a bay), pressed S2
detail    y 358 (one CAPTION line, ending at 380; 12 above the action row):
            left x 120, width 400, the app's own strings (review r3: no new copy):
              "In the ACE, ready to load" / "In the toolhead" / "Feeding" / "Put a spool in to load it." /
              busy: the live heat-up line, then Feeding… / Retracting… (same strings as today)
            right: dryer glyph 24 + CAPTION "Dryer off" / "Drying 45° · 3h 12m left", right-aligned to 784
            (no divider: the ACE frame and the rows already end on one line)
actions   unchanged: Load (pri when available) 216 · Unload 216 · Dry 4 h 216, y 392
```

**Spec status (2026-12-02):** this "fit" row is the spec. In `filament_mock/PATCH.diff` it is the
default. The old row (status centred on the row) is gone. The Dry button is not part of this proposal:
its glyph collides with long sub-labels ("45° · PLA+PETG+ABS"). That is a pre-existing issue in the UI
lead's `button()` and is reported to the lead as a note, not patched here.

## Why this layout

- **Pairs with Home.** In both screens the hero is on the left at x 104 and the information is on the
  right, so users learn one composition.
- **One source of truth per fact.** The ACE shows which bays hold which colours and which slot is
  selected. The rows carry the words: material, colour name and status. The SPEC's 160×228 tiles drew
  an 88-px flat spool per slot; the render now does that job, photoreal and in the real arrangement.
- **Selection is shown twice, and it agrees.** The TX ring on the row and the lit LED under the bay
  always change together. Tapping either one selects the slot.
- **Nothing jumps.** The rows, LED and empty bays change in place, and the frame never moves.
  An empty slot keeps its row (hollow ring, "Empty"), so layouts don't jump between states (SPEC §5).
- **Performance.** The ACE image is composited once per state change (colours, empty set, selection
  or LED colour) into a single XRGB8888 image. It never animates and costs nothing per frame. The
  composite uses LVGL 9's exact maths (`tools/ace_preview.py` is the reference).

## Assets

`project/model3d/device/ace/` is packed by `pack_device.py` from `device/ace_master` (`render_ace.py`).

| Layer | Encoding | Draw |
|---|---|---|
| `base.z` | XRGB8888 zlib, 368×280, every spool loaded with black filament | first |
| `spool/eRUN.argb.z` | ARGB8888 zlib, one patch per run of adjacent empty slots | NORMAL, before the masks |
| `spool/sS.a8.z` | a8 zlib, per-slot tint mask | ADDITIVE, recolour = slot colour |
| `led/lS.a8.z` | a8 zlib, tray LED + bloom + halo | ADDITIVE, recolour = LED colour, last |

## Possible extension (not built)

The slot picker dialog (640×312) could show a small ACE (about 256×195) instead of four buttons, with
its own render size from the same scene. It isn't needed for the owner's request; I'd only do it if the
lead wants it after seeing this screen on the panel.
