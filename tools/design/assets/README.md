# Design assets

Everything the visual system ships besides code. The rules live in `../SPEC.md` §1.2 (icons) and §1.4
(images); this file says what's here, which glyph means what, and how the app loads it.

## Icons: one family, pre-rendered

**Lucide** (ISC license, `src-lucide/LICENSE`, v0.460.0), outline, round caps and joins, on a 24-unit grid. It
matches Inter's stroke and the approved mockups. Material Icons (the baseline's filled font) is retired.

The icons ship as **pixel-fitted bitmaps**, not a font: each glyph was rasterized at exactly the size the UI
draws it, with sub-pixel offset and stroke width searched so stems land on whole pixels (`icons/README.md`
has the method and the crispness table). The result is pin-sharp at 1:1, with no runtime scaling or font
hinting, and the app needs no icon `tiny_ttf` instances.

| Size | Where | Stroke |
|---|---|---|
| 24 (`IC_S`) | pills, chips, rows, banners, top-bar readings, Controls tabs | 2.0 |
| 28 (`IC_L`) | rail, 72-px and 64-px buttons, error card | 2.25 |
| 48 | large marks: `folder-open`, `unplug`, `triangle-alert`, `power`, `move` | 3.0 |

### The picks (semantic name in `main.py` → Lucide glyph)

| App name | Glyph | | App name | Glyph |
|---|---|---|---|---|
| home | `house` | | load | `arrow-down-to-line` |
| spool (rail Filament and ACE Pro info) | custom spool silhouette | | unload | `arrow-up-from-line` |
| folder (rail Files) | `folder` | | dry | `flame` |
| controls | `sliders-horizontal` | | heat | `thermometer` |
| settings | `settings` | | move | `move` |
| menu | `menu` | | sort | `arrow-down-wide-narrow` |
| sun (Light) | `sun` | | back / fwd / down | `chevron-left` / `-right` / `-down` |
| pause / play | `pause` / `play` | | info / check | `info` / `check` |
| stop | `square` | | warn / alert | `triangle-alert` |
| tune | `gauge` | | wifi | `wifi` |
| again (Print again) | `rotate-ccw` | | stock (Stock screen) | `monitor` |
| restart (screen, firmware) | `refresh-cw` | | motors (Motors off) | `power-off` |
| power (Reboot) | `power` | | nozzle / bed | custom hotend / bed on the Lucide grid (`icons/src/`) |
| delete | `trash-2` | | empty / offline | `folder-open` / `unplug` (48) |
| file (missing thumbnail) | `image-off` | | storage | `hard-drive` |

Rinkhals uses `layers`. See `icons/candidates.png` for icon studies and the spool section below for colored spools.

Color comes from the text it sits with (`TX`, `TX3`, `ONPRI`, `BAD`, `TXOFF`); the only colored icon is the
Light pill's sun (`LIGHT`) when the light is on.

### How the app loads them

`icons/icons.pack` (A8, 82,496 bytes for 109 glyphs and a 16 px chip-separator mask) + `icons/icons.json` (offset, w, h,
stride per `name_size` key). `main.py` class `Icons` reads both once and builds an `lv_image_dsc_t` per icon on
first use (~1 KB each). `icon(parent, name, x, y, size, color)` draws it with `image_recolor` at opa 255.
`icons/icons_argb.pack` is the same set as ARGB8888 (white + alpha), selectable with `KOBRA_ICON_FMT=ARGB`, in
case A8 recoloring misbehaves on some LVGL build. The panel build uses A8.

Fallback uses `lucide-sub.ttf`, a 40-glyph subset with its name-to-code-point table in
`lucide-sub.json`. Custom glyphs use the closest available font symbol in fallback mode.

Run `bash tools/build-r4-assets.sh` from the design workspace in WSL to regenerate the icon bitmaps,
Lucide subset and spool pack and stage them in `app/assets/`. The pack builder uses Python 3,
NumPy, Pillow, Cairo/librsvg and FontTools. SVG sources are in `icons/src/`.

## Colored spool bitmaps

[`tools/icons/build.sh`](../../icons/build.sh) bakes the 28/32/40/48/56/88 px assets with Pillow and writes
`tools/icons/spools.pack`. Each native size stores light shading, dark winding lift, silhouette
coverage, flange and highlight masks, and fixed hub RGBA. The generator supersamples the flange,
windings and continuous 2 px hub rim with three inset ticks, then downsamples to the exact display size.

`main.py` composites the planes into XRGB8888 at each needed size, filament color and backing surface.
LVGL draws one opaque blit per spool. The cache holds up to 48 entries and the visible widgets retain
their own references. Pressed states swap to an opaque image baked against the pressed surface.
Dark filament uses the lifted `#1a1b1e` body, lighter rings and a silver flange with a top-left highlight.
Empty, missing and runout use 3 px vector rings.

## Fonts

`src-fonts/`: Inter (OFL) Medium, SemiBold, Bold, ExtraBold. These are the same files the deployed app loads
from its `fonts/` directory. The type scale uses eight (size, weight) pairs. HERO has a 20-entry
glyph cache and preloads the ten digits and degree sign at startup. The Medium, SemiBold, Bold and
ExtraBold files contain U+2212. File names with CJK use the printer's Noto Sans CJK aligned to the Inter
baseline and line pitch.
`MaterialIcons-Regular.ttf` is kept for the before/after comparison sheets only.

## Images

- `hero.bin` (in `../app/assets/`): one 304×404 frame of the 3D printer, XRGB8888 LVGL `.bin`, to hold the
  hero box in the prototype. The 3D lead owns the real turntable frames (`scratch/design3d/`).
- File thumbnails are generated on the printer, not shipped (SPEC §6, `../thumbs/`).
