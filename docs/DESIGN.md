# Design

The target is the fit and finish of a flagship printer screen or a phone UI on hardware that has no GPU. Every
visual decision is made against two constraints: it has to read clearly at arm's length on a 217 PPI panel, and
it has to be cheap enough to draw at the panel's 76 Hz on one Cortex-A7.

- The full token and component spec is in [design/SPEC.md](design/SPEC.md): colour, type scale, spacing,
  radii, components, screen redlines and state rules.
- The early interactive mockup is in [design/mockups/ui-v7.html](design/mockups/ui-v7.html). It records the
  original intent, and the shipped r5.1 system supersedes it where they differ.

## Principles

1. **One glance, one answer.** Every screen leads with the thing you came for: time left, the loaded filament,
   or the next action. Everything else is secondary type.
2. **Flat and exact.** Flat fills on a pure black base, no shadows, gradients or blur, and no runtime image scaling.
   XRGB8888 scanout means colours land exactly, with no 565 banding.
3. **Real objects, real colours.** The printer and the ACE Pro are photoreal renders. Spools and the feed-tube
   strand show the filament's real colour. Accent hues are clamped away from the reserved status colours
   (good, warn, bad), so filament never reads as an error.
4. **Feedback before work.** Touch-down applies the pressed fill and prioritizes its frame. Even when both
   touch edges are buffered, the pressed frame reaches scanout before release can run a command or rebuild.
   Destructive actions need a visible 1-second hold.
5. **Plain language.** Errors say what happened and what to do next ("Home the printer first"). Raw Klipper
   messages are kept as secondary detail.

## Visual system at a glance

| Token group | Summary |
|---|---|
| Surfaces | Pure black base plus a small ladder of flat greys (`S`, `S2`, `S3`) for cards, pressed states and tracks |
| Text | `TX` (primary), `TX2`, `TX3` (secondary and tertiary) |
| Disabled action text | Use `TX3` for a disabled title with a reason and `TX_DISABLED_SUB` (`#7e848d`) for the reason. The reason has 4.76:1 contrast on `DIM`. |
| Status | Reserved good / warn / bad hues, never reused for filament |
| Type | Inter (Medium, SemiBold, Bold, ExtraBold) through `tiny_ttf`, 8 instances in total, with tabular numerals for live values |
| Spacing | 4 px base grid, concentric radii (inner = outer − padding) |
| Icons | Lucide geometry, pixel-fitted at 16 / 24 / 28 / 48 px into A8 packs, with 12 / 16 px chip masks ([tools/icons](../tools/icons/)) |

<p align="center"><img src="media/screens/icon-rendering.png" width="960" alt="Before and after crops of panel icons at 1× and 4× nearest-neighbour"></p>

The Medium, SemiBold and ExtraBold font files map digits to Inter's tabular glyphs for tiny_ttf. Right-aligned
and centred readings use fixed-width fields. In left-aligned copy, separators follow the visible digits. To rebuild
the font mappings, run `python3 tools/assets/tabular_inter.py` with fontTools installed.

<p align="center"><img src="media/screens/home-old.png" width="49%" alt="Earlier app, Home"> <img src="media/screens/home.png" width="49%" alt="Current Home"></p>
<p align="center"><em>Home before (left) and after (right).</em></p>

## Motion

The motion tokens live in `app/ui_motion.py`.

| Use | Token | Behaviour |
|---|---|---|
| Touch-down | immediate | The pressed fill is applied in the input callback. Hit areas never move. |
| Release | `PRESS_OUT = 0.13 s, spring_out` | Eases back to the current resting fill |
| Tune and Wi-Fi sheets | Up to 40 ms | Slide up 24 px in up to two steps after the first paint. Close in one redraw. |
| Dialogs and error cards | `MODAL_IN`, up to 75 ms | Slide up 10 px and fade to full opacity. Close in one redraw. |
| Info banners | `BANNER_IN` / `BANNER_OUT`, 180 / 100 ms | Text is visible on the first frame. Slide into place and exit at the top edge. |
| Small state changes | `SWAP`, 180 ms | Cross-fade Print pause/resume regions, file chips, and Wi-Fi network changes. Files paging and Start use cuts. |
| Rail transition | slide, 7 slots (~92 ms) / fade, 17 slots (~223 ms) | Primed NEON composite at 76.22 Hz. LEAN mode uses cuts. |
| Modal scrim | black at opacity 204 | Reaches its resting shade on the first frame and freezes live widgets underneath. |
| Hold | `HOLD_SECONDS = 1.0` | A 4 px underline appears in the first pressed frame and grows across the button. `BAD` for destructive actions. |
| Dim / wake | 280 ms down, 180 ms up | The wake ramp writes its first step when a completed frame is ready. The wake contact is consumed through lift. |
| Live progress | `PROGRESS_STEP_PX = 3`, `LIVE_PROGRESS` | Visible print progress eases over 130 ms, with a 3 px bar threshold. The Print warm-up bar moves in the same LEAN refresh as the temperature. |
| Info banner | `BANNER_SECONDS = 6.0` | Dismissed on tap |
| Files paging | `PAGE_SWIPE = 52`, `PAGE_DOMINANCE = 1.6`, `TAP_SLOP = 12`, `PAGE_JITTER_PX = 4` | The grid follows horizontal movement with a 4 px gap. Small reversals hold the grid in place, and release can turn one page |
| Scroll edges | `EDGE_TRAVEL_PX = 32`, `EDGE_GAIN = .55` | Clipped list and picker content follows the finger within bounds and resists at the edges |
| Settle / flick | `SETTLE = 0.22 s spring_out`, `FLICK = 0.28 s ease_out` | Paging, list coast and edge rebound; LEAN mode cuts to the settled position |

New animated controls accept input after their first visible refresh. A press freezes their position and
starts any hold immediately. On release the animation resumes at the elapsed position, so the surface may
jump directly to its endpoint. A dismissed banner loses its hit targets as soon as it starts to leave.
Modal entries and region swaps settle early after two consecutive animation steps more than 20 ms apart.

Set `KOBRA_SURFACE_MOTION=off` to disable these effects, or give a comma-separated list of enabled effects
from `sheet,dialog,banner,swap`. All four are enabled by default.

## 3D renders

The printer and the ACE Pro are modelled procedurally in Blender (see [model3d/](../model3d/)) and rendered with
Cycles. The documentation gallery uses native 3840 px-wide renders. For the panel, `post.py` downsamples
supersampled renders with Lanczos, then applies an unsharp mask, a highlight shoulder,
dark-only TPDF dither and a toe to pure black. Edges stay clean on the panel's black background, with no halos
and no banding. A bake-time 6-bit ordered dither matches the panel glass.

| | | |
|---|---|---|
| <img src="media/renders/front_right.png" alt="Front right" width="260"> | <img src="media/renders/front_left.png" alt="Front left" width="260"> | <img src="media/renders/rear_right.png" alt="Rear right" width="260"> |
| Front right, white filament | Front left | Rear, filament hub |
| <img src="media/renders/front_right_light_off.png" alt="Light off" width="260"> | <img src="media/renders/front_right_red.png" alt="Red filament" width="260"> | <img src="media/renders/ace.png" alt="ACE Pro" width="260"> |
| Chamber light off | Red filament | ACE Pro, Filament screen still |

**How the runtime assets are built:**

- **Home hero.** A 72-frame turntable, 340×428, elevation 18°, in two light states. Each frame carries a filament
  strand patch and an A8 tint mask, so the app can recolour the feed tube to whatever is loaded. The studio
  renders at 4× supersampling. Home draws the finished LZ4-packed XRGB8888 frames at native panel size
  (`app/hero/kobra_printer/`).
- **ACE Pro.** One straight-front still, 384×296. A base with all spools black, plus per-slot additive spool masks,
  empty-bay patches for every run of adjacent empty slots, and per-slot tray-LED glows (`app/assets/ace/`).
- **Boot frames.** The same turntable baked into panel-native boot frames by `native/boot_player/build_frames.py`.

<img src="media/renders/home-hires-before-after.png" alt="Home hero before and after at 4× nearest-neighbour" width="760">

### Hero r4.1 and live status faces

The r4.1 release shipped the printer pack (`63aed96f15af…`) and the v5 ACE pack (`ce53f18d015a…`). The printer was
re-rendered with softer studio lighting and a low-reflectance cover on the door and the display, so the printer's
own screen stays legible. The chamber lamp in the model follows the printer's real light. The strand renders with a
minimal-alpha patch, so every filament colour, including black and white, stays visible against the empty tube.

<img src="media/renders/home-r41-before-after.png" alt="Home hero before and after r4.1" width="760">

The base frames render the display off. On the 36 frames where it faces the camera, the pack carries a per-frame
gain and UV layer, and `libhero_display.so` composites a status face onto it: Ready, Printing, Paused,
Heating, Error, Runout or Offline. The face becomes visible again when the model returns to its front pose.
Home's active job card and filament runout ring still show job and slot details while the model faces away.
The Print, error and offline screens show their own status and recovery information.
During a print only the display tile is re-composited. The angle, lamp pose and base frames stay fixed.

<img src="media/renders/status-faces-r41-states.png" alt="Status faces on the hero's screen" width="760">

The r4.2 faces widen the progress ring to 14 px with round caps, put it on a darker track, and give Heating its own
`HEAT` hue. The live printing ring and progress bars use `SILVER` across spool
colors. The r4.3 face manifest draws Runout in amber `WARN`
instead of `BAD`, matching the app's amber for paused and runout states. The face masks are unchanged.

The face builder bakes coverage masks for the shipped turntable's screen footprints. Front-facing poses
use the original 200×120 Lanczos mask and sampler. As the screen turns away, the masks taper the
ring and text coverage for each group of oblique poses. Each pose bilinearly samples its selected
grid and the existing gain layer. The renderer falls back to the previous bank if the new bank exceeds
the texture budget or cannot be decoded. To rebuild the masks and preview PNGs, run
`python3 tools/design3d/integ3d/home/build-status-faces.py --out /tmp/kobra-status-faces` with Pillow
from the repository root. Copy the generated `taper.json` and `taper.bin` to `app/status_faces/`.
The builder uses the bundled Inter ExtraBold font and copies the full-size masks from the previous
bank, `manifest.json` and `faces.bin`.

<img src="media/renders/status-faces-r42-progress.png" alt="Printing and Heating faces, r4.1 and r4.2" width="760">

The boot frames in `app/boot-assets/` are rebaked from the same runtime pack so the boot-to-Home handoff matches
pixel for pixel. New runtime packs need a matching boot-asset rebake. For studio imagery and captured evidence,
see the [documentation media guide](media/README.md).
