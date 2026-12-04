# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).
Every PR updates the `Unreleased` section.

## [Unreleased]

### Added

- Render Arabic and Hebrew filenames and show visible hints for explicit direction controls.
- Show directory context when file titles match and let users inspect the full path on Start.

- Build reproducible first-install and update packages in GitHub Actions, with SHA-256 sidecars and
  optional draft release assets. Document the prebuilt install path for published releases.

- Add a Linux host soak and short regression for UI resource growth across repeated workflows.
- Run repository verification, Python unit tests and headless App checks in GitHub Actions.
- Document first-time touchscreen setup from a Git LFS checkout, including version and SSH checks, first boot,
  updates and stock-screen recovery.
- Add a deterministic host screenshot matrix with layout checks, peak RSS and visual comparison against a Git ref.
- Record the [Wave 3 panel results](docs/PERFORMANCE.md#wave-3-panel-results) and document the shared panel
  lock and reboot hold in the [hardware runbook](docs/RUNBOOK.md#testing-on-the-hardware).
- Open read-only Wi-Fi details from Settings to see the full network name, IP address and signal strength.
- Add a single host regression suite runner with per-check logs and a host-only hero codec build.

- Detect label ink and hit-box collisions in the host screenshot audit. Check clipping using actual
  glyph masks from Inter and the printer’s CJK font, and run both layout checks in the host suite.
- Audit collisions involving images and decorative boxes, and detect layer widgets covering active
  controls. Exercise wrapped text and right-edge clipping in the default host fixtures.

### Changed

- Taper the Home hero's status lettering and ring through the side angles. Release the face atlas
  and progress track under memory pressure while keeping the visible tile, and use the previous
  face bank if the new bank cannot be loaded.
- Keep the Move grid visible and locked while homing, and disable temperature minus when its heater is off.
- Right-align Arabic and Hebrew filenames, keep file extensions intact, and show a diamond for
  unsupported characters. Persian joining controls stay invisible. Release fallback font files and
  glyph caches under memory pressure.
- Sharpen the near-front Home status face, taper ring coverage through the oblique poses, and
  release the overlay pack index and file under memory pressure.
- Check that the original file is still available before enabling Print again. Show catalogue
  errors in Files and let users retry the file-list read while keeping available files visible.
- Fit Home status-face strokes to each turntable pose and finish the ACE artwork with pixel-aligned
  badge lettering and frame-anchored RGB666 noise.

- Show command banner text on its first frame, reduce Tune and Wi-Fi sheet redraws, and start waking the
  backlight as soon as the current frame is ready.
- Prepare Filament's ACE image inputs during idle when memory allows, and redraw distant bay LEDs separately.
- Keep Delete, Stop, Reboot and Stock screen labels readable while their hold buttons are pressed.
- Read Home hero overlays for each pose together through one open pack, with per-read integrity checks.
- Refresh Wi-Fi detail values in place and schedule idle glyph warm-up and heap trim independently.
- Recolour spool icons in a native pixel kernel and bound their decoded cache by bytes to reduce first-paint
  work on Start and Print.
- Prepare Files and Print preview pixels in a native worker helper, including when the vendor scaler
  is unavailable. Keep the existing thumbnail colors, cache format, and worker priority.
- Require a separate hold confirmation before printing with unverified file material or slot assignments.
- Paint the visible Files page before warming its neighbor, reuse filename layouts, and retain prepared grid pixels through drag settle.
- Update the active Move button in place during a jog and reuse touch callback trampolines across widgets.
- Fail pull request checks on new or worse screen layout findings and verify CI dependency downloads by SHA-256.
- Reuse a spare Home hero pixel buffer and stop the render timer when a held pose is settled.
- Reverse #42’s glyph reset on entering Print. Keep warmed glyphs across Print and LEAN to improve
  first paint, and clear them under memory pressure. Host testing measured about 170 KiB more live
  LVGL allocations at Print, with settled Print RSS within run-to-run noise.
- Ship CPython 3.11 import caches in the first-install release archive and prepare later Home hero frames
  after first paint. Start Moonraker's background workers without waiting for each thread on the UI.
- Decode the latest Home hero pose on the render tick during a drag and rotate and copy partial KMS
  damage in native code to reduce touch-to-screen delay.
- Bake boot status icons from the touchscreen's shipped icon pack and a fixed loader mask. Rebuild the SSID
  atlas from the shipped Inter font and check the entire boot bundle for drift in the host suite.
- Keep Settings version cards visible while checking firmware and Rinkhals versions, and reserve the firmware
  error's diagnostics column when the technical log is unavailable.
- Defer thumbnail conversion imports until a PNG is needed. Show cached Files tiles while misses decode and
  keep a visible decode running when another tile's metadata arrives. Reuse or decode only the
  Home frame pixels needed for boot handoff.
- Keep hold instructions steady, make command banners easier to dismiss, and identify the filament-runout
  override as “Resume anyway”.
- Re-render the Home printer hero at 4× supersampling with sharper glass and frame edges, visible build-plate
  grain and a clearer toolhead badge. The 340×428 art shares its layout and 72 angles with the rebaked boot
  player. Both light variants retain live filament colour and the printer's status face. Ship LZ4-HC base frames
  with per-frame CRCs and build LZ4-fast tint caches on-device. Tint payloads grow from 11.52 to 22.20 MB per
  colour in the Wave 3 sweep's [#41 arm](docs/PERFORMANCE.md#separate-candidate-arms).
- Center the Home title on the shared top-bar baseline and show its live status face on the printer model.
- Keep Files paging and its neighbouring page under the finger, and use the shared flick and rebound easing for
  Settings, Controls and the start-sheet slot picker. Extended slot catalogs peek past the first four cards.
- Keep slow Files drags moving through small touch increments while filtering jitter on reversals.
  Reuse the adjacent page and its rendered pixels between gestures to reduce grid repaint work.
- Keep reading touch reports while a Files tile or scrollable control's press frame is queued in KMS.
  Defer console framebuffer updates until release and use native copies for full-width KMS damage.
- Fade the panel backlight on idle dim and wake. The first touch only wakes the display, and late filament runout
  wakes it even when the print was already paused.
- Bring up the first warm-start view before warming temperature glyphs and starting Moonraker background workers.
- Restore idle UI scheduling priority as soon as idle telemetry is confirmed. The retained-stock watchdog
  runs off the render thread and exits once it verifies retirement for the current boot.
- Add short opening motion for Tune, dialogs and command error cards, and slide command banners in and out.
  Cross-fade small state changes and add `KOBRA_SURFACE_MOTION` to control the effects.
- Publish new 4K documentation renders and pixel-exact 4× LVGL and panel captures. Restore the inline
  walkthrough evidence and retain the original-size captures. Add clickable 4K README galleries,
  refresh eight screen captures, and check documentation media for private metadata during verification.
- Coalesce Moonraker readings into one live frame, animate progress when it changes, and steady the print ETA.
  Print shows the part fan speed, and pause, resume and completion bypass the live frame delay.
- Give Files pager arrows separate 64 px touch targets and use an A-to-Z icon for alphabetical sorting.
- Keep the Start print preview and choice rows in place while filament requirements load.
- Open the full filename from Start print when the title is shortened.
- Lift dark thumbnail detail at bake time and label unavailable previews in their wells.

### Improved

- Serve lighter 4K previews in the README with click-throughs to the lossless PNGs. Refresh the hero loop
  and the screen captures, including the current paused-runout ETA.
- Sharpen the orange ACE Pro badge on the Filament screen with taller, heavier lettering.
- Name both slots in Filament swap actions, give material and color their own lines in the Start slot
  picker, and show the printer's known IP address when Files is empty.
- Give the Controls tabs distinct 64 px touch targets, explain which axes need homing, and keep the Move layout visible during prints.
- Reduce startup memory on the host by moving cache wiring and shared drawing helpers out of the main module.
  Check the main module's parser token budget during repository verification.
- Use the largest supported plate preview in Files, Start and Print, with a larger crop in Home's
  Newest file card. Cache final-size pixels and read ahead while Files is idle.

### Fixed

- Place filament recovery notices in the standard header banner and restore the rail gap above Print.
- Wait for the reconnect file list before enabling Print again. Show availability on Home’s recent print,
  and align the Files Retry and sort pills with 64 px-high touch targets.
- Keep the filament warning tied to the current print when Moonraker briefly loses its filename.
- Discard an older chamber light acknowledgement when a later request may have changed the lamp without replying.
- Keep valid print and pause status usable when Moonraker supplies an invalid filename. Show unavailable
  metadata immediately for invalid paths and handle deeply nested version replies like other unreadable replies.
- Keep a 72 px-high Print return button in one place throughout filament runout recovery and show the next step after Load.
- Seed the host soak fixture with float file mtimes, matching the Moonraker reply validation, so `soak.py --check` no longer
  times out waiting for Files thumbnails.
- Match Print’s finishing status on Home and acknowledge connection retries while they are pending.
- Show which print speed was requested in Tune and keep the live speed distinct from pending, sent and failed requests.
  Clear a finished receipt when the live speed changes or six seconds elapse.
- Keep the latest acknowledged chamber light state when a later command fails and its readback is lost.
- Keep top-level app JSON metadata ASCII for the Rinkhals app loader.
- Use ‘Shared slot’ consistently on the Start screen.
- Use typographic apostrophes in Move copy, keep the thumbnail index usable when stale files cannot be
  removed, and skip stale Files rail captures or captures with an unreadable input state.
- Publish host hero codec rebuilds atomically and report a missing host codec when staging App fixtures.
- Keep the Home hero frozen while Start is pending, and restore scrubbing after a rejected or cancelled start.
- Keep the full shared-slot caption visible on the Start print filament tiles.
- Stabilize the host reconnect, Print telemetry and backlight checks, and cover Controls handler
  restoration and the Home hero's print freeze in the host suite.

- Block jog taps during an active jog and show a wait message. Confirm the chamber
  light after a lost reply and keep its latest acknowledged state visible during a slow readback.
- Diagnose missing host hero codec and animated Home setup failures in the growth-deadline check.
- Preserve the Home hero frame when reopening Home during a print, without scheduling hero decodes.
- Keep the current print speed visible in Tune, including speeds between presets, and give the Print
  action a short caption that stays in place while a setting is pending.
- Clarify live Print progress with a finishing state, a day on overnight estimates, and separate heat-up labels.
  Keep the progress marker inside the bar and use the same percentages on Home and Print.
- Show Heating, Printing and Paused at a fixed position on Home, and keep material family and grade visible
  on Home, Filament, Start, the slot picker and Print.
- Keep rapid Files rail returns animated after the first visible thumbnail batch by refreshing the cached frame from scanout.

- Require 64 MiB of free flash before warming a rich tint pack to leave room for print files and logs.
- Fall back to a smaller embedded 3MF plate preview when the largest image is corrupt.
- Keep the screen responsive when Moonraker sends malformed, oversized, late or fragmented replies. Unreadable
  print status shows "Retrying…" and locks Resume, including the runout hold, until it is readable again.
  A reply that is not a valid acknowledgement is reported as unconfirmed. The requests the screen sends are unchanged.
- Fit Home print progress and time remaining on two fixed lines with 16 px of card padding.
- Skip five-second telemetry refreshes on idle browse tabs. Keep the fallback during an active print or on Done.
- Show the no-preview icon on Print when the file's metadata arrives without a preview.
- Open Files from Done when the original file has been removed, match bed temperature rounding
  between Done and the header, and keep the Print preview visible during a runout warning.

- Release temporary LVGL text measurement points so Files paging and other screen updates keep memory bounded.

- Honor rapid chamber light taps with at most one queued follow-up. Explain that an identical jog tap must
  wait for the current move to finish.

- Release the hero touch buffer when the Home view is retired.
- Keep the host soak aligned with the Start slot row and run it at low priority.

- Stabilize live temperatures, percentages, remaining time, layer counts and clocks with tabular figures.
  Cap the Inter glyph caches, rasterize common glyphs during idle and clear the caches under memory pressure.

- Distinguish a loading file catalog from an empty one, improve disabled-action captions and active dryer
  status, and refine Move, Tune, slot picker and recovery layouts. Give long notices a two-line banner and
  clarify the print completion and screen recovery copy.

- Fit UI icons at their native canvas sizes with consistent stroke weights. Give the Files empty state,
  offline card and inline matching checks native bitmaps, center the Start slot controls and bake sharper spool edges.

- Present press feedback before dispatching a buffered release, including on the ACE bays, modal backdrops
  and jog hints. Show hold progress in the first pressed frame and dispatch rail navigation as soon as LVGL
  finishes the tap.

- Polish walkthrough-3 print and filament states. Show when a replacement spool needs loading, suppress that prompt
  while filament is moving, and keep the empty-slot warning after a held Resume until the feed is confirmed. Steady
  heater selection when the temperature gaps are close. Home shows material, color and load status together, the
  empty tube is darker, and print progress is silver across spool colors.

- Show pending feedback on printer controls, suppress identical requests in flight, and keep actionable error
  cards alongside short failure toasts. Keep the lamp tappable during readback and reset Moonraker's retry delay
  as soon as fresh status returns.

- Release unused rail snapshots under soft memory pressure, trim the heap after cache shedding, and
  let new asset caches register their footprint and shed callback with the adaptive memory policy.
  Reuse procfs descriptors for memory admission and skip PSI polling on kernels without PSI support.

- Ship the pinned ARM `fx_snapshot.so` (`b0cab191175b…`) in the app, with its LVGL source and build script.
  Stock LVGL lacks `lv_snapshot_take_to_draw_buf`, so without it the app fell back to normal rail navigation,
  with no slides or fades. Panel runs had staged the library separately. The deploy packager now requires
  the pinned binary, and the health trial rolls back a build that logs `Using normal rail navigation`.

- Fix the walkthrough-2 findings:
  - The loaded spool is named by colour and "Loaded", and a runout slot gets an amber ring.
  - The hero tube follows confirmed toolhead telemetry in LEAN and RICH. An unloaded, unknown or unresolved
    slot shows the bare tube. Dark filament gets a one-pixel light rim.
  - After a runout, Resume stays dim until the feed is verified. A short tap shows load guidance. The
    existing one-second hold can still resume. Filament motion blocks both, and a confirmed load restores
    tap-to-resume.
  - Error OK returns Home to Ready. The lamp pill and model follow the confirmed lamp state. Starting uses the
    heating face, and printing parks the model at the front pose.
  - Copy, spacing and colour fixes: after-load wording, the Back to print layout, the Start colour mismatch row,
    the Controls presets hint, "color" spelling and the HEAT colour for heating.

- Keep adaptive cache growth paused until the first browse view sets a finite prebuild deadline. Before, an
  infinite deadline could raise `OverflowError` when the app started on the boot bridge with
  `KOBRA_PRINTMODE=0`, or when an Error view left LEAN after the idle confirmation. The deployed production
  build has the same defect.

- Cancel the pressed visual and any armed hold as soon as the active contact crosses the drag threshold.

- Keep the MMU tool-to-gate map subscribed on Home so rail snapshots can stay fresh across Files navigation.

- Fix runout recovery, colour-aware Matches, offline messages, error mapping, and the Settings network view.

- Update to the frozen `L17.1-touch-grab` layer. The app logs its PID after successfully grabbing the
  touchscreen, supplying the marker that `deploy.sh` requires for staging and the health check.

### Added

- Archive the build sprint's working material from the local workspace:
  - `model3d/`: the r4/r4.1 render code that made the shipped art (product-studio lighting with an AR screen
    cover, the even far-wall feed-tube glow, the ACE flange key-only lighting, and the printer display bake and
    pack), the saved base scene `kobra_s1_combo.blend` in Git LFS, per-module modelling notes and the reference
    source lists. `.gitattributes` now sends `*.blend`, `*.exr`, `*.hdr`, `*.psd`, `*.tif(f)` and
    `model3d/**/textures/*.png` to LFS.
  - `tools/perf/`, `tools/retirement/`, `tools/design/`, `tools/design3d/`, `tools/integ/`, `tools/review/`,
    `tools/ux/` and `tools/dev/`: the per-track harnesses, panel-session scripts, analyzers and verifiers, with each
    track's report and result summaries.
  - `docs/notes/`: the lead's decision log, briefs, reviews, walkthroughs and track reports, with an index.
    `docs/HANDOFF.md`, `docs/PRODUCT-BAR.md`, `docs/SPEED-BAR.md`, draft doc rewrites in `docs/drafts/`, the v6
    UI mockup and four before/after crops in `docs/media/before-after/`.

- Ship the r4.1 printer hero pack (`63aed96f15af…`) and ACE pack (`ce53f18d015a…`): softer studio lighting, a legible
  printer screen, a chamber lamp that follows the real light, and visible strands for every filament colour.
  The printer's screen in the hero shows a live r4.2 status face (`libhero_display.so`), with a compact top-bar
  status when the screen faces away. The boot frames are rebaked from the same pack.

- Restore the frozen source for the optional `libinstant_fx.so` fallback and document the app import layout.

### Changed

- Render the Filament screen’s ACE Pro at 384×296, with clearer smoked glass, sharper spool rims and a legible
  badge at panel scale. Both ACE pack sizes use the same live filament colours, empty bays and selection LEDs.

- Home printer rotation tracks the drag angle with background frame decoding, then coasts and settles
  on release. The decoded cache sheds under memory pressure, and the runtime accepts higher-resolution
  turntable packs with a different frame count and optional LZ4 base frames.

- Run rail fades in the native DRM loop and flip to the existing destination snapshot for the final
  frame of native slides and fades. Compare fade rows with NEON. Mirror only confirmed KMS damage to fb0
  after 500 ms of quiet or 2 s of unmirrored updates when scanout is available. The first image, full updates
  and external frames still mirror the whole 1.5 MB frame.

- Keep scheduler sampling off the tab submit path. Opt-in slide tracing now reads the UI thread's own clocks and
  one scheduler counter, instead of scanning every thread in `/proc`. A thermal-only release reuses the label-only
  projection from the press. The screen load, hero idle rearm and metadata wake run after the slide endpoint.
  On the panel, release to first queue fell from 59.04 / 209.00 ms (p50 / p95, L17.10-REL, tracing on) to
  14.83 / 45.80 ms (tracing off).

- Draw the Runout status face in amber (`WARN`), using the r4.3 face manifest. Lift dark spool tints (HSL
  lightness below 0.30) on the ACE image so black and charcoal spools stay visible in their bays.

- Record integration layers L17.6 through L17.9-REL in [docs/VERSIONS.md](docs/VERSIONS.md) and use 12-character
  manifest prefixes throughout. The app tree now matches frozen `L17.9-REL`.

- Render a stale rail destination and slide to it instead of cutting. Small stale regions are repaired with a
  clipped native redraw into the retained snapshot page (`snapshot_repair.so`, 30 ms budget, override with
  `KOBRA_DIRTY_PREP_MS`). Rail slides run in a native loop that submits frames and consumes DRM completions
  with the GIL released. `KOBRA_NATIVE_RAIL=0` selects the Python loop.

- Use the same eight-vblank slide duration in both directions and retain the existing fade duration.

- Reuse safe tab-cut snapshots after projecting live widgets and checking that rail press feedback has settled.

- Grow RICH caches from memory events, use releasable pixel mappings, and shed the optional buffers when entering LEAN.

- Update deploy and rollback with sequence journal recovery, two verified backups outside the app list,
  a 20-second same-PID health trial, and shared ACE/MMU idle checks. Allow fully idle terminal print states
  and package instant-navigation libraries when present. Include the owner guide and host rehearsal.

### Known issues

- Files drag cadence, Home hero scrub latency, startup time and simulated Print RSS regressed in the
  [Wave 3 panel sweep](docs/PERFORMANCE.md#wave-3-panel-results). Panel rechecks are pending for
  Files drag [#43](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/43),
  hero scrub [#53](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/53),
  and startup and Print RSS [#42](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/42).
  The cold first Files page also missed its thumbnail target.

- Touch-down to settled tab slides misses the 150 ms median gate on four of five tabs by up to 3.1 ms
  (144.2–153.1 ms, 45 ms synthetic contacts, L17.11-REL panel hold). Release to settled is 97.6–106.5 ms. The
  maintainer accepted this miss for the release candidate.

## [0.9.0-rc1] - 2026-12-02

First import of the touchscreen app as a release candidate. It's built from the frozen `L17-adaptive-rich`
integration layer (manifest `6edb5a89…c5dfc8`). See [docs/VERSIONS.md](docs/VERSIONS.md).

### Added

- **Photoreal 3D Home hero.** A 72-frame printer-only turntable in two light states, with drag-to-rotate, idle
  spin and the loaded filament shown in its real colour. The native `hero_tint_worker` pre-bakes tinted frames.
- **ACE Pro Filament screen.** Per-spool tint, empty bays, a selection ring and a bay LED, all composited in the
  same frame.
- **FX60 transitions.** A primed NEON compositor for slides and fades on KMS pages: 71 FPS median slide, first
  flip in ~29 ms.
- **Instant navigation.** Fresh CMA snapshots of rail pages give cached cuts in ~13 ms median.
- **PrintMode.** RICH after 10 s of confirmed idle, LEAN (nice +10, cuts, 2 Hz live updates, shed caches) the
  rest of the time.
- **Adaptive RAM.** Caches grow above 48 MiB `MemAvailable`, soft-shed below 44 MiB and hard-shed below 40 MiB.
  `KOBRA_ADAPTIVE_RAM=0` restores the fixed budget.
- **Native boot player.** Draws the Wi-Fi wait screen before Python starts, with a seamless handoff to Home.
- **Ordered evdev input**, so taps aren't lost during UI stalls. Also slide-off cancel and short Files flings.
- **Moonraker WebSocket client** with subscriptions, keepalive and reconnect backoff.
- **r5.1 visual system** across every screen and state ([docs/design/SPEC.md](docs/design/SPEC.md)).
- **Deploy tooling (release candidate).** Verified backup, atomic `RENAME_EXCHANGE` swap, health checks,
  automatic and manual rollback, plus a host rehearsal.
- **Developer tooling.** Fake-Moonraker harness, touch injector, icon pipeline, Blender scene sources.

### Known issues

- The final paired panel speed hold and a supervised real print are still pending. See
  [docs/RUNBOOK.md#open-items](docs/RUNBOOK.md#open-items).
- Transitions still miss some vblanks at 76.22 Hz.
- The Files six-thumbnail p95 is above target on a warm page turn.

[Unreleased]: https://github.com/Maximus-Regent/kobra-s1-touchscreen/compare/v0.9.0-rc1...HEAD
[0.9.0-rc1]: https://github.com/Maximus-Regent/kobra-s1-touchscreen/releases/tag/v0.9.0-rc1
