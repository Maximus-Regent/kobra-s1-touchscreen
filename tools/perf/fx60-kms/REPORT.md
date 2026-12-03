# Kobra S1 VOP transitions

The experimental app patch extends the display pipeline’s existing DRM owner. The standalone demo uses the same ARM pixel helpers and KMS event code. The patch applies to the assigned direct-write pipeline revision pinned in the track. The pipeline’s later console-restore and retry work needs to be preserved when carrying this patch forward. [App patch](PATCH.diff) · [Pinned pipeline entry point](pipeline-base/main.py) · [Pipeline handoff](../pipeline/REPORT.md)

## What the hardware exposes

The live driver reports RV1106 VOP at `ff990000`, one DPI-1 connector, one CRTC, and a single primary `VOP0-win1-0` plane. The CRTC uses 800 × 480 with 820 × 500 totals and a 31.25 MHz pixel clock. That works out to 76.22 Hz, or 13.12 ms per vblank. KMS exposes XRGB8888, ARGB8888, RGB/BGR888 and RGB/BGR565, along with the reversed 32-bit RGB variants. The plane has 16.16 `SRC_X/Y/W/H` and integer destination geometry. It exposes alpha from 0 to 65535, pixel blend mode, and zpos locked to 0. It has no programmable rotation property. The CRTC exposes `BACKGROUND` and starts at zero. The firmware exports monotonic DRM timestamps, dumb buffers, PRIME import and PRIME export. [Printer inventory](evidence/inventory.log)

Only one framebuffer can be the plane’s input. The background property represents a color, so the exposed objects cannot blend two full-screen images in the VOP. I also left the background property untouched because the reference VOP driver stores its value outside the atomic state, even when decoding a test-only request. The reference driver’s alpha programming excludes the lowest window, so the property alone does not establish an image-to-black fade on this firmware. [Rockchip VOP driver](https://raw.githubusercontent.com/LuckfoxTECH/luckfox-pico/main/sysdrv/source/kernel/drivers/gpu/drm/rockchip/rockchip_drm_vop.c) · [Plane composition API](https://docs.kernel.org/6.8/gpu/drm-kms.html#plane-composition-properties)

The installed LVGL ELF has an object-file marker for `lv_linux_drm.c` and zero DRM backend API exports. The prototype keeps the stock LVGL device and touch setup, with the pipeline’s custom flush callback doing 180° rotation. The probe could open card0 as master while fbdev existed. The old framebuffer was allocated by fbcon. An external modesetter or a console-triggered fbdev restore can still take over the picture. [Installed LVGL symbols](evidence/lvgl-display-symbols.log)

## Implementation and memory

- **Slide.** Store the previously rotated frames side by side in a 1600 × 480 dumb buffer allocated once at app startup. Atomically select an 800 × 480 rectangle with `SRC_X`. Swap the half order for push and pop to keep the logical directions correct. Use 22 native vblanks (288.64 ms) and cubic ease-out, following the motion track’s 280 ms flick. The full-screen slide includes the rail.
- **Cross-fade.** Use Cortex-A7 NEON to blend the outgoing and incoming rotated shadows into the retired pipeline page, then submit a legacy flip. Use 17 native vblanks (223.04 ms) and cubic ease-out, following the motion track’s 220 ms surface entry. The software slide control uses the same duration, direction and screenshots as the pan.
- **App preparation.** For Home and Filament, LVGL rotates the next screen while the previous complete frame remains visible. Pan prepares the return page during that rotation. Fade swaps the cached shadow pointers and reuses the completed fade frame as its normal front page. LVGL pauses refresh during the transition and continues processing input and accumulating damage. On a new press, the app drains the in-flight flip and submits the current screen. It resets the source rectangle when leaving the wide buffer and repairs the alternate page before normal reuse.

The existing two pages plus the cached shadow use 4.39 MiB. Pan adds a 2.93 MiB contiguous page, for about 7.32 MiB. Fade adds one 1.46 MiB cached shadow, for about 5.86 MiB. Motion setup falls back to normal navigation when allocation or atomic validation fails. The fade uses the CPU, so contention with Klipper and Anycubic services can reduce cadence. Existing RGA work can provide rotation or precomposition if it is wired to inactive DRM pages and its DMA synchronization is preserved. This prototype uses no RGA ioctls. [Pipeline memory and scanout](../pipeline/REPORT.md) · [RGA integration](../rga/REPORT.md)

With K3SysUi paused, the camera running, and the deployed app resident, the kernel reported 34,816 KiB CMA total, 2,252 KiB allocated, 32,564 KiB released and 0 KiB free. The Rockchip heap reported 12 KiB used out of 18,432 KiB. Those counters describe different views of memory and do not establish how large a contiguous dumb buffer the driver can allocate. [CMA counters and process evidence](evidence/cma.log)

## Measurement

The standalone A/B compares shifted-source commits and NEON-composited slide frames using the same Home and Filament artwork in one locked panel slot. The panel runner also tests a fade and alternates the unchanged pipeline app with its pan and fade variants. All app copies use the fake Moonraker endpoint. Linux records one monotonic page-flip event per submitted frame. The sequence number gives skipped vblanks, and kernel timestamps give presentation cadence. CPU measurements report compositor plus submission cost and, where available, total process CPU across the animation per frame. Incoming-screen preparation is timed outside the animation.

Both motion paths use synchronized events and keep writes outside the active scanout area. The demo checks the final framebuffer and source properties after the completion event and compares six sampled rows with the incoming image. The smoke test reads WIN1 DMA address and stride registers during live offsets 1, 2, 3, 4, 400 and 800, then reconstructs the digital screenshot from those addresses. This verifies address programming and selected pixels. The register capture cannot detect optical artifacts or a downstream DMA fetch quirk. [Registers used by RV1106 Win1](https://raw.githubusercontent.com/LuckfoxTECH/luckfox-pico/main/sysdrv/source/kernel/drivers/gpu/drm/rockchip/rockchip_vop_reg.h)

The first panel reservation ended before any test commit. The runner checked for process exit immediately after the asynchronous stock stop, then restored and verified one deployed app. It now waits up to eight seconds for that process to exit. Local tests verified the constructor with mock dumb pages, software pixels, both pan directions at native cadence through sequence wrap, and handoff after the 17th fade frame. These checks do not supply physical FPS or CPU numbers. [Initial reservation log](evidence/trial/runner.log) · [Local verification](verify.sh)

### Standalone panel A/B

The `paired` run alternated pan with the software slide in the same panel slot at nice +10. Both used the same screenshots, duration and direction for each repeat. Fade ran after each adjacent pair. Repeat 1 reversed direction. FPS uses the span from the first presented frame to the last. Start misses count vblanks between the first possible presentation and the first delivered one. Motion misses count gaps between delivered frames. CPUs are milliseconds per frame.

| Path and repeat | Frames | FPS | Median / p95 / max interval, ms | Start / motion misses | Median compositor + submit CPU | Total process CPU / frame |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| VOP pan 0 | 22 | 76.22 | 13.119 / 13.155 / 13.181 | 0 / 0 | 0.651 | 1.238 |
| VOP pan 1 | 12 | 34.93 | 26.239 / 52.486 / 52.486 | 0 / 13 | 0.651 | 1.181 |
| VOP pan 2 | 22 | 76.22 | 13.120 / 13.123 / 13.126 | 0 / 0 | 0.613 | 1.215 |
| NEON slide 0 | 16 | 49.71 | 13.125 / 39.361 / 39.361 | 1 / 8 | 2.886 | 3.379 |
| NEON slide 1 | 21 | 76.22 | 13.120 / 13.127 / 13.129 | 1 / 0 | 3.190 | 3.715 |
| NEON slide 2 | 9 | 30.49 | 32.801 / 52.478 / 52.478 | 3 / 12 | 2.904 | 3.311 |
| NEON fade 0 | 8 | 41.04 | 26.238 / 26.244 / 26.244 | 3 / 6 | 11.271 | 10.752 |
| NEON fade 1 | 8 | 38.11 | 26.239 / 39.364 / 39.364 | 3 / 7 | 11.082 | 10.635 |
| NEON fade 2 | 2 | 12.70 | 78.719 / 78.719 / 78.719 | 18 / 5 | 7.078 | 7.522 |

The pan met the native cadence in two of three runs, with lower CPU time than the matched software slides in all three. One pan had 13 missed vblanks, so the trial does not establish sustained 60 FPS under load. Uploading the already-rendered incoming screenshot to the wide page cost 2.47–2.52 ms of CPU and 2.48–22.53 ms wall across the repeats. The standalone NEON fade never reached 60 FPS. Its final frame uses a copy rather than a blend, which lowers the average CPU per frame in a two-frame run. [Per-transition summary](evidence/paired/transitions.jsonl) · [Raw pan events](evidence/paired/demo-pan-0.log) · [Raw fade events](evidence/paired/demo-fade-0.log)

The live same-image flip and all wide-buffer flips returned a completion event. The driver accepted the 1,600-pixel framebuffer while the sampled rectangle remained 800 pixels wide. At source x=1, 2, 3 and 4 the VOP WIN1 start address increased by 4, 8, 12 and 16 bytes with a 6,400-byte stride. Source y=1 added 6,400 bytes. The reconstructed digital captures showed one-pixel marker shifts and the expected wide-buffer seam. Every demo restored the original CRTC mode, source and framebuffer. The runner subsequently verified one deployed app and released the panel. [Smoke trace](evidence/paired/smoke.log) · [Offset captures](evidence/paired/scanout-offsets.png) · [Mid-slide capture](evidence/paired/scanout-x400.png) · [Restoration log](evidence/paired/runner.log)

### App runs

The first standalone slot completed its demo trials, then the in-app arm stopped when the fake Moonraker socket refused its initial request. The harness now waits for the fake endpoint to respond before launching either app. A later retry reached the proxy but its baseline copy mixed in a newer pipeline dependency and failed before the app initialized. The A/B copies now use the pinned pipeline revision. Both staged app entry points and the native helper loaded on the printer without opening the display. [App retry log](evidence/app-clean/runner.log) · [Staged module load checks](evidence/staged-imports.log)

The headless app ran the matching LVGL build against a local fake Moonraker. Both the pan and the fade rendered an intermediate Home-to-Filament frame, accepted a Home tap during motion, and accepted a subsequent Filament tap. It used a simulated KMS device. Physical app FPS, incoming render cost and evdev latency remain unmeasured. The lead canceled the remaining app-only slot after choosing the production path. I stopped the waiter, verified that its FIFO entry was gone, and removed its staged printer files. [Headless app slide](evidence/headless/pan-during.png) · [Headless app fade](evidence/headless/fade-during.png)

## Relevant to kms-tune

- Keep the production NEON compositor in process with the shared KMS flip loop. VOP pan can move a full-width image without per-frame pixel work, but it also moves the rail, consumes a separate 2.93 MiB contiguous allocation, and supplies only one source image. A fixed rail and A→B fade need composition. The register readback confirms pixel-granular horizontal pan and stride-based vertical pan on the 800 × 480 aperture. [Live register evidence](evidence/paired/smoke.log)
- Pace from the native 13.12 ms vblank and use the kernel’s monotonic completion timestamp and sequence to measure presentation. Keep the submit and userspace receipt timestamps too. In the slow pan run, userspace saw individual completions 13–33 ms after the kernel timestamp despite a 0.65 ms median submit CPU cost. Waiting for the event in userspace before queuing the next update made those delays visible as missed vblanks. [Slow pan event trace](evidence/paired/demo-pan-1.log)
- Keep one commit in flight and write only to a retired scanout page. A nonblocking commit still presents at vblank. If ever using pan, return to a normal page by changing framebuffer and resetting `SRC_X/Y` in the same commit. Preserve the fbcon restoration path and verify the original CRTC mode, source rectangle and framebuffer after handoff. [KMS event and restore implementation](kms_display.py)

## Reproduction

Run scripts from WSL Ubuntu 24.04 as required by the perf brief. The ARM helper builds without a target C library dependency and exports a compatible ELF hash table for Rinkhals. The test requires Python 3 and Pillow on the laptop and the cached stock LVGL ELF for the optional symbol probe.

```powershell
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-kms/build.sh
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-kms/verify.sh
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-kms/host-app.sh
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-kms/panel.sh trial
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/fx60-kms/read-evidence.sh trial
```

For an app copy, install `build/kms_pixels.so` beside the app modules. Set `KOBRA_KMS_MOTION=pan` for the hardware slide, `fade` for the NEON cross-fade, or `slide` for the NEON slide control. The pipeline’s ordinary navigation remains the default.

## Integration risks

Keep the pipeline’s exclusive KMS owner and preserve the original CRTC mode, framebuffer and source rectangle on exit. The test harness uses the panel FIFO, stops its own child processes, restores the deployed app and verifies its process before releasing the panel. A graceful close verifies the original scanout state. The existing deployed supervisor sends SIGKILL to stop, so confirm the kernel’s last-close handoff for the wide framebuffer before enabling the feature in deployed builds. K3SysUi must remain paused during the app session.

The prototype uses the baseline screen rebuild path. Motion begins after that build and refresh, so the press-to-first-motion time still depends on the incoming screen’s rendering. Hook retained screens into the same shadow to reduce that delay and keep the integration build’s ordered evdev reader to handle contacts that arrive while LVGL is busy. Input goes to the logical destination layout while the scene settles. The rail press tests exercise interruption. Validate touch against moving controls, dialog and wake before enabling full-screen movement outside the trial. [Ordered input reader](../pipeline/queued_pointer.py)
