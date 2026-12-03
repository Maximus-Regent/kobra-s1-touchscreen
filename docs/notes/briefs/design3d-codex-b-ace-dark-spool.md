# Codex B: dark spools must not read as empty bays (ACE, n12)

Source: lead, from Fable walkthrough 2 finding n12 (`scratch/review/fable-walk2/WALKTHROUGH.md`, screenshot `step-46.png`).
In the ACE picture, a Black spool (slot 2) looks almost like the empty bay (slot 4). The cause: a black recolour
adds nothing through the ADDITIVE spool mask, so the bay shows the base's near-black winding.

**Scope:** the runtime tint path only. **No pack change.** ACE pack `ce53f18d…` stays. No printer access. Don't touch
`project/`, `scratch/design/`, `scratch/ux-fix2/` (a Codex UX2 agent is fixing the app side there in parallel), or
the home/faces files. No git.

## Decision (prototyped)
Prototypes are in `scratch/design3d/look-r4/ace-dark/` (`proto-ace-dark-1.png`, `proto-ace-dark-2.png`, script `ace_dark.py`):
- **A rim from the spool mask's edge is rejected.** The mask has holes and dither, so the edge is jagged. A smoothed outline
  reads as a UI selection ring and clashes with the 3 px selected-outline language.
- **A flange rim is rejected too.** It would need new per-slot flange masks, which means a pack change and a Blender pass.
- **Chosen: a dark lift through the existing spool mask.** It lights the filament's own specular band and
  striations, which is the highlight a real glossy black spool has. The spool then reads as present but still black.
  - Cost: zero (the same single ADDITIVE draw, only a different recolour value).

Rule (the same dark test the app uses for `DARK_RIM`, `scratch/design/app/main.py:231`, `hsl(c)[2] < .3`):

```
DARK_LIFT = 0x2c2e32
tint(c) = c                                   if HSL lightness(c) >= 0.30
        = per channel min(255, c + DARK_LIFT)  otherwise
```

- Apply it to the spool-mask recolour only, not to LEDs or patches.
- The bay row and the slot chips keep the real colour.
- The prototype's "lift 0x26" and "lift 0x30" cells bracket this value. If 0x2c2e32 looks wrong on the integrated
  1:1 screen, keep it, add a variant, and say why.

## Implement
- `scratch/design3d/ace_widget.py` (and the integrated copy that B-5 ran: `integ3d/fil/ace_widget.py`, plus whichever
  `FILAMENT*.diff` / `ace_widget.*-DELTA.diff` carries the widget). Deliver it as a small delta on top of the current
  integrated widget, `ace_widget.DARK-DELTA.diff`, and update the full files.
- Update the B-5 reference maths to apply the same `tint()`.

## Verify
- **B-5 proof re-run: 630 states, 0 mismatches.** Add explicit dark states:
  - 0x000000, 0x1a1a1a, dark navy 0x10204a, 0x404040 (L = 0.25);
  - a colour just under the L 0.30 boundary and one just over it.
- 1:1 sheets in owner and four-colour palettes, with Black in slot 2 next to an empty slot 4 (the step-46 case), rows hidden and shown.
- Host cost before/after: selection composite and four-colour redraw. The lift is expected to be unchanged.

## Report
- The SHA-256 of the changed files and the delta.
- The proof result.
- The cost table.
- The evidence paths.
- Confirmation that the pack is unchanged (pack_id `ce53f18d015ae8dd2257b34299b8ed52acaef4f1d40cb91fb1d9ee366e610b61`).
