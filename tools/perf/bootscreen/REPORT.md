# Wi-Fi waiting screen

[PATCH-INTEG-REBASE.diff](PATCH-INTEG-REBASE.diff) applies with zero fuzz and zero offset to `scratch/integ/sprint-stack/L8-k3pid-nice/app` (main.py SHA-256 `5a4350cdae55655b98d7485e62d1ea4d3bd49a525cf4e4fd4f2bd34d0c86627d`). Keep NICE-REBASE before this layer. The same patch applies with contextual offsets and zero fuzz on the original NOFLASH/MEMGATE archive. The integrated first frame still calls `update_priority()` and `ui_priority.first_frame()`. [Supervisor and Home contract](HOOK.md)

| Measurement | Result | Setup |
| --- | --- | --- |
| Player CPU | 0.86% of one ARM core | 0.58 s user and system time over 67.64 s at nice +19 |
| Player RSS | 1,892 KiB steady excluding artwork mappings, 3,608 KiB mapped high-water mark | Steady smaps attributed 1,500 KiB to fb0, 336 KiB to the executable and 56 KiB to stack and heap. Anonymous RSS peaked at 68 KiB. |
| Minimum available panel memory | 103,456 KiB | 61 one-second samples |
| Vsync player readbacks | 220 consecutive expected hero digests, zero torn or skipped frames | ARM/QEMU with file-backed fb0 and simulated vblank |
| First KMS page and first Home page | 384,000 matching RGB pixels each | Native host LVGL, actual archive KMS code and simulated kernel flip events |
| Home turntable continuation | Frames 14 → 15 → 16 → 17 | Native host LVGL and the merged Home adapter |

The device CPU and RSS samples are from the original player run and its 29-frame test bundle. The final 72-frame bundle and vsync path were replayed on the host. Integration owns the next hardware capture and cold-boot test. [Physical samples](panel/summary.json) · [Host scanout sweep](preview/host-scanout-check.json)

## NOFLASH and the reveal

The exact archive replay checks the manifest before applying the patch. It exercises the real app activation path, LVGL and KMS page management, using a Moonraker fixture and simulated libdrm. The frozen archive predates the r5 Home view. For cold replays the fixture attaches the merged r5 hero and two opaque controls to exercise the reveal masks. Warm replays use the archived Home view. [Replay source](check-retained.py) · [Evidence with monotonic timestamps and frame digests](preview/noflash-rebase/results.json)

| Replay | Observed result |
| --- | --- |
| Cold boot with delayed Moonraker | The boot still appears ahead of NOFLASH Home. The first KMS page and first Home page both match the final fb0 frame. The console frame remains intact until the simulated flip completes. |
| Cold boot with Moonraker already available | Startup presents Home directly with the same complete fb0 frame and the same three-frame continuation. |
| Warm restart with printer up | Home is the first view. A warm restart with delayed status stays on Home during the original three-second grace, reaches Offline past that deadline, and returns Home when status arrives. The existing 350 ms wait remains in place. |
| Navigation with a fade in progress | The rail and status were mid-fade while all hero RGB pixels remained fixed. Navigating to Settings released the hero and reopened the Instant-nav capture path. |
| Reveal exception or Home deletion | The Motion track, status descriptor, native-source references and frozen hero are released through the managed lifecycle. Instant-nav can capture again. |
| Missing hero or invalid receipt | The app takes the ordinary Home path and leaves snapshot capture eligible. |

[First KMS](preview/noflash-rebase/cold-first-kms.png) · [First Home](preview/noflash-rebase/cold-first-home.png) · [Revealed Home](preview/noflash-rebase/cold-revealed-home.png) · [Fade in progress](preview/noflash-rebase/cancel-mid-reveal.png) · [Settings after cancellation](preview/noflash-rebase/cancel-settings.png) · [Warm Home](preview/noflash-rebase/warm-ready-home.png)

## Player and visuals

The original panel and handoff measurements used printer-only pack `c52b0a1be8980afdd1922e432ee1ae89a370dfab20b3a6bb3360fa8ca3f83f9f`. The current production bundle uses the r4.1 pack below. The native Home hero rectangle is (104, 52, 336, 428). Inter Bold 24, Inter Medium 18 and the 24 px Lucide Wi-Fi glyph use native pixels. The 4 px underline and the low-amplitude Wi-Fi pulse use the app's motion curve. The pre-rendered hero preserves the Home asset's dither. [Build assets](build_frames.py) · [Production bundle](assets/) · [Stage previews](preview/) · [Earlier previews](preview/before/)

The static ARM player maps the assets and paces at up to eight hero frames per second. The panel advertises one 800×480 framebuffer page. The player prewarms the source, waits for vblank, checks the kernel's monotonic vblank timestamp and writes the dirty hero rows in physical top-to-bottom order. The first changed pixel is on physical row 11. The mode's scanline period is 26.24 μs. An ARM store barrier drains every eight-row band before its optional timing sample. With two supported pages the player uses a vblank pan and returns the completed image to page zero for app takeover. If the synchronization path is unavailable, the opening still remains on-screen. [Player source](boot-player.c) · [ARM build](build-player.sh) · [Player protocol replay](check-player.py)

The original panel hold lasted under six minutes. It measured 67.64 s of uninterrupted playback and restored the deployed app with K3SysUi present and paused. One original capture straddled the in-place hero write. The revised vsync path passed 220 host readbacks. A physical timing pass and optical verification are still pending. [Original captures](panel/) · [Hardware validation runner](panel-verify.sh)

## Cross-track contract

- **Startup.** The supervisor pauses and verifies K3SysUi before drawing. A warm restart with stock already paused and Wi-Fi ready bypasses the boot player and static splash. A configured network that is still connecting can take the same animation path as cold boot. Stock still handles provisioning. The SSID comes from public status or an unambiguous enabled network. The C player logs its initial write and uses the established five-field receipt. The shell may publish Connected as soon as it observes IPv4. The app inherits Startup's launch timing. [Supervisor delta](SUPERVISOR.diff)
- **KMS and priority.** The boot claim runs after the first completed layout and before KMS opens. KMS preserves fb0 through its first completion and logs the receipt digest alongside the last fb0 and first KMS timestamps. This delta changes the startup hook only. NICE retains its first-frame work and startup priority policy.
- **Home.** The merged `hero3d.py` provides `attach_home`, `adopt_boot_frame` and `release_boot_frame`. The retired hero patch has been removed. Integration supplies the merged r5 Home adapter with the production pack. The outgoing status and Home chrome share a 280 ms reveal on the existing Motion scheduler. Widgets register through `widget_event` and retire through `delete_widgets`. On failure or cancellation the same cleanup releases the hero and capture guard. [3D merge](../../design3d/integ3d/home/BOOT-MERGE.md)

## Design sign-off follow-up

**Integration order.** Apply [PATCH-R5-WAITING.diff](PATCH-R5-WAITING.diff) after the r5 port of the boot-rebased stack. It applies at zero fuzz to `scratch/integ/sprint-stack/design-r5-wip/app`, main SHA-256 `3e75ff1d81d2f1e68e80250a5edc6131d0e7a97b70d31fc54965e27849f156cc`. Stage the refreshed [player](boot-player) and the full [asset bundle](assets/), including `waiting.lvraw`. The older integration patch still owns the startup and NICE ordering.

Boot and app waiting share the black canvas, exact native hero rectangle (104, 52, 336, 428), and a 344 px right column beginning at x440. Home uses the corresponding 344 px variant in §4.1 of the r5 spec. The status icon occupies x456–479 and the 24 px title starts at x488 on baseline 220. Secondary text uses 20 px Inter Medium and baseline 252. Startup and printer connection share a static Lucide loader-circle. Wi-Fi waiting uses the pulsing Wi-Fi arcs, network confirmation uses a check, and offline uses unplug. The player detects IPv4 while connecting. The short title “Connecting to printer…” fits the right column with the same padding as the other phases. The timeout copy follows the review. The progress strip is omitted because these phases have no measurable completion percentage. Long offline keeps the original recovery timing and holds, with actions arranged in two rows in the right column.

Cold boot carries the same registered hero through the player, the first KMS flip, app Startup, app printer connection, and first Home. In the latest native host replay the first Home matched every RGB pixel of the preceding wait, and the chrome reveal left the hero digest unchanged. Warm restart with prompt or delayed status opened directly to Home. The separate firmware and transport loss phases kept the same hero pixels in the app and returned to Home. The merged 3D adapter independently verified three continuation frames followed by the shortest ease to f000 with at most 1.0 s of easing after the dwell. [Cold frame strip](preview/r5-wait/cold-strip.png) · [Warm frame strip](preview/r5-wait/warm-strip.png) · [Pixel checks](preview/r5-wait/results.json) · [3D deadline check](../../design3d/integ3d/home/check-wake.py)

**Pack handoff.** The current production bundle and r5 strips use `63aed96f15af30542b8431b8c878de7e6cf9e94ae288125f7e75346030a96a89`. All 72 rebaked light-off frames and the index match the design3d host fixture byte for byte. Index SHA-256 is `abe46035180f8ad83ec826e38193b714a19c2d89ff366429d95c5bda16e324a5`. The r5 replay with the current display-capable adapter matched all 384,000 RGB pixels at the first KMS flip and first Home. The printer’s embedded screen stays dark during the hold. A live Ready face appears as the hero resumes. Warm and delayed-warm replays also passed. [Index](assets/hero.index) · [r5 replay](preview/r5-wait/results.json) · [Live Ready face](preview/r5-wait/cold-live-face.png)

**Stockload marker disposition.** Keep the current supervisor gate. NOFLASH handles app rendering, and Startup already removed the original ten-second network sleep. A Python restart under the same supervisor never repeats the gate. A full supervisor restart with K3SysUi paused and Wi-Fi ready passed the live gate without a sleep and skipped the splash. Cold configured Wi-Fi entered Connecting, and a cold unconfigured network stayed with stock provisioning until the fixture supplied an enabled entry. The marker’s additional benefit would be on a stockless restart, which depends on the separate retirement proposal. No marker or stock-retirement behavior is included in the r5 delta. [Supervisor replay results](preview/r5-wait/results.json)

**Fable walkthrough 2 m14.** The five reviewed stills match the rebaked `63aed96f` assets pixel for pixel. The two ellipsis-bearing titles were checked against glyph renders of both U+2026 and three ASCII periods. Both use U+2026. The build now rejects three ASCII periods in authored waiting copy, and the SSID truncation atlas already uses U+2026. Independent readback verified every one of the 72 indexed hero SHA-256 digests and every packed light-off source frame. The assets reproduce the same three file hashes.
