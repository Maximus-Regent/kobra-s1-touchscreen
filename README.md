<p align="center">
  <a href="docs/media/renders/hero.jpg?raw=true"><img src="docs/media/renders/hero.jpg" alt="Photoreal render of the Kobra S1 used as the Home screen hero" width="440"></a>
</p>

<h1 align="center">Kobra S1 Touchscreen</h1>

<p align="center">
  A from-scratch touchscreen UI for the Anycubic Kobra S1 Combo, built on Rinkhals, Python and LVGL 9.<br>
  Photoreal 3D, 60+ FPS transitions and a print-safe runtime on a single Cortex-A7 core.
</p>

<p align="center">
  <a href="docs/media/screens/home.png?raw=true"><img src="docs/media/screens/home.png" alt="Home screen" width="49%"></a>
  <a href="docs/media/screens/filament.png?raw=true"><img src="docs/media/screens/filament.png" alt="Filament screen with the ACE Pro" width="49%"></a>
</p>

---

The stock Kobra S1 screen works, but it's slow: a tab tap takes about 0.4 s to change the page, with no press
feedback. This project replaces it with an app that answers a touch within one or two frames. Home shows a
pre-rendered, photoreal turntable of the printer, tinted live with the filament that's actually loaded. The
Filament screen shows the ACE Pro with every spool in its real colour. The app keeps the printer safe. It runs
lean while a print is active, never blocks Klipper, and hands back to the stock screen with a single long-press.

It runs on [Rinkhals](https://github.com/rinkhals-community/Rinkhals), the open custom firmware layer for Anycubic
printers, next to the stock Klipper/Moonraker stack. The stock firmware stays untouched.

## Highlights

- **Instant navigation.** Retained LVGL views plus fresh CMA snapshots of each rail page give cached cuts in
  ~13 ms median (41 ms p95), measured from release to the completed scanout.
- **Real transitions.** An in-process NEON compositor paints slide and fade transitions straight into KMS
  pages at the 76 Hz panel cadence (71 FPS median slide). The first flip is primed and lands in ~29 ms.
- **Photoreal 3D.** The hero is a 72-frame Blender Cycles turntable with two light states. You can drag it to
  rotate, and it idles with a slow spin. A small native worker pre-bakes the tinted frames in the background.
- **Print-safe by design.** *PrintMode* runs **RICH** (nice 0, full effects, prefetch) only after 10 s of confirmed
  idle. Anything else is **LEAN**: nice +10, cut transitions, a 2 Hz limit for general refreshes, visible-only thumbnails and
  shed caches. Klipper's `gklib` keeps priority.
- **Adaptive memory.** Caches grow into free RAM and shed under pressure, with grow, soft-shed and hard-shed
  floors at 48, 44 and 40 MiB `MemAvailable`. The app sets its own `oom_score_adj` so print services win.
- **Designed boot.** A static native player draws the Wi-Fi wait screen (the same hero, the same layout) before
  Python starts. The app then takes over the final frame with no flash.
- **Never loses a tap.** An ordered evdev reader keeps both edges of short touches, even while the UI thread
  is busy.

<p align="center">
  <a href="docs/media/renders/turntable.webp?raw=true"><img src="docs/media/renders/turntable.webp" alt="Home hero turntable loop" width="430"></a>
  &nbsp;&nbsp;
  <a href="docs/media/renders/ace.png?raw=true"><img src="docs/media/renders/ace.png" alt="ACE Pro render used on the Filament screen" width="368"></a>
</p>

Click any image to open its full-resolution file.

<details>
<summary>4K printer gallery</summary>

| | | |
|---|---|---|
| <a href="docs/media/renders/front_right.png?raw=true"><img src="docs/media/renders/front_right.png" alt="Front right, white filament" width="260"></a> | <a href="docs/media/renders/front_left.png?raw=true"><img src="docs/media/renders/front_left.png" alt="Front left" width="260"></a> | <a href="docs/media/renders/rear_right.png?raw=true"><img src="docs/media/renders/rear_right.png" alt="Rear right, filament hub" width="260"></a> |
| Front right | Front left | Rear and filament hub |
| <a href="docs/media/renders/front_right_light_off.png?raw=true"><img src="docs/media/renders/front_right_light_off.png" alt="Chamber lamp off" width="260"></a> | <a href="docs/media/renders/front_right_red.png?raw=true"><img src="docs/media/renders/front_right_red.png" alt="Red filament loaded" width="260"></a> | |
| Chamber light off | Red filament | |

</details>

## Screens

| | | |
|---|---|---|
| <a href="docs/media/screens/files.png?raw=true"><img src="docs/media/screens/files.png" alt="Files" width="260"></a> | <a href="docs/media/screens/print.png?raw=true"><img src="docs/media/screens/print.png" alt="Printing" width="260"></a> | <a href="docs/media/screens/controls.png?raw=true"><img src="docs/media/screens/controls.png" alt="Controls" width="260"></a> |
| **Files**: six-tile grid, native thumbnail scaler | **Print**: live progress, filament and Tune | **Controls**: temperature and motion |
| <a href="docs/media/screens/slot-picker.png?raw=true"><img src="docs/media/screens/slot-picker.png" alt="Slot picker" width="260"></a> | <a href="docs/media/screens/paused-runout.png?raw=true"><img src="docs/media/screens/paused-runout.png" alt="Paused, filament runout" width="260"></a> | <a href="docs/media/screens/settings.png?raw=true"><img src="docs/media/screens/settings.png" alt="Settings" width="260"></a> |
| **Start**: slot picker with material checks | **Paused**: runout guidance | **Settings**: one long-press back to stock |
| <a href="docs/media/screens/boot-wifi.png?raw=true"><img src="docs/media/screens/boot-wifi.png" alt="Boot and Wi-Fi wait" width="260"></a> | <a href="docs/media/screens/offline.png?raw=true"><img src="docs/media/screens/offline.png" alt="Offline" width="260"></a> | <a href="docs/media/screens/error-card.png?raw=true"><img src="docs/media/screens/error-card.png" alt="Error card" width="260"></a> |
| **Boot**: native Wi-Fi wait | **Offline**: recovery actions | **Errors**: plain-language cards |

<details>
<summary>Before and after</summary>

<p align="center">
  <a href="docs/media/before-after/home-hero-compare.png?raw=true"><img src="docs/media/before-after/home-hero-compare.png" alt="Home hero before and after" width="760"></a><br>
  <a href="docs/media/before-after/ace-spool-row-compare.png?raw=true"><img src="docs/media/before-after/ace-spool-row-compare.png" alt="ACE spool row before and after" width="760"></a><br>
  <a href="docs/media/before-after/files-thumbnail-compare.png?raw=true"><img src="docs/media/before-after/files-thumbnail-compare.png" alt="Files thumbnails before and after" width="760"></a><br>
  <a href="docs/media/before-after/icon-row-compare.png?raw=true"><img src="docs/media/before-after/icon-row-compare.png" alt="Panel icons before and after" width="760"></a><br>
</p>

</details>

<details>
<summary>Status faces</summary>

<p align="center">
  <a href="docs/media/renders/status-faces-r41-states.png?raw=true"><img src="docs/media/renders/status-faces-r41-states.png" alt="Seven status faces on the printer display" width="760"></a><br>
  <a href="docs/media/renders/status-faces-r42-progress.png?raw=true"><img src="docs/media/renders/status-faces-r42-progress.png" alt="Printing and Heating progress faces before and after" width="760"></a><br>
</p>

</details>

More renders and the full design system are in [docs/DESIGN.md](docs/DESIGN.md).

## Performance

All numbers come from the printer's panel, measured on scanned-out pixels. Comparisons use their own control
runs. Method, caveats and the full table are in [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

| Metric | Anycubic stock UI | This app |
|---|---:|---:|
| Rail tab, release → content changed | 389.8 ms ¹ | **22.7 ms** median |
| Rail tab, cached cut, release → scanout complete | n/a | **12.9 ms** median / 41.1 ms p95 |
| Press feedback, touch-down → pixel | none within 120 ms | **17.4 ms** median |
| Slide transition | none (hard cut) | **71.2 FPS** median, first flip 29.4 ms |
| Idle UI CPU (Home) | 3.74 % | **0.62 %** |
| UI resident memory | 48.8 MiB | **37.4 MiB** peak |
| Taps delivered during a 300 ms UI stall | n/a | **6 / 6** (stock evdev: 0 / 6) |

¹ Single pilot trial on a fresh stock boot.

## How it works

```mermaid
flowchart LR
  MR[Moonraker<br/>WebSocket + HTTP] --> MC[moon.py<br/>subscriptions, commands]
  MC --> ST[UI state]
  ST --> PM{PrintMode<br/>RICH / LEAN}
  ST --> LV[LVGL 9<br/>retained views]
  PM --> LV
  LV --> SN[snapshots<br/>CMA pages]
  SN --> FX[NEON compositor<br/>ui_transition.so]
  LV --> KMS[KMS atomic flip<br/>800×480 XRGB8888]
  FX --> KMS
  TW[hero_tint_worker] -. tinted frames .-> LV
```

The full picture is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): supervisor and stock-UI handoff, the
input path, PrintMode, memory policy, thumbnails and the boot player.

## Hardware and stack

| | |
|---|---|
| Printer | Anycubic Kobra S1 Combo (with ACE Pro), stock firmware 2.7.2.7 |
| SoC | Rockchip RV1106: one Cortex-A7 core with NEON, ~218 MB RAM, no GPU |
| Panel | 800×480, mounted rotated 180°, capacitive touch on `/dev/input/event0` |
| Base | [Rinkhals](https://github.com/rinkhals-community/Rinkhals) `20261123_01_test`, Klipper (`gklib`), [Moonraker](https://github.com/Arksine/moonraker) |
| UI | Python 3.11 and the Rinkhals [LVGL 9](https://github.com/lvgl/lvgl) binding, plus six small native helpers in C |
| 3D | Blender 5.3 Cycles, procedural scene built from code ([model3d/](model3d/)) |

## Repository layout

| Path | Contents |
|---|---|
| [`app/`](app/) | The deployable Rinkhals app (`90-kobra-ui`): Python sources, supervisor, fonts, render packs, ARM binaries |
| [`native/`](native/) | C sources and build scripts for `ui_transition.so`, `snapshot_repair.so`, `fx_snapshot.so`, `libhero_display.so`, `hero_tint_worker` and `boot-player` |
| [`deploy/`](deploy/) | Packaging, atomic deploy and rollback tooling (release candidate) |
| [`tools/`](tools/) | Fake-Moonraker test harness, touch injector, icon pipeline, asset packers |
| [`model3d/`](model3d/) | Procedural Blender scene and render scripts for the hero and ACE assets |
| [`docs/`](docs/) | Architecture, design system, performance, deploy, runbook, versions |
| [`scripts/`](scripts/) | Host-side checks |

Render packs and raw boot frames (~55 MB) are stored with **Git LFS**. Run `git lfs install` before cloning.

## Install and rollback

> [!IMPORTANT]
> Deploy only while the printer is idle and the ACE and MMU are inactive. The deploy tooling is a **release
> candidate**. Read [docs/DEPLOY.md](docs/DEPLOY.md) first.

```sh
git lfs install && git clone '<this-repo>' && cd kobra-s1-touchscreen
bash scripts/verify.sh                              # manifest + syntax check on the host
sh deploy/build-package.sh app --host-path /path/to/lvgl-binding --output-dir dist   # Python 3.11, see docs/DEPLOY.md
# copy the tar, its .sha256 and the printer-side deploy tools to /useremain/tmp/kobra-deploy/, then on the printer:
sh deploy.sh 'kobra-ui-<stamp>.tar'                 # background trial: verified backup → atomic swap → health check
sh rollback.sh                                      # restore the previous verified build
```

To return to the stock screen for one boot, long-press **Settings → Stock screen**. To keep the stock screen,
disable *Kobra screen* in the Rinkhals Apps manager. See [docs/RUNBOOK.md](docs/RUNBOOK.md).

## Safety

The app is a display and touch client. It never changes the printer's firmware or Klipper configuration.

- **Never interrupts a print.** If Moonraker is unreachable, the supervisor assumes a print is running. It keeps
  restarting the UI and never reboots. A reboot into stock happens only after repeated crashes *and* a
  confirmed idle state.
- **Never starves Klipper.** The UI never runs at negative nice. It drops to +10 while printing, and `gklib`
  (nice −5) keeps priority.
- **Every printer command comes from a deliberate tap.** Destructive actions (Stop, Reboot, Delete) need a
  1-second hold. Load, unload and dryer commands are checked against Moonraker state, not trusted.
- **Bounded memory.** The app sheds caches before `MemAvailable` gets tight and gives way to print services under
  OOM.
- **Reversible.** Rollback restores a verified backup. The stock screen is always one long-press or one app
  toggle away. The Rinkhals USB `.disable-rinkhals` escape hatch still works.

## Status

**Release candidate.** See [Versions and provenance](docs/VERSIONS.md) for the current integration checkpoint.
The latest tagged release is **v0.9.0-rc1**.

Open before 1.0. The full list is in [docs/RUNBOOK.md#open-items](docs/RUNBOOK.md#open-items):

- A final paired speed hold on the panel with the fully assembled build. The table above comes from the closest
  measured precursor builds.
- A supervised real print: start, pause, resume, stop and complete with the stock UI paused.
- The physical boot-to-Home handoff timing and a one-hour soak on the panel.

## Credits

- [Rinkhals](https://github.com/rinkhals-community/Rinkhals) by the Rinkhals community (originally jbatonnet): the custom firmware layer, app
  manager and LVGL Python binding this app runs on.
- [LVGL](https://github.com/lvgl/lvgl): the graphics library.
- [Klipper](https://www.klipper3d.org/) and [Moonraker](https://github.com/Arksine/moonraker): printer firmware and
  API.
- [Inter](https://rsms.me/inter/) by Rasmus Andersson (SIL OFL 1.1, see `app/fonts/OFL-LICENSE.txt`) and
  [Lucide](https://lucide.dev/) icons (ISC, see `tools/icons/LICENSE`).

## License

Copyright © 2026. All rights reserved. This is a private repository. Bundled third-party fonts and icons keep
their own licenses (see [NOTICE.md](NOTICE.md)). Anycubic, Kobra and ACE are trademarks of their owners. This
project is not affiliated with Anycubic.
