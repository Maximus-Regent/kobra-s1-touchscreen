# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).
Every PR updates the `Unreleased` section.

## [Unreleased]

### Fixed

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

- Ship the r4.1 printer hero pack (`63aed96f15af…`) and ACE pack (`ce53f18d015a…`): softer studio lighting, a legible
  printer screen, a chamber lamp that follows the real light, and visible strands for every filament colour.
  The printer's screen in the hero shows a live r4.2 status face (`libhero_display.so`), with a compact top-bar
  status when the screen faces away. The boot frames are rebaked from the same pack.

- Restore the frozen source for the optional `libinstant_fx.so` fallback and document the app import layout.

### Changed

- Record integration layers L17.6 through L17.9-REL in [docs/VERSIONS.md](docs/VERSIONS.md) and use 12-character
  manifest prefixes throughout. The app tree now matches frozen `L17.9-REL`.

- Mirror only the confirmed KMS damage into fb0 after the 500 ms quiescence window, instead of copying the whole
  1.5 MB frame on every small telemetry update. The first image, full updates and external frames still mirror
  the whole frame.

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
