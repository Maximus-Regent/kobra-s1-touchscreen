# Applying the visual system

Use [SPEC.md](SPEC.md) for tokens and screen redlines. The reference implementation is in `app/`.
`app/PATCH.diff` includes source and binary assets. Apply it in a fresh copy of `project/app` in WSL.

```sh
cd /path/to/project-app-copy
git apply --check --binary /home/z/kobra/scratch/design/app/PATCH.diff
git apply --binary /home/z/kobra/scratch/design/app/PATCH.diff
```

`bash /home/z/kobra/scratch/design/tools/checkpatch.sh` compares the patched copy with the complete prototype
overlay, including its binary assets. Port by component where a downstream tree uses a different renderer.

## Round 5.1 review delta

Apply [PATCH-R5.1-DELTA.diff](PATCH-R5.1-DELTA.diff) after r5. It changes `main.py` and `moon.py`.
The r5 prototype and its assets are the comparison base. The merged build supplies the sign-off photos.

```sh
git apply --check /home/z/kobra/scratch/design/PATCH-R5.1-DELTA.diff
git apply /home/z/kobra/scratch/design/PATCH-R5.1-DELTA.diff
```

Motion owns touch timing and entry cues. Use its immediate dialog and banner exit, linear hold timing,
and 3-pixel progress threshold. Render and pipeline own view caching and thumbnail scheduling. The 3D
track owns the Home turntable, light states, spool tinting, and frame budget.

## Foundations

- Install the eight Inter tokens. Use the measured text helpers for Files chips and multiline names,
  with Noto Sans CJK at the same size, baseline and line pitch as Inter. Use whole-word middle
  ellipses and rebalance short final lines. Align top-bar text to baseline y 40 and the clock's
  right edge to x 656. Offline uses a `LABEL TX3` overline at x 16 and baseline y 40. Warm the HERO digits and degree sign in the 20-entry
  cache. Use DISPLAY for time units and HERO for the degree sign.
- Load the Lucide bitmap pack. The Filament rail uses a spool with a concentric hub. The nozzle
  reading uses the heater block and tapered nozzle. Shipping 48 px marks use 3 px strokes.
- Apply `S3` navigation selection and 3 px `TX` choice outlines. Use `DIM #15171b` with a reason on
  unavailable actions. Use a 4 px hold underline inset 16 px with the resting label color and an
  immediate `S2` pressed fill. Resize only its square center strip.
- Use `busy` for in-flight work. It has an `S` face, `TX` label, `TX2` detail and no icon. Fill the
  `S2` underline track with `TX3` as measured progress becomes available. Center both lines independently
  on an iconless button. Progress for ACE loading maps heat-up to 0–50% and timed feeding to 50–95%.
- Load the spool masks at their native sizes. Recolor and composite each size and color once.
  Dark spools have lighter windings and a silver flange. Every loaded spool uses a continuous hub rim.
  Use hollow rings for empty, missing and runout states.
- Use the existing background thumbnail converter and memory guard. Keep loading wells blank. Use
  `image-off` when no thumbnail is available. Dark plates get gamma 0.7 and a luma floor before
  flattening in cache v3. Retried conversions replace the glyph when they succeed.

## Browse screens

- **Home** keeps the current turntable bounds and the 360 px card column. Set names in BODY_S with up
  to three lines. Show the pending start step on the button, with live bed or nozzle temperatures
  as its detail. Mark neutral Feeding with the silver dot. For an idle loaded slot, lead its color name with the dot.
  Use a primary Files action when empty.
- **Files** uses three columns with a measured 24 px meta chip in each thumbnail's band. Include the
  12 px dots and 6 px text gap in the calculation. Four-dot groups use a baked 1.5 px separator.
  Dark dots use black fill, a silver rim and one winding. Problem chips use a 16 px amber triangle-alert
  for overrides and a red circle-alert for blocked starts, with 8 px before the copy.
  The sort pill uses a plain face and dims when empty. Pager hit areas are 64×64.
- **Start** uses a cap-aligned, two-line title and a note at y 120 or below the title. Give each problem
  sentence its own line. Use three 120 px stats columns for every tool count. Use a 256×224 thumbnail for
  1–2 tools and a 256×152 thumbnail with stat label baselines at y 220 for 3–4 tools. Keep 16 px to the
  filament rows at y 312 or 240. Use the same warning severity for the
  outline, detail and note. Start is 440 px left and Delete is 216 px right. Dim Delete when the
  selected file is printing. Use the same choice treatment as Tune in the slot picker.
- **Filament** uses 88 px shaded spools and a divider above the detail row. During a print, focus the
  active slot and show Feeding. While loading, show the slot's loading label and live nozzle phase.
  Load is primary when available. Right-align the dryer group and use a neutral flame. Use the
  measured material-count sub-label when the list would overlap the Dry button's icon.
- **Controls** uses one 352×48 segmented track. Set Nozzle and Bed as white TITLE row labels, and
  TARGET above its value. Report Heater off, Heating with an ETA after a measured rise, Holding,
  or Cooling. Jog labels use U+2212 for negative steps. Home all is primary until homed.
- **Settings** uses outline information cards. Keep Wi-Fi as the title and place the SSID, address
  and signal in its detail line. Add free space on the print volume and the configured dim interval.
  Put the Stock screen note directly above the action row.

## Print family and system screens

- **Print / Paused** uses a neutral status overline, the filename at x 132 and FILAMENT aligned to the row.
  Use the temperature target in HERO during heating, the `S2` track and 4 px marker. Use 240/176/160/168
  action widths and a 28 px colored Filament spool. The filament bitmap keeps its color when the accent falls
  back to `SILVER`, including hue 25°–65°. A runout pause shows a hollow amber ring and an amber runout caption
  in the FILAMENT block and action.
- **Tune / slot picker** uses a 204-opacity scrim and freezes live values, screen rebuilds and the
  3D frame timer underneath while it is open. A mode change can replace the screen. Use `S2` and a
  white outline for the selected Tune value.
- **Done / Stopped** uses the same HERO composition and a 256×232 thumbnail. Name the stopped percentage
  with a lowercase continuation, flow the filename 16 px after the state word, align the bed row with the
  thumbnail's bottom, and mark the bed
  temperature green when the print is ready to remove.
- **Error card / error screen** map common Klipper or ACE messages to a headline and a plain
  sentence. Under a divider, show up to three lines of the original error with coordinate tuples
  removed and the log path. Give full-screen errors an outline message card with a 96 px LAN log QR
  when the printer has an address. The fallback uses the same frame and a standalone shortened path.
  A start error carries
  command context and the originating job. Discard it when the job changes or reaches printing
  or paused, and dismiss it when navigating away. The single OK in the dialog is primary.
- **Boot / offline** center the body around y 200, with the shaded 56 px boot spool or 48 px unplug
  mark. Offline shows the last temperatures and an `OFFLINE` overline at left. Reveal recovery
  actions at 45 seconds without moving the message. Use “Stock screen” and “Hold · restarts” consistently.
  Wake from dim preserves the view and consumes the first touch.

## Binary assets included in the patch

- `assets/icons/icons.pack` and the optional `assets/icons/icons_argb.pack`
- `assets/icons/spools.pack`
- `assets/lucide-sub.ttf`
- `assets/hero.bin`, the interim static Home frame

Run the patch reproduction check, then compare the installed build to the [capture index](after-proto/README.md)
using the isolated fixture on port 7199. Verify modal invalidation, wake touch handling, and retained
thumbnail/spool memory when using the integrated renderer.
