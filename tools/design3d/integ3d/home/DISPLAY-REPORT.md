# Live printer-screen status

## R4.3 Runout on pack 63aed96f

Runout uses the same amber `WARN` as Paused. Its exclamation mark and label distinguish it from the pause bars and Paused label. Error keeps red `BAD`. The Runout display and top-bar fallback both resolved amber through the manifest. [Before and after at 1:1](checks/display/63aed96f/faces-r43/runout-before-after-1x.png) · [Before and after at 3×](checks/display/63aed96f/faces-r43/runout-before-after-3x.png)

All 54 display comparisons passed, including the 42 original, six partial-heating and six blue-accent cases. Lean mode and fallbacks passed. Only Runout pixels changed across the two 54-case sheets. The r4.2 mask archive and all six other sample PNGs matched byte for byte, so the r4.2 budgets still apply. [Host display results](checks/display/63aed96f/faces-r43/host-display.json)

The runtime resolves state fills through the manifest, with a supplied filament accent overriding Printing's `SILVER` token. Heating always resolves `HEAT` from the manifest. The track and text use the manifest's `track` and `TX` entries, the background is fixed black, and Offline applies 40% opacity.

## R4.2 progress faces on pack 63aed96f

Printing and Heating use a 14 px round-capped stroke over a dark `S` track. Printing takes the filament accent or falls back to `SILVER`. Heating uses faces-local amber `HEAT` (`#FF9038`) and ignores the filament accent. The darker track makes the unfilled part visible at panel scale. Amber separates warm-up from Printing's neutral fallback and Paused's lighter `WARN`. Ready, Paused, Error, Runout and Offline have byte-identical sample PNGs and decoded shape and word masks from `01d37e11`. The Ready render also has zero changed pixels in all six pose and lamp conditions. [Face manifest](status_faces/manifest.json) · [Before and after at 1:1](checks/display/63aed96f/faces-r42/progress-before-after-1x.png)

Heating uses `round(100 × clamp(current / target, 0, 1))`. At 150° / 210°, `arc/71` draws an amber fill, an `S` track in the unfilled upper-left sector and a bottom bar that crosses from fill to track at x = 142. A `None` override uses the snapshot target. An effective target of zero or a missing target leaves the normal status in place and avoids division. The original seven states passed 42/42 comparisons. The partial Heating and blue-accent Printing samples passed six each for 54/54 total. All ran through the real gain and UV layers at f000, f012 and f066 with both lamps. [All states at 1:1](checks/display/63aed96f/faces-r42/display-crops-1x.png) · [Progress at 1:1](checks/display/63aed96f/faces-r42/progress-crops-1x.png) · [Progress at 3×](checks/display/63aed96f/faces-r42/progress-crops-3x.png)

| Budget on pack 63aed96f | R4.1 faces | R4.2 faces |
| --- | ---: | ---: |
| Face archive | 734,832 B | 743,919 B |
| Face manifest | 14,109 B | 14,144 B |
| Warm face prepare and composite, host median | 0.556 ms | 0.599 ms |
| Warm tile composite, host median / p95 | 0.0243 / 0.0268 ms | 0.0253 / 0.0306 ms |
| Real tile inflate, gather and blend, host median | 0.046 ms | 0.044 ms |
| Real tile inflate, gather and blend, emulated A7 median / p95 | 0.186 / 0.262 ms | 0.196 / 0.261 ms |
| Ready sweep RSS delta | +84 KiB | +16 KiB |
| Cold init + attach, light on, host median | 7.140 ms | 7.331 ms |
| Cold init + attach, light off, host median | 7.219 ms | 7.686 ms |
| Cold attach alone, on / off, host median | 3.109 / 2.947 ms | 3.148 / 3.173 ms |

Cold attach used ten data-evicted host samples per lamp in each build. It read one bare f000 payload, 84,188 B on and 67,179 B off, with the face assets loaded after first present. The same native library, texture dimensions and tile sizes also apply to the earlier 0.213 ms emulated A7 estimate. The measured r4.2 slowest variant mean was 0.329 ms, within the 1 ms compute target. The 293.30 ms panel measurement remains the device reference. [Before metrics](checks/display/63aed96f/faces-r42/before/host-display.json) · [After metrics](checks/display/63aed96f/faces-r42/host-display.json) · [Before cold profile](checks/display/63aed96f/faces-r42/before/cold-profile.json) · [After cold profile](checks/display/63aed96f/faces-r42/cold-profile.json) · [A7 benchmark](checks/display/63aed96f/faces-r42/bench-arm.json)

Lean 41% → 42% changed only the frozen display tile, with no frame reads. The rear and hidden fallback checks passed, and switching lamps read the shared UV only once. Boot passed all 12 scenarios, wake and retained Home passed, and the 68/66/63 MiB memory gates passed. The 288 host live/cached comparisons and eight frame-zero master checks were pixel exact. Native caches also matched Python for both tint colours on the host and emulated A7. [Lean proof](checks/display/63aed96f/faces-r42/lean-print-41-to-42-1x.png) · [Boot proof](checks/display/63aed96f/faces-r42/boot/preview/noflash-rebase/results.json) · [Wake log](checks/display/63aed96f/faces-r42/wake.log) · [Retained and tint tests](checks/display/63aed96f/faces-r42/host-regression.log) · [Native tint report](checks/display/63aed96f/faces-r42/tint-native.json)

## R4 real bake

Pack `5c507c85` passed the 42-case real-layer LVGL proof at f000, f012 and f036 under both lamps. The rear view renders the one-word top-bar status with clearance before the nozzle reading. In lean mode a 41% → 42% step changed pixels within the f000 screen tile while the angle and base bank stayed fixed. The full sweep also covered all 144 angle/lamp combinations. All 72 cases with a display drew it, and the other 72 reported that the fallback should show. The f012 lamp toggle read the common UV payload once and applied the distinct gain for each lamp. [1:1 status and fallback sheet](checks/display/5c507c85/display-crops-1x.png) · [1:1 lean proof](checks/display/5c507c85/lean-print-41-to-42-1x.png) · [Host proof metrics](checks/display/5c507c85/host-display.json)

| Real-layer cost across 72 visible variants | Host | Cortex-A7 emulated |
| --- | ---: | ---: |
| Median | 0.053 ms | 0.213 ms |
| p95 | 0.098 ms | 0.308 ms |
| Slowest variant mean | 0.116 ms | 0.374 ms |

Each variant used its real compressed gain and UV payload and the 42% face, with 64 repetitions of inflate, gather and opaque blend math. The largest tile had 5,412 pixels. The emulated results meet the 1 ms compute budget. The host LVGL warm tile update measured 0.027 ms median and 0.029 ms p95, with +84 KiB RSS after the two-lamp Ready sweep. The measurements exclude printer storage latency and scanout. [Host benchmark](checks/display/5c507c85/bench-host.json) · [A7 emulated benchmark](checks/display/5c507c85/bench-arm.json)

Data-evicted host cold init plus attach was 8.780 ms light on and 8.934 ms light off. The same host session measured `c52b0a1b` at 7.735 and 7.342 ms. R4 attach took 3.502 and 3.407 ms, with one bare rest-frame read per lamp and lazy status assets. The earlier 293.30 ms panel measurement used the prior loader. [R4 cold profile](../../evidence/printer/colour-acceptance/5c507c85/cold-profile.json) · [c52b0a1b cold profile](checks/display/5c507c85/cold-c52b0a1b/cold-profile.json)

Boot replay passed all 12 scenarios with the host fixture's raw frames and receipt rebuilt from r4. The cold handoff compared all 384,000 first-screen pixels and continued through f014, f015 and f016. The shared bootscreen index still identifies `c52b0a1b`, so release packaging needs boot assets built from the new pack. The retained and wake checks passed, including the four P2-8 paths. Tint matched across 288 live/cached frames and eight frame-zero master comparisons. The worker check passed admission at 68 MiB, parent cancellation below 66 MiB, and independent child cancellation below 63 MiB. [R4 boot replay](checks/boot-team/5c507c85/preview/noflash-rebase/results.json) · [Shared boot index](../../../perf/bootscreen/assets/hero.index)

## Mock design and measurements

The face pairs an oversized state ring with one word or number. The bottom edge repeats the state colour or completion fraction. On the mock, the green Ready check reads at the front and three-quarter views without adding a second Home label. The rear pose shows the back of the screen. I recommend the compact top-bar fallback. It preserves a single place to look when the printer turns away or the hero is hidden, and keeps the caption out of the model's reflection. [1:1 status crops](checks/display/proof/display-crops-1x.png) · [Top bar, rear](checks/display/proof/fallback-topbar-rear.png) · [Caption, rear](checks/display/proof/fallback-caption-rear.png) · [Top bar, hidden](checks/display/proof/fallback-topbar-hidden.png) · [Caption, hidden](checks/display/proof/fallback-caption-hidden.png)

The original mock used black `BG`, Inter ExtraBold, and the r5 `OK`, `WARN`, `BAD`, `TX3`, `S3`, and `SILVER` tokens. Heating and Printing shared the filament accent and an `S3` track in that mock. The bake contract's `TX1` means `TX` in the SPEC. Offline uses 40% of its face brightness. All words share one cap height sized to the widest word in 97 px, and the numeric states use a fixed size across steps. [SPEC tokens](../../../design/SPEC.md#L18)

## Runtime and budget

The selected path gathers bilinear UV samples for the current tile in native code and draws their rounded RGB gain as one opaque additive LVGL child above the filament layers. The 192 KiB budget applies to the reusable, decoded gain and UV payloads. State and percent changes rebuild one face texture and one tile. In a frozen print view, the current frame's gain and UV stay resident and no base frame is read.

| 70×40 CPU component | Host | Cortex-A7 emulated |
| --- | ---: | ---: |
| Inflate gain and UV, gather, and add one tile | 0.050 ms | 0.168 ms |
| Add a pre-warped tile | 0.003 ms | 0.049 ms |
| Pre-warp 56 visible tiles per state change | 2.347 ms | 7.867 ms |
| Pre-warp 144 tiles per state change | 6.673 ms | 16.918 ms |

The fixed-size pre-warp benchmark uses 627,200 bytes for 56 tiles or 1,612,800 bytes for 144. The hand-traced mock has 28 visible angles and 597,056 bytes of actual per-variant tile payloads if cached as full ARGB. The native path meets the 1 ms compute target at the emulated size and avoids refilling that cache on each percentage change. The emulation measures in-memory inflate and the saturating blend math. Storage misses and device scanout are outside that measurement. [Host benchmark](checks/display/bench-host.json) · [A7 emulated benchmark](checks/display/bench-arm.json) · [A7 56-tile benchmark](checks/display/bench-arm-visible.json)

The live LVGL proof measured 0.034 ms median and 0.037 ms p95 for a warm tile update on the host. Median frozen percentage change took 0.986 ms and the first live status took 32.601 ms on this WSL run. `/proc/self/smaps_rollup` showed **+84 KiB RSS** after repeating the full two-lamp sweep with Ready displayed. The decoded payload cache held 196,419 bytes at the sample. Printing or Heating retains one additional 24,000-byte track mask. All seven native face textures matched the generated PNGs, and the 42 proof cases matched exact integer gain and LVGL additive results. A delete closed the face archive and removed the visibility callback. [LVGL proof measurements](checks/display/proof/host-display.json)

## Cold attach and handoff

The 293.30 ms panel cold-start figure remains the earlier measurement. On the mock pack the data-evicted host run read only the selected f000 base for a bare attach, 78,741 bytes light on and 65,636 bytes light off. Host init plus attach was 17.09 ms on and 8.40 ms off, with attach medians of 7.12 ms and 3.62 ms. The corresponding original-pack combined medians were 18.61 ms and 24.73 ms in the same session. These WSL timings include filesystem variance. The native library, face archive and display payloads first load after the live status is applied. [Mock cold profile](checks/display/cold-mock/cold-profile.json) · [Original cold profile](checks/display/cold-original/cold-profile.json) · [Mock fresh import](checks/display/cold-mock/cold-import.json) · [Earlier panel record](../../RUNTIME-REPORT.md#L211)

The original mock used the hand-traced layer on the v2 pack. The r4 section above records the real bake. [Current host projection check](check-display.py) · [Runtime hooks and packaging](HOOKS.md#8-status-on-the-printer-display)
