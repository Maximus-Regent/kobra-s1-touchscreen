# r5.1 polish delta

[PATCH-R5.1-DELTA.diff](PATCH-R5.1-DELTA.diff) applies after the r5 prototype. See the
[round-four review](../review/design-r4/REVIEW.md#p2) for the findings.

| Finding | Fix | Headless evidence |
|---|---|---|
| P2-1 · Dark markers | The 12 px marker uses black fill and its 1.5 px silver rim. Full spool bitmaps keep their windings. | [Files](after-host/r51-04-files.png), [dark colors](after-host/r51-74-files-four-dark-dots.png) |
| P2-2 · Multi-sentence status | Start and Print pass status copy through the same sentence-break helper. The runout note uses two lines, each a sentence. | [Start mismatch](after-host/r51-14-start-anyway.png), [runout](after-host/r51-57-paused-runout.png) |
| P2-3 · Loading phases | The tile follows the live heating and feeding phase. The action retains its slot-specific operation label. | [Heating](after-host/r51-21-filament-loading.png), [feeding](after-host/r51-60-filament-feeding.png) |
| P2-4 · Long Start title | The routine hint disappears under a wrapped title. The compact stat baselines stay at y 220. | [Three-filament Start](after-host/r51-80-start-three-filaments.png) |
| P2-5 · Jog precondition | A disabled jog tap flashes Home all twice. The firmware precondition dialog uses a neutral surface and plain guidance. | [First pulse](after-host/r51-83-disabled-jog-first-pulse.png), [second pulse](after-host/r51-85-disabled-jog-second-pulse.png), [dialog](after-host/r51-26-error-card.png) |
| P2-6 · About versions | Settings loads versions through queued read-only Moonraker requests and only shows cards with a reported version. The other Settings cards keep their positions while results arrive. | [Unavailable](after-host/r51-27-settings.png), [reported versions](after-host/r51-87-settings-versions.png) |
| P2-7 · Boot loading and Wi-Fi text | Assigned to the boot track. | Merged build |
| P2-8 · Hero park angle | Assigned to the 3D track. | Merged build |
| P2-9 · Pause copy | A screen-initiated pause reads “You paused the print.” | [Paused](after-host/r51-41-paused.png) |
| P2-10 · Fallback | Use the review’s headline and reassurance, with a card sized from its content and the actions anchored at y 392. | [Fallback](after-host/r51-50-fallback.png) |
| Error excerpt punctuation | Explicit line fitting ends a shortened excerpt with U+2026. | [Printer stopped](after-host/r51-46-printer-stopped.png) |
| Filament selection color | A paused print uses the neutral selection ring and “In toolhead.” The feeding accent returns when printing resumes. | [Printing](after-host/r51-88-filament-printing-blue.png), [paused](after-host/r51-89-filament-paused-blue.png) |
| QR contrast | The quiet zone and light modules use `#f0f1f3`. The module pattern matches r5 pixel for pixel. | [Print failed](after-host/r51-45-print-failed.png), [printer stopped](after-host/r51-46-printer-stopped.png) |

Settings checks printer information and the optional update-manager record for Rinkhals. The version
fixtures exercise successful and unavailable responses. [Moonraker printer information](https://moonraker.readthedocs.io/en/latest/external_api/printer/#get-klippy-host-information) · [Update status](https://moonraker.readthedocs.io/en/latest/external_api/update_manager/#get-update-status)

The Storage card reads free space for the print-file volume. In the host fixture that path is on the
workstation, so the host value represents its disk.

The host matrix and additional fixtures passed 89 distinct scenarios with zero unintended truncation
and a minimum top-bar gap of 16 px. The disabled jog sent zero fixture commands. Pixel checks covered
both outline pulses, dark rims, the paused Filament ring, and both QR matrices. Applying the base patch
and this delta in order reproduced both updated source files byte for byte.
[Host matrix](evidence/r51-host-host.log) · [Additional fixtures](evidence/r51-host-extras.log)

---

# Design fix round 3

The r5 prototype applies the [round-three review](../review/design-r3/REVIEW.md). See [APPLY.md](APPLY.md)
for the binary-inclusive patch against `project/app` and the [capture index](after-proto/README.md) for the
physical and headless PNGs.

| Finding | Fix | Evidence frame |
|---|---|---|
| P0-1 · Offline top bar | `OFFLINE` at x 16 with the error overline’s type treatment and `TX3`. Stale temperatures retain their own columns. The host measures every visible top-bar gap. | Host `r5-48`, `r5-49` |
| P1-1 · Problem chips and dark filament dots | Problem chips use a red Lucide circle-alert or an amber triangle-alert. Dark filament has black fill, a 1.5 px silver rim and one 1 px winding. Black, dark gray, navy and dark brown share the same dark-dot treatment. | `r5-04`, `r5-07`, `r5-58`; host `r5-74` |
| P1-2 · Reserved amber | Accent hues 25°–65° fall back to silver. The spool bitmap retains the filament color across Home, Print and Filament. | Panel `r5-65`–`r5-67`; host `r5-68`–`r5-73` |
| P2-1 · State word spacing | Print-family filename anchors to x 132. Done and Stopped flow with a 16 px measured ink gap. | `r5-29`, `r5-30`; host `r5-42`, `r5-44` |
| P2-2 · Apostrophes | UI copy uses U+2019. The host checks visible non-filename copy and preserves an owner filename containing U+0027. | `r5-48`, `r5-58`; host `r5-28`, `r5-45`, `r5-46`, `r5-79` |
| P2-3 · Iconless faces | Each line centers on the button’s axis. | `r5-54`, `r5-60` |
| P2-4 · Filament progress | Heat-up fills the first half and elapsed feeding advances from 50% to a 95% cap. The underline disappears when the operation leaves the busy state. | `r5-60`; host `r5-21`, `r5-59`, `r5-77`, `r5-78`, `r5-82` |
| P2-5 · Four-tool metadata | Compact Start keeps Time, Filament and Layers, with the label baselines at y 220 under a two-line title when needed. The Files band also fits the measured three-dot duration. | `r5-55`; host `r5-80`, `r5-81` |
| P2-6 · Note wrapping and CJK orphans | Break Start notes between sentences within the content column. Rebalance CJK orphans by character count. | `r5-14`, `r5-04` |
| P2-7 · Home preparation status | The busy face shows Heating bed and a live temperature line. It shows Leveling and Loading filament when the corresponding status is reported. | `r5-54`; host `r5-61`, `r5-75`, `r5-76` |
| P2-8 · Runout action | The Filament button repeats the amber `Slot 2 · ran out` caption from the FILAMENT block. | `r5-57` |
| P2-9 · Disabled Start | Keep the play icon and `Start print` in `TXOFF`, with `after the current print`. | `r5-40` |
| P2-10 · Idle loaded slot | Show a ten-pixel silver dot and the spool’s color name. | `r5-63` |
| P2-11 · Empty state type | The spec now assigns in-page empty headings to `TITLE` 24. | [SPEC §1.1](SPEC.md#11-type-scale-inter-via-tiny_ttf-8-instances-total); host `r5-16`, `r5-17`, `r5-38` |
| N-P1-1, S-4 · Partly fixed Files dot | The P1-1 marker split resolves the remaining Files chip ambiguity. | `r5-04`, `r5-07`; host `r5-74` |
| N-P1-7 · Partly fixed compact Start | The P2-5 layout keeps the stat trio for both three and four filaments. | `r5-55`; host `r5-80` |

### Premium refinements

| Review item | Disposition | Reason and evidence |
|---|---|---|
| Typographic punctuation and overline alignment | Done | Local type and spacing changes. `r5-29`, `r5-30`, `r5-48`, `r5-58` |
| Honest busy states | Done | Live phases, centered labels and bounded progress. `r5-54`, `r5-60`; host `r5-75`–`r5-78` |
| Start metadata skeleton | Done | Three 64×20 stat bars and two default filament rows reuse `S` while the tool count is pending. Host `r5-53` |
| Consistent lighting on 3D imagery | Deferred | The Home and ACE render rigs are owned by the 3D track. A consistent lighting pass needs both source scenes. |
| Ordered dither for rendered imagery | Deferred | The full pass needs matching 3D bakes and a thumbnail cache version change. Both cross asset pipelines outside this sign-off patch. |

The 50-second feeding estimate rounds the configured tube travel and slow toolhead feed plus purge. A nozzle
already at the gate temperature can skip heat-up when the heater is off. Completion comes from the operation state.
The Home stage label falls back to the generic preparation step
when the firmware sends no specific leveling or loading status.

### Verification

The headless LVGL matrix and edge pass covered 82 distinct scenarios. The runner found zero unintended
text truncation. Minimum visible top-bar clearance was 16 px across the matrix and 19 px in both offline
scenarios. The Tune framebuffer stayed unchanged while telemetry updated under the dialog. The review’s
`extent.py` and `px.py` checks measured the overline gaps and the dark-chip pixels directly. The r5
pixel checks also verified button centering, the feed cap, and the silver accents on yellow, orange and
black spools. [Host matrix](evidence/r5-host-host.log) · [Edge pass](evidence/r5-host-edges.log)

The exact 23-frame panel sequence also passed locally, including the slot-picker round trips and the
offline recovery transition. [Capture rehearsal](evidence/r5-host-panel.log)

Python compilation and the LVGL API check passed. Both icon packs decoded to the generated PNG pixels.
Applying the binary-inclusive patch to a fresh `project/app` copy reproduced the prototype overlay
byte for byte. The baseline supplies the Inter fonts and startup bitmap.

### Panel session and recovery

The design runner acquired the FIFO lock at 20:47:31 and saved 15 of the 23 planned PNGs. It exited the
capture loop at the next memory check after yellow Filament (`r5-67`). Available memory was 61,168 KiB,
below the 61,440 KiB guard. The offline pair and orange/black feeding sets have headless frames. Final
sign-off panel captures are assigned to integration. [Panel log](evidence/r5-panel.log) · [Capture index](after-proto/README.md)

The lock owner entry used the waiter restart time (19:50:30) as its timestamp. This made the lock appear
about 57 minutes older than it was. The watcher showed the deployed app running and no design lock at
20:47:20. The runner logged one deployed process at its restore check and release at 20:50:12, 161 seconds
after acquisition. The lead’s restore overlapped this cleanup. The next watcher sample, with `fx60-rga`
holding the lock, counted two `python main.py` commands. Their working directories were not recorded in
that sample. The local runner now stamps the owner at acquisition and checks for an existing deployed
process before starting one. [Lead watchdog](../lead/watchdog.log) · [Lead incident note](../lead/STATE.md)

`integ/READY` and the integration changelog still describe the performance stack. Its r5 port is a private
work in progress. `PATCH-INTEG.diff` is pending a published design-merged base.

---

# Design fix round 2

The r4 prototype is in [app/](app/). The integration references are [SPEC.md](SPEC.md),
[APPLY.md](APPLY.md) and the [asset guide](assets/README.md). The [capture index](after-proto/README.md)
tracks physical panel evidence.

| Review finding | r4 implementation |
|---|---|
| N-P0-1, P-1 | Warm the Inter 120 degree glyph and render it with the HERO digits. |
| N-P1-1, H-1, L-1, P-2 | Bake a darker spool body with lighter windings, a highlighted flange and a continuous hub rim at every size. Empty slots retain hollow rings. |
| N-P1-2, H-2, L-2, T-5 | A noninteractive busy face keeps work readable and fills its underline from live heat-up. Start metadata loading uses one message. |
| N-P1-3, T-2 | Blocking rows and chips use red. Overridable mismatch and shared-slot rows and chips use amber. |
| N-P1-4, F-1 | Use “Shared slot 3” and “Slot 2 isn't PETG.” The runner checks all problem labels for CLIP and measured fit. |
| N-P1-5 | Redraw the nozzle as a heater block with fins and a tapered tip at 24 and 28 px. |
| N-P1-6, G-1, B-2 | Use “Stock screen” and “Hold · restarts” on enabled recovery actions. |
| N-P1-7, T-1 | Use a 256×224 thumbnail and stat trio for 1–2 tools. Use 256×152 for 3–4 tools. Both leave 16 px before the rows. |
| S-1, F-3, X-1 | Balance short second lines in wrapped content and preserve whole words around the name ellipsis. |
| S-2, S-5, C-3 | Use US English and true U+2212 jog labels. All four Inter weights contain the glyph. |
| S-3, S-4 | Use the new spool silhouette and bake a 1.5 px separator for overlapping dots. The dark dot has a silver rim. |
| S-6, L-4, L-6 | Right-align dryer status to x 784 and use a neutral flame. |
| S-7, P-5 | Use a 48 px banner with one line, including “Loaded into the toolhead. Printing continues.” |
| S-8 | Use a 10 px silver dot before neutral Feeding on Home and Filament. |
| H-3, H-4, H-5, P-3 | Share the slicer hint, promote Files on empty Home, and share heat-up wording between Home and Print. |
| F-2, F-4, F-5, F-7 | Use image-off for missing thumbnails, align CJK line pitch and baseline, keep sort plain and dim it when empty. |
| F-6 | Dark plate conversion applies gamma 0.7 and an 18% object luma floor. Cache v3 preserves conversion compatibility. |
| T-3, T-4, T-6 | Explain the current and required material, dim Delete for the active file, and promote Back to files when a file is gone. |
| L-3, L-5 | Mark the selected slot Loading, show nozzle temperatures and then Feeding, and make available Load primary. |
| C-1, C-2 | Show Heater off, Holding, Cooling or Heating with a trend-based ETA when available. The Move error explains the next tap in place. |
| G-2 | Show free space on the print volume and the configured screen dim interval. |
| P-4 | Change the FILAMENT block to an amber runout ring and slot caption. |
| D-1, D-2 | Use the lowercase stopped-time continuation and align the bed reading with the bottom of the thumbnail. |
| X-2, X-3 | Add a 96 px QR for the LAN Klipper log and use the error layout plus a shortened log path in fallback. |
| B-1 | Align reconnecting and the clock to the same x 656 edge. |
| 3D handoff · Home | Use “Loaded” in the idle active-slot chip. The fixture checks the 92 px budget at 168 px. |
| 3D handoff · Dryer | Keep the icon and swap an over-width material list for the material count. |

The thermal ETA uses an observed rise over eight seconds. Unknown busy progress leaves the underline
track empty. The Start loading well uses the common 1–2-tool height until metadata supplies the tool
count. Home uses the same hand-broken slicer hint as Files and wraps the first clause to fit its card.

Python compilation, design API checks, icon-pack pixel checks, U+2212 font coverage and
byte-for-byte `patch -p1` reproduction passed. The QR encodes Moonraker's documented read-only
Klipper log endpoint. [Moonraker file API](https://moonraker.readthedocs.io/en/latest/external_api/file_manager/#download-klippylog)

The headless renderer verified all 64 frames, consecutive-frame differences and a frozen Tune
background. Pixel checks covered the degree at cap height, 50% nozzle progress, the amber runout
ring, the reconnecting right edge and matching Latin suffix baselines within 1 px. Both QR crops
decoded to the fixture LAN URL.

The physical panel matrix contains all 64 states. Three capture passes supplied 17, 13 and 34
verified frames. A delayed touch release reached the fake hold action during the first pass and
a dropped rail tap stopped the second. The runner now uses shorter test holds and checks navigation
before advancing. It waits for both the isolated proxy and an app-ready marker. It polls the FIFO
with one shell read every 45 seconds and stages the test copy only under the lock.

The final 289-second panel session restored and verified exactly one deployed `python main.py` before
releasing the lock. Recorded memory guards stayed above 60 MiB. The temporary test copy was removed.
The panel frames passed the same pixel checks and QR decoding as the headless run. The wake fixture
verified the consumed touch and the requested 70 and 255 brightness levels through a fixture file.
The [capture index](after-proto/README.md) lists every file. The native-pixel crops show the
[Home hero](evidence/r4-hero-1x.png) and [Files thumbnail](evidence/r4-files-thumb-1x.png).

The deployed firmware's QR download path remains an integration check. The complete panel matrix
is ready for the assigned reviewer's sign-off.

---

# Design fix round 1

The changes are in the r3 LVGL prototype. [APPLY.md](APPLY.md) describes the components for integration.
[SPEC.md](SPEC.md) defines the final tokens and [assets/README.md](assets/README.md) covers regeneration.

| Review finding | Status | Result |
|---|---|---|
| E1 | Fixed | The runner checks the rendered state and compares consecutive PNGs. Files loading and both Controls tabs have distinct panel frames. |
| E2 | Fixed | The panel shows the start error clearing, followed by heating with the bed at 41° and its target at 60°. |
| E3 | Fixed | Tune has a verified panel capture. |
| E4 | Fixed | The index contains all 55 physical framebuffer captures, including application startup, wake, fallback and CJK names. |
| S-P0-1, F1 | Fixed | Measured single-line chips use the real CAPTION width. All four regression strings fit, including the four-dot group. |
| S-P0-2 | Fixed | Start notices carry the command and originating job. A resolved job or navigation dismisses the card immediately. |
| S-P1-1, P1 | Fixed | Rail and tabs use S3. Choice surfaces use the 3 px TX outline, including Tune and the Files sort. |
| S-P1-2, L1 | Fixed | Pillow bakes the spool shading and hub per size. Runtime recolour creates a cached opaque XRGB blit for each backing surface. |
| S-P1-3, T3 | Fixed | Start and Print use the same shaded spool. The Start slot column shows explicit match text. |
| S-P1-4, P6 | Fixed | S2 on Print and S3 on Home give a visible track. Print retains its 4 px marker. |
| S-P1-5 | Fixed | S2 pressed fill and a 4 px BAD or TX underline. Only the square strip changes width. |
| S-P1-6 | Fixed | White status word and coloured dot. Print uses a neutral overline. |
| S-P1-7, X1, X6 | Fixed | Error headlines and plain sentences come from the Klipper and ACE mapping. Raw text has a three-line limit and a log path. |
| S-P1-8, X2 | Fixed | Full-screen error information uses an outline card. |
| F2 | Fixed | Known missing or failed thumbnails show the Files glyph. Pending loading wells stay blank. |
| F3 | Fixed | Measured multiline names retain the suffix on Files, Start and Home. |
| T1, T2 | Fixed | 256×160 thumbnail, bottom-aligned rows, Start 440 px left and Delete 216 px right. |
| S-P2-1 to S-P2-7 | Fixed | Control titles, cap and baseline alignment, 3 px marks, hotend and spool glyphs, DIM and smaller HERO units. |
| H1, H5, H7 | Skipped | The 3D track owns the frame sets, device-screen texture and highlight peak. |
| H2, H3, H6 | Fixed | Smaller Home names, pending start shown on the action, active spool marked Feeding. |
| H4 | Partly | Shows live bed or nozzle heating when targets are reported. The status payload does not provide probe counts. |
| F4 | Skipped | Retained the 32 px band. An adaptive chip needs alpha-bound placement and thumbnail cache changes. |
| F5, F7 | Fixed | 64 px pager hit targets and object-only gamma lift for dark thumbnails. |
| F6 | Skipped | Thumbnail arrival animation belongs with the motion and pipeline integration. |
| T4–T7 | Fixed | Explicit match, different and empty states, 24 px check, balanced two-line titles and slot guidance. |
| L2–L4 | Fixed | Empty-tile guidance, active print slot selection and the detail divider. |
| C1–C5 | Fixed | Target overline, homing primary, segmented track, print-only Move explanation and 72 px presets. |
| C6 | Skipped | Extrude and retract, fans and jog-distance selection were deferred by the lead. |
| G1–G3 | Fixed | Stable Wi-Fi title and detail, note near the actions, Stock screen label. |
| P2 | Partly | Actions are 240/176/160/168 px. Filament gets extra width for the 28 px spool and colour label. |
| P3–P5 | Fixed | Spool and slot information, smaller time units, aligned overlines. |
| D1–D3 | Fixed | Stopped identifies elapsed time and progress. Done uses the removal wording and taller thumbnail. |
| X3–X5 | Fixed | Error overline fills the left of the top bar, modal OK is primary, body sentences use periods. |
| B1–B4 | Fixed | Centred states, shaded boot spool, stale readings and reconnecting status, 3 px unplug mark. |

The error and Tune dialogs freeze live updates and signature redraws underneath. The HERO cache warms
ten digits before the app loop. The Home hero in this prototype is a static frame. Suspend the turntable
timer in the integrated app when a modal opens.

[Capture index](after-proto/README.md) lists 55 physical panel frames. Three FIFO sessions completed the matrix.
The first two exposed capture navigation issues, which the runner now handles by selecting Temperature explicitly,
waiting for the expected view, and retrying navigation taps when needed. All sessions stayed within the hold budget.
The wake check read backlight levels 70 and 255 and confirmed that the first touch left Home open.
Startup was exercised by launching the test app with the startup fixture.
The final session released the lock after 206 seconds. The runner verified exactly one normal app
process with its working directory in the deployed app before release. The r3 staging copy was removed.
The native-pixel crops show the [static hero](evidence/r3-hero-1x.png) and
[Files thumbnail](evidence/r3-files-thumb-1x.png).

Python compilation, the design API check and byte-for-byte patch reproduction passed. The host test
confirmed an unchanged framebuffer when telemetry changed behind Tune. See APPLY.md for the binary asset list.
