# Codex A: bold, coloured progress arc on the status faces (r4.2 faces)

Requested by the lead after r4.1 was accepted. At 1:1, the Printing 42 % and Heating 210° faces read as a single
grey ring. The SILVER arc sits on an S3 track with an 8 px pen, so the progress can't be seen. This is
the only thing those faces need to show.

**Scope: status faces only.** The printer pack 63aed96f and the master do not change, and nothing is re-rendered.
No printer access. Don't touch `project/`, `scratch/design/`, the integ/perf trees, or bootscreen files. No git.

## Look (decided, prototyped through the real display layer)
- Prototype sheets are in `scratch/design3d/look-r4/faces-r42/`:
  - `proto-sheet2-final.png` is the target look: rows 1–2 show the accent and amber, row 3 the SILVER fallback.
  - `proto-sheet1-variants.png` shows the old look against the alternatives.
- The prototype builder is `proto_faces.py`. It imports your `build-status-faces.py` and redraws only the arc.
- `disp_variants.py` and `disp_states.py` composite faces through the master's display gain/uv like `check-display`.

| | now | new |
|---|---|---|
| Progress pen (arc masks `arc/*` and the `arc/100` track) | 8 px | **14 px**. Same ring box `xy(7,14,90,97)` |
| Arc ends, 0 < p < 100 | flat | **round caps**: discs of diameter = pen, centred on the stroke's mid-radius `((90-7)/2 - 7)` at the start (−90°) and end angles (see `proto_faces.py`) |
| Track colour (ring + bottom-bar track) | `S3` 0x363b43 | **`S` 0x1c1f24** (SPEC token) |
| Printing fill | accent, else token SILVER | **unchanged rule**: the filament accent passed in, else `tokens.printing` = SILVER. This matches Home's progress bar (SPEC §3.8). |
| Heating fill | accent, else SILVER | **always the new faces-local token `HEAT` = 0xff9038** (warm amber, hue ≈26°). It ignores the accent. |
| Bottom bar | 6 px, y 114–120 | unchanged (geometry); colours follow the rows above |
| Other states (ready, paused, error, runout, offline) | — | **byte-identical masks and samples**. Their 8 px rings stay. |

Why HEAT 0xff9038:
- It is inside SPEC's reserved 25°–65° hue band, so a filament accent can never equal it.
- It is clearly distinct from Paused `WARN` 0xffc35a (38°). Row 4 of sheet 2 shows WARN, for comparison.
- It is not in SPEC.md (the UI lead's file, which we don't edit). Define it in `build-status-faces.py` next to the
  palette with that comment, and write it to the manifest `colors`.

## Changes (yours to shape; these are the requirements)
1. `build-status-faces.py`:
   - the pen and caps above, for the progress masks only;
   - `TOKENS['heating'] = 'HEAT'`; add `HEAT` to `colors`;
   - add a manifest key naming the track colour token (e.g. `"track": "S"`), with `S` in `colors`;
   - the sample PNGs use the new track. Printing stays SILVER (the token default); heating is HEAT.
2. `hero_display.py`:
   - track colour from the manifest key, not the hard-coded `self.colors['S3']`;
   - `printer_face_status` returns accent `None` for heating, so the HEAT token colour is used. Printing keeps the accent.
   - No C change is expected (`hero_display_face_with_track` already takes `track_colour`).
3. `check-display.py`:
   - heating fill == HEAT (not the accent); printing fill == the accent;
   - the track pixels == `colors[track]`; the 0 % ring == track;
   - ready/paused/error/runout/offline sample PNGs and masks unchanged (assert bytes vs the 01d37e11 set).
4. Docs: HOOKS.md / DISPLAY-BAKE.md / DISPLAY-REPORT.md lines that state the face colours or the track, and SHA256SUMS.

## Verification (no printer)
- `check-display` against pack **63aed96f**: **42/42**, lean mode, fallback widgets, tint cache unchanged.
- Budgets:
  - faces.bin and manifest bytes, before and after;
  - face prepare/composite warm-host timing, and whether the A7 0.213 ms number still applies (same native path and mask sizes → state the argument);
  - RSS delta;
  - cold attach (same session, old vs new faces);
  - the 68/66/63 MiB memory gates;
  - boot/wake/retained-Home scenarios as before.
- Evidence in `checks/display/63aed96f/faces-r42/`:
  - Printing 42 % with accent 0x0086D6 **and** with the SILVER fallback, Heating 210°/240° (88 %), plus Paused for comparison;
  - each at f000, f012 and f066, lamp on and off, **1:1 and 3×**, rendered by the real runtime path (not my prototype);
  - one before/after sheet (01d37e11 faces vs new).
- Confirm the Ready face and its `shape/ready` / `word/ready` masks are byte-identical. Bootscreen's
  `check-r5-wait.py` shows the live Ready face after the handoff, so a change there would need telling them.

## Addendum (lead, after approving the plan)
- Add a partial-heating case, extruder 150 / target 210, which gives `('heating', 150, 71, None)`.
  - Assert in `check-display`: the partial `arc/71`, HEAT on the arc, track `S` at about 300°, and the bottom bar split at x ≈ 142.
  - Count it in the display total.
  - Add it to the evidence sheet.
- In the report, confirm the arc fills by current/target, and how a 0 or None target is handled.

## Report back
- New SHA256 of `status_faces/faces.bin`, `status_faces/manifest.json`, `hero_display.py`, `check-display.py`,
  `build-status-faces.py`, `SHA256SUMS`, plus any doc you changed.
- The 42/42 result and the budget table, before and after.
- Evidence paths.
- Anything in the spec you think is wrong on the real composite (keep the spec version, add a variant, say why).
