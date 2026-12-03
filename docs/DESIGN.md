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
4. **Feedback before work.** A press paints on touch-down, in the input callback, before any command or
   rebuild runs. Destructive actions need a visible 1-second hold.
5. **Plain language.** Errors say what happened and what to do next ("Home the printer first"). Raw Klipper
   messages are kept as secondary detail.

## Visual system at a glance

| Token group | Summary |
|---|---|
| Surfaces | Pure black base plus a small ladder of flat greys (`S`, `S2`, `S3`) for cards, pressed states and tracks |
| Text | `TX` (primary), `TX2`, `TX3` (secondary and tertiary) |
| Status | Reserved good / warn / bad hues, never reused for filament |
| Type | Inter (Medium, SemiBold, Bold, ExtraBold) through `tiny_ttf`, 8 instances in total, with tabular numerals for live values |
| Spacing | 4 px base grid, concentric radii (inner = outer − padding) |
| Icons | Lucide geometry, pixel-fitted at 24 / 28 / 48 px into A8 packs ([tools/icons](../tools/icons/)) |

<p align="center"><img src="media/screens/home-old.png" width="49%" alt="Earlier app, Home"> <img src="media/screens/home.png" width="49%" alt="Current Home"></p>
<p align="center"><em>Home before (left) and after (right).</em></p>

## Motion

The motion tokens live in `app/ui_motion.py`.

| Use | Token | Behaviour |
|---|---|---|
| Touch-down | immediate | The pressed fill is applied in the input callback. Hit areas never move. |
| Release | `PRESS_OUT = 0.13 s, spring_out` | Eases back to the current resting fill |
| Surfaces (tabs, dialogs, banners) | `0.0` | Commit the whole surface in one redraw. Rail changes use cached cuts or FX60 slides. |
| Rail transition | slide, 22 frames (~289 ms) / fade, 17 frames (~223 ms) | Primed NEON composite at 76.22 Hz. LEAN mode uses cuts. |
| Modal scrim | black at opacity 204 | Freezes live widgets underneath. Queued rebuilds apply on dismiss. |
| Hold | `HOLD_SECONDS = 1.0` | A 4 px underline grows across the button. `BAD` for destructive actions. |
| Wake | `WAKE_SWALLOW_S = 0.4` | The wake touch never triggers an action |
| Live progress | `PROGRESS_STEP_PX = 3` | The bar moves only when the change reaches 3 px |
| Info banner | `BANNER_SECONDS = 6.0` | Dismissed on tap |
| Files paging | `PAGE_SWIPE = 52`, `PAGE_DOMINANCE = 1.6`, `TAP_SLOP = 20` | The arrow acknowledges the swipe before the page swaps |
| Settle / flick | `SETTLE = 0.22 s spring_out`, `FLICK = 0.28 s ease_out` | Hero rotation and paging |

## 3D renders

The printer and the ACE Pro are modelled procedurally in Blender (see [model3d/](../model3d/)) and rendered with
Cycles at 2× supersampling. Then `post.py` applies a Lanczos downsample, unsharp mask, highlight shoulder,
dark-only TPDF dither and a toe to pure black. Edges stay clean on the panel's black background, with no halos
and no banding. A bake-time 6-bit ordered dither matches the panel glass.

| | | |
|---|---|---|
| ![Front right](media/renders/front_right.png) | ![Front left](media/renders/front_left.png) | ![Rear right](media/renders/rear_right.png) |
| Front right, white filament | Front left | Rear, filament hub |
| ![Light off](media/renders/front_right_light_off.png) | ![Red filament](media/renders/front_right_red.png) | ![ACE Pro](media/renders/ace.png) |
| Chamber light off | Red filament | ACE Pro, Filament screen still |

**How the runtime assets are built:**

- **Home hero.** A 72-frame turntable, 336×428, elevation 18°, in two light states. Each frame carries a filament
  strand patch and an A8 tint mask, so the app can recolour the feed tube to whatever is loaded. Frames ship as
  zlib-packed XRGB8888 (`app/hero/kobra_printer/`).
- **ACE Pro.** One straight-front still, 368×280. A base with all spools black, plus per-slot additive spool masks,
  empty-bay patches for every run of adjacent empty slots, and per-slot tray-LED glows (`app/assets/ace/`).
- **Boot frames.** The same turntable baked into panel-native boot frames by `native/boot_player/build_frames.py`.

A re-render with softer studio lighting (`model3d/blender/kobra/studio.py`) is in progress. It keeps the printer's
own touchscreen legible in the render. Swapping in new stills is a file replacement in `docs/media/renders/`
(see [media/README.md](media/README.md)). New runtime packs also need a matching boot-asset rebake.
