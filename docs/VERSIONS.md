# Versions and provenance

Never auto-update a pin. Change a row only on purpose, write down why, and record a verified digest.

## Printer base

| Artifact | Version | SHA-256 | Source |
|---|---|---|---|
| Anycubic stock firmware | **2.7.2.7** | n/a (read from `/useremain/dev/version`) | Anycubic |
| Rinkhals installer (KS1) | `20261123_01_test` | `e33cbe50db03d3ee9856ca4cb3051aaf6fd6af06f8740b29496a9cf3d232af1e` | [rinkhals-community/Rinkhals releases](https://github.com/rinkhals-community/Rinkhals/releases) |
| Rinkhals update (KS1) | `20261123_01_test` | `0bac5accdb57f82eb52f04853e4bf17940dac7a36230aacba7456cee052a8198` | same |

**Why this Rinkhals build:** it's the newest KS1 build. It includes the Kobra S1 warm-reboot hang fix from
`20261118_02_test` and later Moonraker and ACE fixes. Stable `20261101_01` predates the reboot fix. Rinkhals supports
KS1 firmware `2.7.0.9` and `2.7.2.7`.

## App build

| | |
|---|---|
| Release | **Unreleased** (latest tag: `v0.9.0-rc1`) |
| Latest frozen checkpoint | `L17.11-REL` (frozen release candidate) |
| Layer manifest SHA-256 | `ef778fe58a97f41a8e957dcb786344654aa07a24e6de102e8427a86e126cd91e` |
| `main.py` SHA-256 at checkpoint | `8b8b06863d88d3fed24e74394738bd30c02f3b3af8dc0d1900227cdb69a0c807` |
| Repo manifest | [`app/SHA256SUMS`](../app/SHA256SUMS) (verify with `scripts/verify.sh`) |

The runtime files in `app/` are byte-identical to the frozen checkpoint, plus `fx_snapshot.so` (`b0cab191175b`), which
the frozen layers left to the panel runner's staging. Build-time sources move to `native/`,
including `ui_transition_rows.c`, `snapshot_repair.c`, `hero_display.c`, `hero_tint_worker.c` and
[`instant_fx.c`](../native/instant_fx/). The turntable packer moves to `tools/assets/`. The import drops the
`.orig` files, host bytecode and the in-tree build scripts, which are adapted as `native/*/build.sh`.
The repo manifest covers the curated app tree, including the bundled license files.

### Native binaries

| File | SHA-256 | Built from |
|---|---|---|
| `app/artifacts/ui_transition.so` | `76a5ba414344e728c77a8b3c54eb450ff0553ac90a99cc903f02f1504b3e1e3c` | `native/ui_transition/` (r4 native rail pacing, clang 18, uClibc sysroot) |
| `app/artifacts/snapshot_repair.so` | `a25bf28f248326ef268703f50abf8dad05a9f77a7d7edf4b7688e96a9922851d` | `native/snapshot_repair/` (r4, clang 18, uClibc sysroot, pinned LVGL and stock `lv_conf.h`) |
| `app/fx_snapshot.so` | `b0cab191175b3bdb39dfaafbcb27fb680cf95830a22f84d0b856883d3922a76d` | `native/fx_snapshot/` (upstream LVGL snapshot at `b9fafb836e16`, clang 18 + LLD 18, uClibc sysroot). Not in the frozen layers; panel runs staged it separately |
| `app/libhero_display.so` | `344a4bf6bacc2a8f1b0194f14be0455b75088632926f10d6ffa70cb31071c571` | `native/hero_display/` (r4.2 faces runtime, clang 18, uClibc sysroot) |
| `app/hero_tint_worker` | `d994c27522cd1c02bf3bc28ebf44d5e9e64eee60d65a2fb81803e2a6896a8b2a` | `native/tint_worker/` (r4, static ARM, zlib 1.3.1) |
| `app/boot-player` | `58c0e8ecf9e668b3a011ba3a8a8ef9be330dbc0830ecf716829108868e3750c0` | `native/boot_player/` (static) |

`native/SHA256SUMS` carries the same digests.

## Integration layers

The app was assembled as a stack of frozen layers on top of the v2 app. Each layer was replayed, verified on the
host, and, where noted in the [changelog](../CHANGELOG.md), checked on the panel.

| Layer | Change | Manifest SHA-256 (prefix) |
|---|---|---|
| Base | Retained views (Render), press and hold model (Motion), ordered evdev, KMS, thumbnails and turntable (Pipeline), opt-in perf hook | n/a |
| L1 | Touch feel: slide-off cancel, short Files flings | n/a |
| L2 | Native Stop-hold sweep | n/a |
| L3 | Idle: wake deadlines instead of polling | n/a |
| L4b | Files: six retained tiles, size-aware thumbnail cache | n/a |
| L5 | Moonraker WebSocket client | n/a |
| L6 | Startup gating, Home bootstrap, WLAN gate | n/a |
| L7 | Memory bounds, heap trim, OOM adjustment | n/a |
| L8 | Instant navigation snapshots, plus KMS tune, NOFLASH, MEMGATE, SCALER/SCALER2, K3PID, NICE-REBASE, VIEWDEADLINE, MMU, FRESH/HERO/CAPTURE and the boot player | n/a |
| L9 | r5 visual system and printer-only Home hero | `e6657b401969` |
| L10 | Filament r5: ACE composite with per-spool tint | `4f802f1b97fa` |
| L11 | Shared boot, Startup and Offline waiting art | `86a175e08a75` |
| L12 | r5.1 polish, FLASHGATE, native tint worker | `b8f2fa04e8bf` |
| L13 | Review fixes: snapshot stamps, render recovery, tint permissions, cancel cooldown | `20445ef5fceb` |
| L14 | FX60: primed NEON slide and fade | `cc98814f7590` |
| L15 | Memory budget review | `910b1ffad784` |
| L16 | PrintMode RICH/LEAN | `d4b201a67441` |
| L17 | Adaptive RICH memory and the adaptive tint worker | `6edb5a89c2a6` |
| L17.1 | PID-tagged log marker after a successful touchscreen grab | `3f574e45d9b9` |
| L17.1-UX1 | Runout recovery, colour matching and walkthrough fixes | `a330c8f60970` |
| L17.2 | Event-driven adaptive growth and the Files snapshot subscription | `d9aff6e368b0` |
| L17.2-touchfeel | Cancel a press and hold on drag | `07d1cfb00f83` |
| L17.3 | Releasable pixel buffers and LEAN cache shedding | `506f308ca58d` |
| L17.4 | Validate cached cuts against live tab state | `27f0d5327bd8` |
| L17.5 | r4 memory headroom and eight-vblank slides | `e840fe899570` |
| L17.6 | Render-then-slide: project and render a stale destination within 25 ms, then slide | `b695bc8c4ef8` |
| L17.7 | Dirty repair r2 and idle telemetry mirror damage (dirty repair superseded by r4) | `f3632343b88b` |
| L17.8 | Dirty repair r3 with press-time preparation and idle telemetry (dirty repair superseded by r4) | `b0ed7615833e` |
| L17.9 | Dirty repair r4 with native rail pacing, on L17.6, plus idle telemetry | `1a5977370df1` |
| L17.9-ART | ART-r4.1: hero pack `63aed96f15af…`, ACE pack `ce53f18d015a…`, r4.2 status faces, rebaked boot frames | `b5151d32ee26` |
| L17.9-REL | Growth deadline fix, then ART-r4.1 | `c8b339d03104` |
| L17.10-REL | Walkthrough-2 UX fixes (UX2 r2), r4.3 face manifest (runout uses WARN), ACE dark-spool lift | `169cc1162830` |
| **L17.11-REL** | **Tab latency r5: scheduler sampling off the submit path, label-only release projection (release candidate)** | **`ef778fe58a97`** |
