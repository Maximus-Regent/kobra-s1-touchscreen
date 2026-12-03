# Pixel-fitted touchscreen icons

The packs contain 105 bitmaps. The 36 semantic icons and 14 candidate alternatives each have 24 px and 28 px canvases. Five large marks have 48 px canvases. The table below lists the keys and SVG sources. Use the name and canvas size together, such as `warn_28` or `triangle-alert_48`.

- `sheet_1x.png` shows the semantic and empty-state icons against the three requested backgrounds. The adjacent “Label” is Inter SemiBold at 18 px.
- `sheet_4x.png` is the same sheet at 4× nearest-neighbour.
- `candidates.png` shows each current choice and its alternatives at 24 and 28 px, both at 1× and 4×.
- `before_after.png` compares six icons at 28 px, magnified 4×.

## Rebuild

Run `bash build.sh` from this directory on Linux or WSL. The build uses Python 3 with NumPy and Pillow, the Cairo and librsvg shared libraries (`libcairo2`, `librsvg2-2` on Ubuntu), and `app/fonts/Inter-SemiBold.ttf` from this repository. All glyph geometry comes from local files in `src/`. The build generates the PNGs, packs, manifests, sheets and score table, then checks the decoded pack pixels against every preview PNG.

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

The loader keeps each loaded pack, cffi buffer and image descriptor alive for the life of the module. It shares descriptors across image objects and sets the object size to the native canvas. Confirm recoloring on the panel for both formats.

## Pixel fitting

The naive reference raster uses the SVG's original position and the target stroke. The fitted raster is selected from 405 combinations per source and size. Translation is searched from −0.5 to +0.5 px in 0.125 px steps in both axes. Stroke is searched from −0.25 to +0.25 px around each size's target, also in 0.125 px steps. Target strokes are 2.0, 2.25 and 3.0 px at 24, 28 and 48 px.

Cairo renders coverage at 16× per axis. A 16×16 box average produces each output pixel without gamma adjustment. The reported crispness is the mean of `min(a, 1 - a)` over nonzero A8 samples with alpha normalized to 0–1. A lower value means the metric sees less partial coverage. The fit adds penalties of 0.14 per pixel of stroke deviation, and 0.09 per pixel of center or extent deviation beyond their 0.5 px and 1 px allowances, respectively. Center and extent are measured on the half-coverage outline. The magnified previews show the actual coverage tradeoffs.

<!-- BEGIN GENERATED CRISPNESS -->

| Canvas | Bitmaps | Mean naive | Mean fitted | Reduction |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 2 | 0.1877 | 0.1693 | 9.8% |
| 24 | 52 | 0.0908 | 0.0857 | 5.6% |
| 28 | 52 | 0.1524 | 0.1120 | 26.5% |
| 48 | 5 | 0.1569 | 0.0789 | 49.7% |

| Name | SVG | Size | Naive | Fitted | Stroke | Fit dx, dy |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `home` | `house` | 24 | 0.0706 | 0.0706 | 2.000 | +0.000, +0.000 |
| `home` | `house` | 28 | 0.1888 | 0.0951 | 2.250 | -0.500, +0.500 |
| `files` | `folder` | 24 | 0.0486 | 0.0486 | 2.000 | +0.000, +0.000 |
| `files` | `folder` | 28 | 0.1827 | 0.1296 | 2.250 | -0.500, +0.500 |
| `controls` | `sliders-horizontal` | 24 | 0.0490 | 0.0490 | 2.000 | +0.000, +0.000 |
| `controls` | `sliders-horizontal` | 28 | 0.1730 | 0.1214 | 2.375 | -0.500, -0.500 |
| `settings` | `settings` | 24 | 0.1162 | 0.1162 | 2.000 | +0.000, +0.000 |
| `settings` | `settings` | 28 | 0.1477 | 0.1189 | 2.250 | -0.500, -0.500 |
| `pause` | `pause` | 24 | 0.0244 | 0.0244 | 2.000 | +0.000, +0.000 |
| `pause` | `pause` | 28 | 0.1401 | 0.1284 | 2.250 | +0.000, -0.500 |
| `play` | `play` | 24 | 0.1084 | 0.1076 | 2.000 | +0.000, -0.125 |
| `play` | `play` | 28 | 0.1108 | 0.1038 | 2.250 | +0.000, -0.500 |
| `stop` | `square` | 24 | 0.0329 | 0.0329 | 2.000 | +0.000, +0.000 |
| `stop` | `square` | 28 | 0.2330 | 0.0473 | 2.125 | -0.500, -0.500 |
| `again` | `rotate-ccw` | 24 | 0.1231 | 0.1231 | 2.000 | +0.000, +0.000 |
| `again` | `rotate-ccw` | 28 | 0.1604 | 0.1167 | 2.250 | -0.500, -0.500 |
| `restart` | `refresh-cw` | 24 | 0.1118 | 0.0924 | 2.125 | +0.000, +0.000 |
| `restart` | `refresh-cw` | 28 | 0.1686 | 0.1108 | 2.250 | -0.500, -0.500 |
| `power` | `power` | 24 | 0.1274 | 0.1211 | 2.000 | +0.000, +0.125 |
| `power` | `power` | 28 | 0.1361 | 0.1303 | 2.250 | +0.000, -0.500 |
| `delete` | `trash-2` | 24 | 0.0420 | 0.0420 | 2.000 | +0.000, +0.000 |
| `delete` | `trash-2` | 28 | 0.1464 | 0.1357 | 2.250 | -0.250, +0.125 |
| `load` | `arrow-down-to-line` | 24 | 0.0652 | 0.0652 | 2.000 | +0.000, +0.000 |
| `load` | `arrow-down-to-line` | 28 | 0.1374 | 0.0924 | 2.250 | +0.000, +0.375 |
| `unload` | `arrow-up-from-line` | 24 | 0.0652 | 0.0652 | 2.000 | +0.000, +0.000 |
| `unload` | `arrow-up-from-line` | 28 | 0.1520 | 0.0556 | 2.125 | +0.000, -0.500 |
| `heat` | `thermometer` | 24 | 0.0967 | 0.0872 | 2.000 | +0.000, -0.375 |
| `heat` | `thermometer` | 28 | 0.1915 | 0.1189 | 2.250 | -0.500, +0.250 |
| `move` | `move` | 24 | 0.0732 | 0.0732 | 2.000 | +0.000, +0.000 |
| `move` | `move` | 28 | 0.1101 | 0.1101 | 2.250 | +0.000, +0.000 |
| `menu` | `menu` | 24 | 0.0240 | 0.0240 | 2.000 | +0.000, +0.000 |
| `menu` | `menu` | 28 | 0.0721 | 0.0207 | 2.000 | +0.000, +0.000 |
| `sun` | `sun` | 24 | 0.1193 | 0.0950 | 2.125 | +0.000, +0.000 |
| `sun` | `sun` | 28 | 0.1497 | 0.1458 | 2.250 | -0.500, +0.000 |
| `back` | `chevron-left` | 24 | 0.1120 | 0.0901 | 2.125 | +0.000, +0.000 |
| `back` | `chevron-left` | 28 | 0.1529 | 0.0940 | 2.250 | -0.500, +0.000 |
| `fwd` | `chevron-right` | 24 | 0.1118 | 0.0901 | 2.125 | +0.000, +0.000 |
| `fwd` | `chevron-right` | 28 | 0.1529 | 0.0941 | 2.250 | -0.500, +0.000 |
| `down` | `chevron-down` | 24 | 0.1118 | 0.0900 | 2.125 | +0.000, +0.000 |
| `down` | `chevron-down` | 28 | 0.1529 | 0.0941 | 2.250 | +0.000, -0.500 |
| `sort` | `arrow-down-wide-narrow` | 24 | 0.0593 | 0.0593 | 2.000 | +0.000, +0.000 |
| `sort` | `arrow-down-wide-narrow` | 28 | 0.1520 | 0.1179 | 2.250 | -0.125, +0.375 |
| `info` | `info` | 24 | 0.1259 | 0.1259 | 2.000 | +0.000, +0.000 |
| `info` | `info` | 28 | 0.1548 | 0.1319 | 2.250 | +0.000, -0.375 |
| `warn` | `triangle-alert` | 24 | 0.1154 | 0.0931 | 2.125 | +0.000, +0.000 |
| `warn` | `triangle-alert` | 28 | 0.1601 | 0.1127 | 2.250 | +0.000, -0.500 |
| `close` | `x` | 24 | 0.1099 | 0.0899 | 2.125 | +0.000, +0.000 |
| `close` | `x` | 28 | 0.0934 | 0.0934 | 2.250 | +0.000, +0.000 |
| `check` | `check` | 24 | 0.1098 | 0.0922 | 2.125 | +0.000, +0.000 |
| `check` | `check` | 28 | 0.1475 | 0.1060 | 2.250 | -0.500, +0.125 |
| `wifi` | `wifi` | 24 | 0.1447 | 0.1349 | 2.000 | -0.125, -0.125 |
| `wifi` | `wifi` | 28 | 0.1313 | 0.1313 | 2.250 | +0.000, +0.000 |
| `wifi_off` | `wifi-off` | 24 | 0.1273 | 0.1249 | 2.000 | -0.125, -0.125 |
| `wifi_off` | `wifi-off` | 28 | 0.1214 | 0.1214 | 2.250 | +0.000, +0.000 |
| `layers` | `layers` | 24 | 0.1475 | 0.1411 | 2.000 | +0.000, +0.125 |
| `layers` | `layers` | 28 | 0.1462 | 0.1332 | 2.250 | -0.500, +0.250 |
| `clock` | `clock` | 24 | 0.1229 | 0.1229 | 2.000 | +0.000, +0.000 |
| `clock` | `clock` | 28 | 0.1524 | 0.1332 | 2.250 | -0.500, -0.500 |
| `tune` | `gauge` | 24 | 0.1296 | 0.1275 | 2.000 | +0.000, -0.125 |
| `tune` | `gauge` | 28 | 0.1486 | 0.1255 | 2.250 | -0.500, +0.125 |
| `dry` | `flame` | 24 | 0.1442 | 0.1330 | 2.000 | +0.250, -0.125 |
| `dry` | `flame` | 28 | 0.1325 | 0.1272 | 2.250 | +0.000, -0.500 |
| `filament` | `spool` | 24 | 0.1431 | 0.1431 | 2.000 | +0.000, +0.000 |
| `filament` | `spool` | 28 | 0.1617 | 0.1273 | 2.250 | -0.500, -0.500 |
| `motors_off` | `zap-off` | 24 | 0.1219 | 0.1121 | 2.000 | +0.250, +0.125 |
| `motors_off` | `zap-off` | 28 | 0.1350 | 0.1124 | 2.250 | -0.500, -0.500 |
| `stock` | `monitor` | 24 | 0.0349 | 0.0349 | 2.000 | +0.000, +0.000 |
| `stock` | `monitor` | 28 | 0.1919 | 0.1036 | 2.250 | -0.500, +0.375 |
| `nozzle` | `nozzle` | 24 | 0.0827 | 0.0827 | 2.000 | +0.000, +0.000 |
| `nozzle` | `nozzle` | 28 | 0.1325 | 0.1207 | 2.250 | +0.000, -0.250 |
| `bed` | `bed` | 24 | 0.0752 | 0.0752 | 2.000 | +0.000, +0.000 |
| `bed` | `bed` | 28 | 0.1567 | 0.1300 | 2.250 | +0.000, +0.250 |
| `image-off` | `image-off` | 24 | 0.0697 | 0.0697 | 2.000 | +0.000, +0.000 |
| `image-off` | `image-off` | 28 | 0.1743 | 0.0856 | 2.250 | -0.500, -0.500 |
| `storage` | `hard-drive` | 24 | 0.0625 | 0.0625 | 2.000 | +0.000, +0.000 |
| `storage` | `hard-drive` | 28 | 0.1543 | 0.1325 | 2.250 | -0.500, -0.250 |
| `folder-open` | `folder-open` | 48 | 0.1951 | 0.0484 | 3.000 | -0.500, +0.500 |
| `unplug` | `unplug` | 48 | 0.1210 | 0.0954 | 3.000 | +0.000, -0.500 |
| `triangle-alert` | `triangle-alert` | 48 | 0.1588 | 0.0845 | 3.000 | -0.500, -0.500 |
| `power` | `power` | 48 | 0.1477 | 0.0928 | 3.000 | -0.500, -0.250 |
| `move` | `move` | 48 | 0.1619 | 0.0733 | 3.000 | -0.500, -0.500 |
| `circle-alert` | `circle-alert` | 16 | 0.1768 | 0.1758 | 1.500 | -0.375, -0.125 |
| `triangle-alert` | `triangle-alert` | 16 | 0.1986 | 0.1627 | 1.500 | -0.500, +0.375 |
| `circle-dot` | `circle-dot` | 24 | 0.1270 | 0.1270 | 2.000 | +0.000, +0.000 |
| `circle-dot` | `circle-dot` | 28 | 0.1560 | 0.1273 | 2.250 | -0.500, -0.500 |
| `disc` | `disc` | 24 | 0.1286 | 0.1286 | 2.000 | +0.000, +0.000 |
| `disc` | `disc` | 28 | 0.1583 | 0.1252 | 2.250 | -0.500, -0.500 |
| `cylinder` | `cylinder` | 24 | 0.1009 | 0.1009 | 2.000 | +0.000, +0.000 |
| `cylinder` | `cylinder` | 28 | 0.1826 | 0.1030 | 2.250 | -0.500, -0.375 |
| `power-off` | `power-off` | 24 | 0.1176 | 0.1176 | 2.000 | +0.000, +0.000 |
| `power-off` | `power-off` | 28 | 0.1338 | 0.1235 | 2.250 | -0.500, -0.500 |
| `octagon-pause` | `octagon-pause` | 24 | 0.0736 | 0.0736 | 2.000 | +0.000, +0.000 |
| `octagon-pause` | `octagon-pause` | 28 | 0.1861 | 0.1215 | 2.250 | -0.500, -0.500 |
| `app-window` | `app-window` | 24 | 0.0253 | 0.0253 | 2.000 | +0.000, +0.000 |
| `app-window` | `app-window` | 28 | 0.1985 | 0.1014 | 2.250 | -0.500, -0.375 |
| `undo-2` | `undo-2` | 24 | 0.1015 | 0.0938 | 2.000 | +0.125, +0.000 |
| `undo-2` | `undo-2` | 28 | 0.1541 | 0.1110 | 2.250 | -0.500, -0.375 |
| `monitor-smartphone` | `monitor-smartphone` | 24 | 0.0585 | 0.0585 | 2.000 | +0.000, +0.000 |
| `monitor-smartphone` | `monitor-smartphone` | 28 | 0.1801 | 0.1228 | 2.250 | +0.375, -0.500 |
| `heater` | `heater` | 24 | 0.0861 | 0.0622 | 2.125 | +0.000, +0.000 |
| `heater` | `heater` | 28 | 0.1731 | 0.1281 | 2.250 | -0.500, -0.250 |
| `thermometer-sun` | `thermometer-sun` | 24 | 0.1123 | 0.1084 | 2.000 | +0.000, -0.125 |
| `thermometer-sun` | `thermometer-sun` | 28 | 0.1772 | 0.1333 | 2.250 | -0.500, -0.125 |
| `wind` | `wind` | 24 | 0.0780 | 0.0742 | 2.000 | +0.125, +0.000 |
| `wind` | `wind` | 28 | 0.1452 | 0.1362 | 2.250 | -0.500, +0.000 |
| `sliders-horizontal` | `sliders-horizontal` | 24 | 0.0490 | 0.0490 | 2.000 | +0.000, +0.000 |
| `sliders-horizontal` | `sliders-horizontal` | 28 | 0.1730 | 0.1214 | 2.375 | -0.500, -0.500 |
| `arrow-up-down` | `arrow-up-down` | 24 | 0.0680 | 0.0680 | 2.000 | +0.000, +0.000 |
| `arrow-up-down` | `arrow-up-down` | 28 | 0.1246 | 0.1192 | 2.250 | +0.000, -0.375 |
| `list-filter` | `list-filter` | 24 | 0.0341 | 0.0341 | 2.000 | +0.000, +0.000 |
| `list-filter` | `list-filter` | 28 | 0.0782 | 0.0428 | 2.125 | -0.500, +0.000 |

<!-- END GENERATED CRISPNESS -->

## 24 px design notes

- The interior arcs in `disc-3` add detail to the filament spool but compete with its hub in gray. The simpler `disc` keeps an open hub and a distinct outer rim.
- The slash on `zap-off` crosses several short diagonals. `power-off` has a cleaner silhouette where a separate label identifies the motor action.
- The 24 px `heater` has tightly spaced elements around the vents. The current `flame` has a more open silhouette and works with a Dry label.
- The inherent rightward bounding box of `play` leaves room for its heavy left edge. The 24 px `monitor-smartphone` candidate also has an asymmetric outline from the smaller foreground screen.

## License

The source SVGs are from Lucide v0.460.0 and are distributed under ISC. See `LICENSE` for the copyright and permission notice. `nozzle.svg` and `bed.svg` are project-authored.
