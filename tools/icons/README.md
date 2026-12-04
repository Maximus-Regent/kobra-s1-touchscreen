# Pixel-fitted touchscreen icons

The A8 and ARGB packs contain 91 native-size bitmaps each. They contain 24 and 28 px glyphs for the rail, bars and actions, 48 px empty-state marks, 16 px inline marks and 12/16 px chip masks. The tables include the review-sheet candidates as well. Use the name and canvas size together, such as `warn_28` or `files_48`.

- `sheet_1x.png` shows the semantic and empty-state icons against the three requested backgrounds. The adjacent “Label” is Inter SemiBold at 18 px.
- `sheet_4x.png` is the same sheet at 4× nearest-neighbour.
- `candidates.png` shows each current choice and its alternatives at 24 and 28 px, both at 1× and 4×.
- `before_after.png` compares six icons at 28 px, magnified 4×.

## Rebuild

Run `bash tools/icons/build.sh` from the repository root on Linux or WSL. The build uses Python 3 with NumPy and Pillow, the Cairo and librsvg shared libraries (`libcairo2`, `librsvg2-2` on Ubuntu), and `app/fonts/Inter-SemiBold.ttf` from this repository. All glyph geometry comes from local files in `src/`. The build generates the PNGs, packs, manifests, sheets and score table, then verifies each packed bitmap against its PNG. Copy both `icons*.json` manifests and all three `.pack` outputs into `app/assets/icons/`.

## Packs and LVGL

`icons.json` indexes `icons.pack`. Each row-major A8 bitmap stores one byte of linear coverage per pixel. The stride equals the canvas width.

`icons_argb.json` indexes `icons_argb.pack`. Each row-major ARGB8888 bitmap stores four bytes per pixel in B, G, R, A memory order. Every color channel is 255 and alpha is straight. The stride is four times the canvas width.

Each manifest maps `name_size` to an entry with byte offset `off`, width `w`, height `h`, and byte stride `stride`. The entry occupies `stride * h` bytes. The streams contain consecutive bitmaps with no headers or alignment gaps.

Keep `icons_lv.py` alongside the pack and manifest. Set the format and preload once during UI startup.

```python
import icons_lv

icons_lv.FORMAT = "A8"  # or "ARGB"
icons_lv.load()
warning_icon = icons_lv.icon(parent, "warn", 28, 0xFFFFFF)
```

The loader keeps each loaded pack, cffi buffer and image descriptor alive for the life of the module. It shares descriptors across image objects and sets the object size to the native canvas. The app's Lucide subset font provides fallback glyphs if a pack or glyph is unavailable.

`spools.pack` stores six match-sized plane sets for the app's 28, 32, 40, 48, 56 and 88 px spool canvases. The generator uses 16× supersampling and averages the coverage within each output pixel. LVGL draws one precomposited image in the selected filament colour and backing surface.

## Pixel fitting

The naive reference raster uses the SVG's original position and the target stroke. The fitter tests translations from −0.5 to +0.5 px in 0.125 px steps. For 24 and 28 px glyphs it also tests drawing extents within ±2 px of the nominal size. The Controls glyph has a 28 px master with its straight edges aligned to the grid. Stroke weights are fixed at 1.5 px for 16 px glyphs, 2 px for 24 and 28 px glyphs, and 3 px for 48 px glyphs. The right and down chevrons use the left chevron's native-size coverage mirrored or rotated at build time.

Cairo renders coverage at 16× per axis. A 16×16 box average produces each output pixel. The reported crispness is the mean of `min(a, 1 - a)` over nonzero A8 samples with alpha normalized to 0–1. A lower value means less partial coverage. The fit penalizes changes in optical size and keeps the visible outline close to its original extents and the center of the canvas. Center and extent are measured on the half-coverage outline.

<!-- BEGIN GENERATED CRISPNESS -->

| Canvas | Bitmaps | Mean naive | Mean fitted | Reduction |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 3 | 0.1705 | 0.1558 | 8.6% |
| 24 | 55 | 0.0900 | 0.0855 | 5.0% |
| 28 | 53 | 0.1668 | 0.1011 | 39.4% |
| 48 | 6 | 0.1665 | 0.0707 | 57.6% |

| Name | SVG | Size | Naive | Fitted | Stroke | Fit dx, dy |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `home` | `house` | 24 | 0.0706 | 0.0706 | 2.000 | +0.000, +0.000 |
| `home` | `house` | 28 | 0.2447 | 0.0899 | 2.000 | -0.500, +0.500 |
| `files` | `folder` | 24 | 0.0486 | 0.0486 | 2.000 | +0.000, +0.000 |
| `files` | `folder` | 28 | 0.1996 | 0.0710 | 2.000 | -0.500, -0.125 |
| `controls` | `sliders-horizontal` | 24 | 0.0490 | 0.0490 | 2.000 | +0.000, +0.000 |
| `controls` | `sliders-horizontal-28` | 28 | 0.0462 | 0.0462 | 2.000 | +0.000, +0.000 |
| `settings` | `settings` | 24 | 0.1162 | 0.1162 | 2.000 | +0.000, +0.000 |
| `settings` | `settings` | 28 | 0.1533 | 0.1292 | 2.000 | -0.500, -0.500 |
| `pause` | `pause` | 24 | 0.0244 | 0.0244 | 2.000 | +0.000, +0.000 |
| `pause` | `pause` | 28 | 0.1471 | 0.0868 | 2.000 | -0.500, +0.375 |
| `play` | `play` | 24 | 0.1084 | 0.1047 | 2.000 | -0.250, -0.500 |
| `play` | `play` | 28 | 0.1118 | 0.1083 | 2.000 | -0.375, -0.125 |
| `stop` | `square` | 24 | 0.0329 | 0.0329 | 2.000 | +0.000, +0.000 |
| `stop` | `square` | 28 | 0.3108 | 0.0337 | 2.000 | -0.500, -0.500 |
| `again` | `rotate-ccw` | 24 | 0.1231 | 0.1121 | 2.000 | +0.125, +0.125 |
| `again` | `rotate-ccw` | 28 | 0.1794 | 0.1195 | 2.000 | -0.375, -0.375 |
| `restart` | `refresh-cw` | 24 | 0.1118 | 0.1118 | 2.000 | +0.000, +0.000 |
| `restart` | `refresh-cw` | 28 | 0.1855 | 0.1222 | 2.000 | -0.500, -0.500 |
| `power` | `power` | 24 | 0.1274 | 0.1145 | 2.000 | +0.000, +0.125 |
| `power` | `power` | 28 | 0.1559 | 0.1127 | 2.000 | +0.000, -0.125 |
| `delete` | `trash-2` | 24 | 0.0420 | 0.0420 | 2.000 | +0.000, +0.000 |
| `delete` | `trash-2` | 28 | 0.1459 | 0.0805 | 2.000 | -0.500, +0.125 |
| `load` | `arrow-down-to-line` | 24 | 0.0652 | 0.0652 | 2.000 | +0.000, +0.000 |
| `load` | `arrow-down-to-line` | 28 | 0.1650 | 0.0723 | 2.000 | +0.000, +0.250 |
| `unload` | `arrow-up-from-line` | 24 | 0.0652 | 0.0652 | 2.000 | +0.000, +0.000 |
| `unload` | `arrow-up-from-line` | 28 | 0.2065 | 0.0604 | 2.000 | +0.000, -0.500 |
| `heat` | `thermometer` | 24 | 0.0967 | 0.0773 | 2.000 | +0.000, -0.125 |
| `heat` | `thermometer` | 28 | 0.2142 | 0.0986 | 2.000 | -0.500, +0.000 |
| `move` | `move` | 24 | 0.0732 | 0.0732 | 2.000 | +0.000, +0.000 |
| `move` | `move` | 28 | 0.1086 | 0.0683 | 2.000 | +0.000, +0.000 |
| `menu` | `menu` | 24 | 0.0240 | 0.0240 | 2.000 | +0.000, +0.000 |
| `menu` | `menu` | 28 | 0.0207 | 0.0207 | 2.000 | +0.000, +0.000 |
| `sun` | `sun` | 24 | 0.1193 | 0.1054 | 2.000 | +0.000, +0.000 |
| `sun` | `sun` | 28 | 0.1722 | 0.1578 | 2.000 | -0.125, -0.375 |
| `back` | `chevron-left` | 24 | 0.1120 | 0.0958 | 2.000 | +0.000, +0.000 |
| `back` | `chevron-left` | 28 | 0.2081 | 0.0968 | 2.000 | -0.500, +0.000 |
| `fwd` | `chevron-right` | 24 | 0.1120 | 0.0958 | 2.000 | -0.000, +0.000 |
| `fwd` | `chevron-right` | 28 | 0.2081 | 0.0968 | 2.000 | +0.500, +0.000 |
| `down` | `chevron-down` | 24 | 0.1120 | 0.0958 | 2.000 | +0.000, -0.000 |
| `down` | `chevron-down` | 28 | 0.2081 | 0.0968 | 2.000 | +0.000, +0.500 |
| `sort` | `arrow-down-wide-narrow` | 24 | 0.0593 | 0.0593 | 2.000 | +0.000, +0.000 |
| `sort` | `arrow-down-wide-narrow` | 28 | 0.1570 | 0.1068 | 2.000 | -0.250, +0.125 |
| `info` | `info` | 24 | 0.1259 | 0.1259 | 2.000 | +0.000, +0.000 |
| `info` | `info` | 28 | 0.1745 | 0.1159 | 2.000 | +0.000, +0.000 |
| `warn` | `triangle-alert` | 24 | 0.1154 | 0.1061 | 2.000 | +0.000, -0.125 |
| `warn` | `triangle-alert` | 28 | 0.1921 | 0.1191 | 2.000 | +0.000, -0.500 |
| `close` | `x` | 24 | 0.1099 | 0.0957 | 2.000 | +0.000, +0.000 |
| `close` | `x` | 28 | 0.1090 | 0.0967 | 2.000 | +0.000, +0.000 |
| `check` | `check` | 24 | 0.1098 | 0.1026 | 2.000 | +0.000, -0.125 |
| `check` | `check` | 28 | 0.1480 | 0.1098 | 2.000 | +0.000, -0.250 |
| `wifi` | `wifi` | 24 | 0.1447 | 0.1349 | 2.000 | -0.125, -0.125 |
| `wifi` | `wifi` | 28 | 0.1412 | 0.1283 | 2.000 | +0.000, +0.125 |
| `wifi_off` | `wifi-off` | 24 | 0.1273 | 0.1249 | 2.000 | -0.125, -0.125 |
| `wifi_off` | `wifi-off` | 28 | 0.1286 | 0.1252 | 2.000 | +0.000, +0.125 |
| `layers` | `layers` | 24 | 0.1475 | 0.1411 | 2.000 | +0.000, +0.125 |
| `layers` | `layers` | 28 | 0.1570 | 0.1398 | 2.000 | -0.500, +0.375 |
| `clock` | `clock` | 24 | 0.1229 | 0.1229 | 2.000 | +0.000, +0.000 |
| `clock` | `clock` | 28 | 0.1666 | 0.1129 | 2.000 | +0.000, +0.000 |
| `tune` | `gauge` | 24 | 0.1296 | 0.1194 | 2.000 | +0.000, +0.125 |
| `tune` | `gauge` | 28 | 0.1609 | 0.1294 | 2.000 | -0.500, +0.250 |
| `dry` | `flame` | 24 | 0.1442 | 0.1199 | 2.000 | +0.125, -0.125 |
| `dry` | `flame` | 28 | 0.1485 | 0.1351 | 2.000 | -0.125, -0.500 |
| `filament` | `spool` | 24 | 0.1431 | 0.1256 | 2.000 | +0.000, +0.000 |
| `filament` | `spool` | 28 | 0.1860 | 0.1266 | 2.000 | -0.500, -0.500 |
| `motors_off` | `zap-off` | 24 | 0.1219 | 0.1121 | 2.000 | +0.250, +0.125 |
| `motors_off` | `zap-off` | 28 | 0.1386 | 0.1151 | 2.000 | -0.500, -0.500 |
| `stock` | `monitor` | 24 | 0.0349 | 0.0349 | 2.000 | +0.000, +0.000 |
| `stock` | `monitor` | 28 | 0.2189 | 0.0745 | 2.000 | +0.000, -0.125 |
| `nozzle` | `nozzle` | 24 | 0.0827 | 0.0827 | 2.000 | +0.000, +0.000 |
| `nozzle` | `nozzle` | 28 | 0.1502 | 0.1158 | 2.000 | +0.000, -0.250 |
| `bed` | `bed` | 24 | 0.0752 | 0.0752 | 2.000 | +0.000, +0.000 |
| `bed` | `bed` | 28 | 0.1778 | 0.0956 | 2.000 | +0.000, -0.125 |
| `image-off` | `image-off` | 24 | 0.0697 | 0.0697 | 2.000 | +0.000, +0.000 |
| `image-off` | `image-off` | 28 | 0.2149 | 0.0779 | 2.000 | -0.500, -0.500 |
| `storage` | `hard-drive` | 24 | 0.0625 | 0.0625 | 2.000 | +0.000, +0.000 |
| `storage` | `hard-drive` | 28 | 0.1665 | 0.0938 | 2.000 | -0.500, +0.000 |
| `unplug` | `unplug` | 24 | 0.1092 | 0.1092 | 2.000 | +0.000, +0.000 |
| `unplug` | `unplug` | 28 | 0.1359 | 0.1209 | 2.000 | -0.500, -0.500 |
| `sort_az` | `arrow-down-a-z` | 24 | 0.0804 | 0.0804 | 2.000 | +0.000, +0.000 |
| `files` | `folder` | 48 | 0.2148 | 0.0295 | 3.000 | -0.500, +0.500 |
| `folder-open` | `folder-open` | 48 | 0.1951 | 0.0484 | 3.000 | -0.500, +0.500 |
| `unplug` | `unplug` | 48 | 0.1210 | 0.0954 | 3.000 | +0.000, -0.500 |
| `triangle-alert` | `triangle-alert` | 48 | 0.1588 | 0.0845 | 3.000 | -0.500, -0.500 |
| `power` | `power` | 48 | 0.1477 | 0.0928 | 3.000 | -0.500, -0.250 |
| `move` | `move` | 48 | 0.1619 | 0.0733 | 3.000 | -0.500, -0.500 |
| `check` | `check` | 16 | 0.1361 | 0.1289 | 1.500 | +0.000, +0.125 |
| `circle-alert` | `circle-alert` | 16 | 0.1768 | 0.1758 | 1.500 | -0.375, -0.125 |
| `triangle-alert` | `triangle-alert` | 16 | 0.1986 | 0.1627 | 1.500 | -0.500, +0.375 |
| `log` | `log` | 24 | 0.0387 | 0.0387 | 2.000 | +0.000, +0.000 |
| `circle-dot` | `circle-dot` | 24 | 0.1270 | 0.1270 | 2.000 | +0.000, +0.000 |
| `circle-dot` | `circle-dot` | 28 | 0.1729 | 0.1169 | 2.000 | +0.000, +0.000 |
| `disc` | `disc` | 24 | 0.1286 | 0.1286 | 2.000 | +0.000, +0.000 |
| `disc` | `disc` | 28 | 0.1664 | 0.1229 | 2.000 | +0.000, +0.000 |
| `cylinder` | `cylinder` | 24 | 0.1009 | 0.1009 | 2.000 | +0.000, +0.000 |
| `cylinder` | `cylinder` | 28 | 0.2135 | 0.0999 | 2.000 | -0.500, -0.375 |
| `power-off` | `power-off` | 24 | 0.1176 | 0.1176 | 2.000 | +0.000, +0.000 |
| `power-off` | `power-off` | 28 | 0.1463 | 0.1275 | 2.000 | +0.375, +0.375 |
| `octagon-pause` | `octagon-pause` | 24 | 0.0736 | 0.0736 | 2.000 | +0.000, +0.000 |
| `octagon-pause` | `octagon-pause` | 28 | 0.2176 | 0.0997 | 2.000 | -0.500, -0.500 |
| `app-window` | `app-window` | 24 | 0.0253 | 0.0253 | 2.000 | +0.000, +0.000 |
| `app-window` | `app-window` | 28 | 0.2052 | 0.0913 | 2.000 | +0.125, -0.500 |
| `undo-2` | `undo-2` | 24 | 0.1015 | 0.0938 | 2.000 | +0.125, +0.000 |
| `undo-2` | `undo-2` | 28 | 0.1662 | 0.0973 | 2.000 | -0.375, -0.500 |
| `monitor-smartphone` | `monitor-smartphone` | 24 | 0.0585 | 0.0585 | 2.000 | +0.000, +0.000 |
| `monitor-smartphone` | `monitor-smartphone` | 28 | 0.1953 | 0.1116 | 2.000 | +0.125, -0.500 |
| `heater` | `heater` | 24 | 0.0861 | 0.0861 | 2.000 | +0.000, +0.000 |
| `heater` | `heater` | 28 | 0.1944 | 0.1142 | 2.000 | -0.500, -0.125 |
| `thermometer-sun` | `thermometer-sun` | 24 | 0.1123 | 0.0991 | 2.000 | -0.125, +0.000 |
| `thermometer-sun` | `thermometer-sun` | 28 | 0.1957 | 0.1074 | 2.000 | +0.125, -0.250 |
| `wind` | `wind` | 24 | 0.0780 | 0.0742 | 2.000 | +0.125, +0.000 |
| `wind` | `wind` | 28 | 0.1521 | 0.1293 | 2.000 | +0.250, +0.000 |
| `sliders-horizontal` | `sliders-horizontal` | 24 | 0.0490 | 0.0490 | 2.000 | +0.000, +0.000 |
| `sliders-horizontal` | `sliders-horizontal` | 28 | 0.1807 | 0.1181 | 2.000 | -0.250, +0.125 |
| `arrow-up-down` | `arrow-up-down` | 24 | 0.0680 | 0.0680 | 2.000 | +0.000, +0.000 |
| `arrow-up-down` | `arrow-up-down` | 28 | 0.1293 | 0.0795 | 2.000 | -0.500, -0.500 |
| `list-filter` | `list-filter` | 24 | 0.0341 | 0.0341 | 2.000 | +0.000, +0.000 |
| `list-filter` | `list-filter` | 28 | 0.0408 | 0.0366 | 2.000 | -0.500, +0.000 |

<!-- END GENERATED CRISPNESS -->

## 24 px design notes

- The interior arcs in `disc-3` add detail to the filament spool but compete with its hub in gray. The simpler `disc` keeps an open hub and a distinct outer rim.
- The slash on `zap-off` crosses several short diagonals. `power-off` has a cleaner silhouette where a separate label identifies the motor action.
- The 24 px `heater` has tightly spaced elements around the vents. The current `flame` has a more open silhouette and works with a Dry label.
- The inherent rightward bounding box of `play` leaves room for its heavy left edge. The 24 px `monitor-smartphone` candidate also has an asymmetric outline from the smaller foreground screen.

## License

The source SVGs are from Lucide v0.460.0 and are distributed under ISC. See `LICENSE` for the copyright and permission notice. `nozzle.svg`, `bed.svg` and `log.svg` are project-authored.
