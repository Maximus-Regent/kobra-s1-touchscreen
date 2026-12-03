# Printer-only hero: format sample (design lead, 2026-12-02)

This is a packed subset of `project/model3d/device/kobra_printer_master`, made by
`project/model3d/blender/pack_device.py --frames 0,4,8`. The format is the same as the full pack
(`project/model3d/device/kobra_printer/`, to come). Frame 36 isn't rendered yet; the frames here are
indices 0, 4 and 8 (angles 332°, 338°, 344°). These include the most demanding strand crop in the
sample: frame 8 is 107 × 51.

## Geometry

- Hero rect: **336 × 428 at (104, 52)**, background #000000.
- The right column shrinks to 344 px wide (x 440..784).

## Files

All of `manifest.json` is authoritative: `width`/`height`, `bytes`, `pack_id` and `formats`.

| Path | Encoding | Draw |
|---|---|---|
| `light_on/fNNN.z`, `light_off/fNNN.z` | zlib(6) XRGB8888 (B,G,R,FF), stride w*4 | base frame (no filament strand) |
| `filament/{v}_patch_fNNN.argb.z` | zlib(9) ARGB8888, straight alpha, RGB = 0 where A = 0 | NORMAL, opa 255, at (x, y) |
| `filament/{v}_mask_fNNN.a8.z` | zlib(9) 8-bit mask, w*h | expand into the alpha of an ARGB8888 buffer pre-filled with 0xFF; image_recolor = filament colour, recolor_opa 255, ADDITIVE |

## Runtime rule

`frames[i].filament[variant] = {"patch": rect, "mask": rect}`.

- **Filament loaded:** draw the base frame, then the patch, then the mask.
- **No filament, or unknown:** draw the base frame only.
- **A missing key:** draw nothing for it.

In this render both light variants have a strand at every angle sampled so far. Treat a missing
entry as "draw nothing" anyway.

## Expected output

`expected/fNNN_{variant}_{colour}.png` is the exact LVGL 9 composite, produced by
`scratch/design3d/tools/heroimg.expected(master, i, v, filament=0xRRGGBB)` from the master PNGs. The
colours are `none` (base only), FFFFFF, 9EA6B4, 212721 and E53935. The live and cached paths must
match these images with zero difference, the same bar as round 1.

## Honest note on the look

At the stock S1 geometry, the feed tube runs under the smoked top cover, so the strand is a real but
subtle cue: mask peak ≈ 100–110 / 255. Saturated colours read clearly (red reads as rose, green as
teal). White and grey are close to the empty tube, and charcoal darkens it. The UI's active-slot chip
carries the explicit colour; the 3D strand is the confirming detail.
