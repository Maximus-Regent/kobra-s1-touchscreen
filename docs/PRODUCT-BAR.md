# Product bar (owner, 2026-12-02) — acceptance criterion for every track

"I want this to feel like a super high-end, polished UI."

- **One product.** Motion, design, pipeline, render and 3D must produce one coherent experience.
  - ONE motion language: the same easing curves, durations and press response everywhere.
    Owner of the motion tokens: the `motion` track (`scratch/perf/motion/`, write them down as
    MOTION-TOKENS in its REPORT.md / a constants block). Everyone else uses them.
  - ONE visual system: shared tokens for spacing, radii, type scale and colours.
    Owner: the UI design lead (`scratch/design/SPEC.md`). Everyone else uses them.
  - The 3D hero must feel native to the UI (same corner radii/spacing/colours around it, same motion
    easing for auto-rotate settle/flick), not pasted on.
- **Details.** Every state has a deliberate look: loading, empty, error, busy, disabled, offline, dimmed.
  No flashes, no layout jumps when data arrives, no text truncation in normal use, no frame where half a
  screen is drawn. Waking from dim and the first frame after boot must look clean.
- **Quality over quantity.** Cut or hide anything that can't be made to feel premium in time. One crisp
  interaction beats three rough ones.
- **Sign-off covers the whole experience**: a senior-designer Opus review of every screen + hero frames, AND
  a Claude Fable end-to-end polish/usability walkthrough driving real touch sequences on the panel via the
  fake harness. Both report-only; fix and re-run until they sign off.

## Image quality (owner, added later 2026-12-02)
- **Real-object materials at the source**: brushed/anodised aluminium frame, matte-textured shell plastic,
  smoked door glass with true reflection/refraction, textured PEI plate, visibly wound filament strands with
  sheen, screen bezel/screws/vents, ACE Pro lid + tray, PTFE tubes. Procedural detail or ≥2–4K textures +
  bump/normal maps. No flat CG plastic. Compare to `project/model3d/refs/` at 100 %.
- **Sharp on the panel**: render 2–4× final pixel size, enough Cycles samples, denoise without smearing,
  Lanczos downscale + light tuned sharpening, lossless PNG/ARGB (no JPEG/palette artefacts). Verify by panel
  screenshot zoomed in. Hero as large as the Home layout allows.
- **Every other image too**: file thumbnails from the largest embedded plate image, downscaled well, never
  upscaled; icons crisp at their sizes.
- **Memory/speed**: ~90 MB free; 304×404 ARGB ≈ 0.5 MB/frame → 72×2 decoded ≈ 70 MB = impossible. Decide
  frame count/size + decode/cache strategy with pipeline/motion (on-demand decode + small LRU around the
  current angle + neighbour preload, or pre-converted raw cache on flash). Measure RSS on the panel.
- **Final report**: 1:1 panel crops of the 3D hero and of a file thumbnail as sharpness evidence.

## 3D model scope (owner, evening 2026-12-02)
- Home hero = the S1 printer ALONE (the owner's ACE stands next to the printer, not on top).
- The model shows the real colour of the loaded/selected filament from software.
- The ACE Pro appears elsewhere in the OS (Filament screen), with each slot's real colour and the active slot highlighted.
