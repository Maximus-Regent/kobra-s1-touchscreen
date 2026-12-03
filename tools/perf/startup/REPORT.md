# Startup

| Metric | Before | After | How measured |
| --- | --- | --- | --- |
| Boot → Rinkhals starts the app | 37 s | Pending candidate reboot | Lead-initiated baseline reboot and the Rinkhals log |
| Boot → supervisor starts Python | 56.98 s | Expected near 46–48 s on the same network | Baseline `/proc` process start ticks. Candidate estimate removes the 10 s delay and allows handoff during DHCP after WPA completes. |
| Boot → first designed pixels | Unmeasured | Expected near takeover, around 46–48 s on the observed network | Estimate. The candidate logs the first static framebuffer write and accepts the equivalent boot-player marker. |
| App constructor entry → Home flush, L4b with Moonclient | 1.11 s median, 1.01–1.22 s range | 0.91 s median, 0.88–0.99 s range | Five interleaved runs per arm on x86/WSL with the precompiled ABI binding, stock fbdev simulator and 100 ms synthetic status reply. Candidate reached Home in a single frame. |
| Perf-lab cold Home, original READY snapshot | 528,892,605 instructions | 529,475,404 instructions (+0.11%) | Three fresh-process Callgrind runs per arm on WSL and deterministic replay. This workload hydrates offline and Home in both arms. |
| Perf-lab cold Home, final L1 code | 1,217,711,112 instructions | 1,213,613,794 instructions (−0.34%) | One partial Callgrind sample per arm on WSL. The three-repeat rerun had inconsistent flush counts and did not produce a stable aggregate. |
| Perf-lab cold Home, L4b with Moonclient | 1,307,687,360 instructions | 1,312,639,857 instructions (+0.38%) | One partial Callgrind sample per arm. Both use a private fixture adapter that keeps thumbnail decode pending during the measured cold window. |
| Python process start → visible Home, both arms at nice +10 | 6.38 s median, 7.44 s p95 | 6.24 s median, 7.22 s p95 | 24 interleaved scanout samples per arm. Both profiled starts accepted the first tap. Deployed app restored afterward. |

## What happened at boot

The earlier boot's Rinkhals log starts `90-kobra-ui` at +37 s. The supervisor reports an eight-second Wi-Fi wait finishing near +46 s, then runs `sleep 10`. The +389 s observation aligns with another supervisor run. Its Wi-Fi line has a corrected timestamp of 22:38:05 UTC, or +377 s relative to the corrected boot epoch 22:31:48 UTC. The old ten-second delay puts that launch near +387 s. Two later supervisor entries are also in the same boot's log. The original `main.py` PID had already exited by the time of collection, so its earliest possible launch can be reconstructed to about +56 s. [Initial snapshot](results/initial-boot.snapshot)

The controlled baseline reboot reproduced +37 s for Rinkhals dispatch and +38.01 s for supervisor startup. K3SysUi was already up at +29.24 s. The supplicant started at +41.94 s. The app accepted WLAN at +46 s after eight seconds of two-second polls. `main.py` started at +56.98 s with stock stopped. The watchdog started a replacement WLAN DHCP process at +64.80 s while stock was stopped. The baseline contained no first-paint marker. [Controlled baseline](results/lead-baseline-boot.log)

K3SysUi launches the WLAN stack. The stock log orders DHCP discovery before successful WPA association, and the live WLAN workers can continue independently of the stock screen. The candidate requires an existing stock UI, a live WLAN supplicant and completed WPA authentication with either IPv4 already assigned or a live `udhcpc` for `wlan0`. It confirms K3SysUi is in Linux state `T` immediately before display takeover. The stock UI continues to handle missing or invalid network credentials. On firmware where the supplicant control socket is absent, the existing supplicant plus IPv4 rule remains the compatibility path. [Read-only WLAN inspection](results/network-after-baseline.log)

## Startup changes

- The supervisor removes the unconditional 10-second sleep and logs monotonic boot times for each gate. It starts the optional boot player at nice +19. An absent player or missing assets selects the static black, shaded spool and boot-copy frame from the R4 design render. The static buffer is already rotated to the screen's physical orientation and uses a single 1.536 MB write to the fixed 800×480 `/dev/fb0` page.
- Start the local Moonraker status request before initializing LVGL or evdev. When the supervisor is showing a boot frame, allow at most 350 ms for the first status snapshot before rendering the app view. The firmware's actual offline, error, or print mode still controls the first view. This skips an unnecessary offline frame when the local status arrives quickly.
- `zipfile` imports on the metadata worker's first `.3mf` extraction. Thumbnails and their cache stay on the existing demand-driven path. The integration baseline already stages the retained tabs two seconds after a browse view is activated. The patch retains that delay and records actual LVGL frame completion.
- `KOBRA_PROFILE_STARTUP=1` records app import completion, LVGL/evdev init, font opens, thumbnail attachment and view construction. The host runs recorded candidate Home initial font opens in the single-digit to low-double-digit millisecond range per font under WSL. The host fake files initially had no thumbnails, so these runs do not estimate cold thumbnail decode on the panel. `-X importtime` showed `zipfile` at 6.8 ms in one prototype baseline run and absent from the corresponding candidate startup trace. [Final host traces](results/host-integ) and [perf-lab data](results/perf-lab-cold.json)
- The current device `__pycache__` is writable. Python caches imported modules on the first ordinary run. The paired panel run precompiles both staged trees with `python -m compileall -q -l`; direct `python main.py` still compiles the entry script and preserves existing tooling that observes that command line. No bytecode files are included in the patch.
- In the final L4 patch, `UI_NICE_START` takes a nonnegative Linux niceness and defaults to Pipeline's `UI_NICE`. The experiment uses +3 for the first attempt and measures its return to +10 after the first frame. Retries use `UI_NICE`. Only the initial printer status query runs before first paint. Light, file/history, and network queries start after that paint, and the Home file region says `Loading files…` until its first scan finishes. If the app launches directly into the developer Start view, it requests the file list immediately as before. Files-fast keeps ownership of its cache and wake notifications.
- `app.sh stop` kills every Python `main.py` with the app root as its working directory, including stale or missing PID-file cases. Shutdown also handles an optional player from the same app root. Stopped-screen conversion moves to first use. The `.skip-once` and crash-loop branches retain their existing behavior. Host tests reproduced stale PID cleanup with two matching processes and an unrelated Python process, checked all WLAN gate branches, and verified the boot player lock and frame handoff. [Host checks](verify-host.sh)

## Cross-track integration

Apply [PATCH-INTEG.diff](PATCH-INTEG.diff) to the frozen L4b stack with Moonclient already applied, identified by `moon.py` SHA-256 `b5cd237005faf047736b36963d4c903377ec5ceb5edad09abbd49ac339fc01a0`. The exact clean base is [websocket-base](websocket-base), and the exact post-patch tree is [websocket-candidate](websocket-candidate). The patch touches the supervisor, app lifecycle, startup portions of `main.py`, initial requests and the `.3mf` import in `moon.py`, `startup.raw`, and the first-flip mirror in `kms_display.py`. The deployment-only boot-player binary and `boot-assets/` come from the bootscreen track.

Moonclient performs one bounded local HTTP status query using its Home field projection. That query can furnish the initial Home or printer state. Its websocket connection and catalog worker wait on the same first-present event that releases normal background refresh. A failed status bootstrap leaves reconnect accounting to the regular websocket worker. The first full catalog marks `files_ready` and wakes Idle, including when the catalog is empty.

The supervisor calls `./boot-player --stage "$KOBRA_BOOT_STAGE" --handoff "$KOBRA_BOOT_HANDOFF"` with `KOBRA_BOOT_PARENT` set to its PID, and retains the player PID. A private session directory holds `stage` with the single token `starting` or `connecting`, and `stage.lock` guards framebuffer writes. At the first completed layout, `App.activate_view()` calls `finish_boot_player()` before the first display initialization and present. The helper atomically publishes terminal `handoff\n`, takes the lock after the player stops writing, and reads `v1 FRAME MONOTONIC_NS PACK_ID FRAME_SHA256`. The next renderer can seed the hero from `App.boot_frame` and `App.boot_pack_id`. The boot-player adapter can replace that helper with `BootFrame.claim()` to use the digest too. The protocol uses plain files and a lock.

When integrating the tuned LVGL rollback patch, place its signal-exit handler after `finish_boot_screen` and before the requested-restart and crash-count branches. Preserve the timestamps on either side of the main import block when incorporating its LVGL import selection.

The bootscreen track's `PATCH-STARTUP-APP.diff` replaces the minimal frame claim with pack and frame digest validation and adds the Home reveal. Its frame producer already emits the first-frame marker recognized by the reboot collector. [Bootscreen hook](../bootscreen/HOOK.md)

The static splash and fbdev fallback write the currently scanned-out page. The KMS path renders offscreen and waits for the flip to complete before marking the first frame ready. Optical quality with both patches and the first candidate reboot remain lead validation. Use `bash scratch/perf/startup/measure-boot.sh watch` from `/home/z/kobra` before initiating the reboot. It waits for a changed boot ID, then captures process start ticks and the supervisor, player, and LVGL milestones. Set `KOBRA_PROFILE_STARTUP=1` when launching the supervisor to include phase timings. [Boot collector](measure-boot.sh)

### Cross-track hunk

Pipeline's `kms_display.py` first flip now postpones its recovery copy to fb0 until the page-flip event completes. The framebuffer still carries the player's complete boot frame while fbcon is scanned out. The KMS back page receives Home offscreen and the next flip makes it visible. Later flips retain Pipeline's mirror-before-submit crash recovery. The host ordering test asserts the exact fb0 bytes before queueing and when the first flip completes. [Ordering check](verify-host.sh)

## Phase profiling

The first panel hold used the earlier `PATCH-INTEG-NICE10.diff` against the original READY snapshot. It preserved a minimum of 69.8 MiB MemAvailable in the baseline and 71.3 MiB in the candidate. In the candidate diagnostic run, `main` entry to imports loaded took 3.29 s, LVGL plus exclusive input setup took 104 ms, view construction including the status wait took 982 ms, and view build to completed LVGL flush took 1.13 s. The import trace attributed 1.47 s to LVGL, 807 ms to Moon, and 251 ms to logging handlers. The other profiled arm showed 2.72 s for LVGL under the same device load. A `.3mf` worker unexpectedly imported `zipfile` before the first LVGL flush in the candidate trace, supporting the second-round ancillary-work deferral. Font opens were 0.8–8.1 ms each in the candidate ARM profile. [First paired hold](results/panel-cold-20261202-183910/timing.jsonl) · [Candidate phase timestamps](results/panel-cold-20261202-183910/candidate-00-profile.log)

The host-only out-of-line ABI run generated a separate `_abi.py` from the exact CFFI expression in the LVGL binding. It compiled both Python trees and the generated module to `.pyc`, reused the same native LVGL shared library, and profiled five fresh processes per arm. This diagnostic leaves the printer's Rinkhals binding untouched. [ABI generator](build-host-cffi.py) · [Host phase traces](results/host-integ-abi)

With L4, the same host profiling setup measured candidate medians of 71.0 ms for LVGL import, 301.8 ms for remaining app imports, 5.6 ms to LVGL/input ready, 1.58 s from there to the complete Home layout, 119.0 ms of font opens during startup, and 147 ms from display setup to first flush. The 0.2 ms reported for display setup is the stock fbdev simulation fallback. The native KMS allocation and flip time can only be recorded on the printer, and the final patch includes that timed phase for the candidate reboot. [L4 host traces](results/host-l4-kms)

With L4b and Moonclient, candidate medians were 40.6 ms for LVGL import, 190.0 ms for remaining app imports, 6.1 ms to LVGL/input ready, 797 ms from there to complete Home layout, 79.8 ms of font opens, and 101 ms from display setup to flush. Display setup again used stock fbdev emulation and took 0.1 ms, so this does not estimate native KMS initialization. [Moonclient host traces](results/host-websocket)

The final L1 perf-lab partial rerun flushed 846,320 pixels on base and 768,000 on the candidate. It creates 92 and 91 LVGL objects respectively. Reported wall timings and panel results are separate from this instrumented single-sample comparison. [Final L1 perf-lab sample](results/perf-lab-cold-l1-final.json)

The standard L4b/Moonclient perf-lab replay rejected the counted runs because asynchronous thumbnails changed the flush geometry. The partial rerun uses a private copy of the fixture with the Moonclient lock and condition interfaces and with thumbnail completion held until after the cold window. It records 768,000 pixels and 192 object allocations per arm. It does not measure thumbnail decode cost. [Moonclient perf-lab sample](results/perf-lab-cold-websocket.json)

The lead canceled the second panel hold after integration adopted dynamic niceness, which uses nice 0 at boot and while idle. The startup override still defaults to the normal UI priority. The prepared runner's gklib counters and timer sampling were never run on the panel.

## L8 restart first frame

[PATCH-NOFLASH-DELTA.diff](PATCH-NOFLASH-DELTA.diff) applies to KMS-tune's L8+KMS candidate and integration's L8+KMS+Idle snapshot. Both supervisor restarts and boot allow up to 350 ms for the initial status after LVGL setup. While waiting for the first status, Home displays a neutral Connecting indicator, leaves unavailable temperatures and filament data blank, and blocks actions. Transport loss shows Offline after at least three seconds. The existing Moonclient retries bring the app back to Home when status returns. A reported firmware startup still shows its existing firmware-startup message, and firmware and print errors keep their existing views.

The host test drives real HTTP and WebSocket requests through a loopback proxy and records completed LVGL frames through emulated KMS. With a one-second proxy delay, neutral Home presented at 0.695 s and ready Home at 1.298 s, with no Offline frame. With a five-second delay, neutral Home presented at 0.583 s, Offline at 3.155 s, and Home recovered at 5.055 s. Times start at App construction. [Test](test-noflash-host.py) · [Host log](results/noflash/host.log)

## Final-build measurement

Run each command from `/home/z/kobra`:

```sh
bash scratch/perf/startup/measure-final.sh restart --synthetic-tap
bash scratch/perf/startup/measure-final.sh boot --synthetic-tap
```

Restart records five supervisor launches through Home and the first accepted Filament tap. Boot waits for the lead's reboot and uses kernel uptime for the player, Home, and accepted-tap milestones. Both modes wait for connected Home on the active scanout before injecting through the existing touch fixture and verify that Filament becomes selected. The host dry run covered both commands and the tap ordering. Final hardware results require the lead's panel run. [Measurement kit](measure-final.sh) · [Dry run](test-final-host.py)
