# Touch feel

| Metric | Before | After | How measured |
| --- | ---: | ---: | --- |
| Accidental file activations while dragging | 6 / 60 | 0 / 60 | 18:47 KMS base, paired WSL native LVGL and emulated DRM device, six seeds |
| Intended page reached after a short fling | 0 / 12 | 12 / 12 | 18:47 KMS base, paired WSL native LVGL and emulated DRM device, both directions |
| Press feedback and slide-off | — | Passed | Host KMS page pixel checked before release. Slide-off cleared the pressed state and the subsequent release opened no file |
| Accidental actions after sliding off a print control | 14 / 16 | 0 / 16 | 18:47 KMS base, native LVGL and emulated DRM. Tune, Pause, Stop, Filament, Menu, Light and Resume, with release outside and after reentry |
| Confirm hold | 1.0 s token | 1.0 s token, passed | Host verified early release, movement cancellation and one fire per completed hold |
| Hold confirmation CPU work | 18.80 M instructions | 20.20 M (+7.44%) | 18:47 base, paired PARTIAL Callgrind, three runs each, synthetic pointer |
| Files next / previous CPU work | 15.84 M / 11.13 M instructions | 16.10 M / 11.42 M (+1.65% / +2.57%) | 18:47 base, paired PARTIAL Callgrind, three runs each, arrow taps |
| Raw fts_ts axes and driver identity | X 0–799, Y 0–479, chip ID `0x5456`, 5 contacts | X 0–799, Y 0–479, 5 slots, fuzz/flat/resolution all zero | Historical panel boot log and live EVIOCGABS. BTN_TOUCH, touch major and pressure are exposed |
| Raw report rate, jitter, and physical DOWN/UP latency | Unmeasured | Unmeasured | Boot log inspection for configured rate. Actual cadence, noise and contact latency need physical touches |
| Injected DOWN to first scanned-out pixel, target p95 ≤25 ms | 9.66 ms median / 104.68 ms p95 | 11.72 ms median / 184.18 ms p95 | 18:47 KMS base, paired `rp.py` probe, 24 presses per arm. The target was missed |
| Panel accidental file activations while dragging | 7 / 60 | 0 / 60 | 18:47 KMS base, paired evdev replay of modeled trajectories, 6 intentional taps registered per arm |
| Panel intended page reached after a short fling | 0 / 12 | 12 / 12 | 18:47 KMS base, paired evdev replay in both directions |

`PATCH-INTEG.diff` applies to the 18:47:32 EST `integ/READY` snapshot. Both A/B arms use the same LVGL selection, ordered evdev reader and KMS display path. The candidate adds an observer on timestamped reports. The prototype diff targets the pre-READY private snapshot. [Integrated patch](PATCH-INTEG.diff) · [Integration snapshot](../../integ/READY)

The first panel hold collected read-only evdev metadata. The fake proxy did not finish binding within the runner's original fixed startup wait, so the hold ended before stopping the deployed app or injecting any events. I cleared the empty lock left by BusyBox's missing `rmdir` and verified one deployed app, PID 2947, with K3SysUi paused. The lead authorized a retry after a full dry run. The new runner waits for HTTP 200 and each app's first presented Files frame, then verifies restoration before releasing the lock. [Live capabilities](evidence/evdev.json) · [Dry run](panel-dry-run.sh)

## Paired panel validation

The second hold ran base → candidate → base → candidate with stock LVGL on the 18:47 KMS app, at nice +10, with K3SysUi paused and the camera streamer present. The fake catalog had 12 files. The probe used an inert button and sampled its pixel on the active KMS buffer returned by the CRTC. All 48 presses produced a visible pixel change. In each arm 16 of 24 did so within 25 ms.

| Run | Median first pixel | p95 first pixel | Range |
| --- | ---: | ---: | ---: |
| Baseline 1 | 9.55 ms | 104.68 ms | 7.72–104.68 ms |
| Candidate 1 | 13.21 ms | 184.18 ms | 8.25–184.18 ms |
| Baseline 2 | 11.00 ms | 239.10 ms | 6.73–239.10 ms |
| Candidate 2 | 10.98 ms | 353.19 ms | 7.79–353.19 ms |

p95 uses the nearest rank, so the per-run p95 at 12 samples equals the maximum. Both arms showed long tails. The candidate's pooled p95 was higher, and this slot does not establish what caused the tails. Sampling starts at injection and ends at the first changed pixel read from the scanned-out buffer. This excludes physical contact and optical scan timing. [Baseline 1](evidence/base1.lat) · [Candidate 1](evidence/candidate1.lat) · [Baseline 2](evidence/base2.lat) · [Candidate 2](evidence/candidate2.lat)

Each arm replayed 66 contacts from the same six seeded trace sets. The candidate hit all 66 page expectations, including the first and last edges, with zero unintended opens. The runner verified the deployed app was restored as PID 2171, released the lock, and collected the evidence. I removed the track's temporary printer files after collection. [Baseline 1](evidence/base1.csv) · [Candidate 1](evidence/candidate1.csv) · [Baseline 2](evidence/base2.csv) · [Candidate 2](evidence/candidate2.csv) · [App log](evidence/panel-app.log)

## First-pixel path audit

The ordered reader calls the candidate's observer synchronously just before LVGL handles the down report. The observer initializes the contact, checks the Files viewport and arms the existing contact timer. The widget's PRESSED callback then sets the fill and readies the refresh timer in the same input dispatch. Slop applies on subsequent movement, the one-second hold gates confirmation, and the least-squares fit and page decision run after release. Click callbacks still run on LVGL's release-time CLICKED event. The 8 ms active read timer, FD readiness loop and KMS flush code come from the same base in both arms.

I ran two alternating host trials per arm with 120 presses per control per trial. The harness uses native LVGL and the production KMS page writer with a mocked DRM device. It checks the pressed color at first KMS submission and again after presentation, both before release. Every toolbar probe and Files tile press passed. On the toolbar probe used for the printer A/B, median thread CPU time from input read to the pressed-state callback was 14.8–16.0 µs baseline and 16.6–16.7 µs candidate. The candidate's p95 CPU time from read to page submission was 150.1–163.5 µs across the two host trials. The Files viewport adds hit-area work and can reset a settling grid on a new down. The printer's latency probe is outside that viewport, and the host measurement used a stationary grid.

This confirms an immediate press dispatch with a small amount of synchronous work before the visual callback. The host test excludes ARM scheduling and live DRM flip waits, so the 79.50 ms increase in pooled panel p95 remains unattributed. The patch is unchanged after this audit. [Audit tool](check-press-path.sh) · [Host trace](evidence/host-press-path.log)

## Gesture tuning

- Raw displacement cancels a tap or hold at 12 px in any direction, and latches for the contact. A 17 px within-card drag reproduced an accidental action at the original 20 px threshold. The modeled stationary taps drifted by up to 4 px. Native PRESS_LOST releases the pressed fill when the finger leaves the target, even when total travel stays below slop.
- On the print screen, the baseline opened Tune after the reported `(530,421)` → `(535,370)` drag and after a 5 px slide off its top edge. It also activated Pause, Filament, Menu, Light and Resume after leaving their hit areas. The candidate canceled all 16 tested releases, including returning inside and waiting beyond the Stop hold threshold after dragging out. Tune still opens on tap, and Pause and a completed Stop hold each produced one fake command. [Before](evidence/host-before.log) · [After](evidence/host-after.log)
- The 52 px page distance and 1.6 horizontal dominance are the existing Motion values. A release can also cross the page threshold with the projected travel of a fling. The fit uses up to eight distinct coordinate samples in the last 80 ms, spans at least 16 ms, and expires 45 ms after the last movement. The 450 px/s floor rejects slow drags. The 44 px modeled flings fit 770–997 px/s and turn the page. A 43 px stroke that pauses for 90 ms stays on the current page.
- Each page gesture moves at most one page. Drag feedback follows the current sample through a speed-adaptive first-order filter and a bounded elastic displacement. The interior translation approaches 80 px and the first and last edges approach 32 px. The active page is updated on release and the retained grid settles over the existing 220 ms spring or 280 ms cubic ease-out. The grid does not keep a second page of thumbnails for this effect.
- Tap hit testing and the down and up edges use unfiltered coordinates. The visual filter acts on Files drag offset only and adds no sample buffer or timer stage. Its 8 Hz base cutoff and speed gain of 0.035 Hz per px/s still cause some spatial lag at low speed. The app inherits ordered, descriptor-driven input and Motion's 8 ms active read timer. Panel latency and CPU effects remain measurement items.
- The first PARTIAL pass measured a 14.63% hold instruction increase. Moving cancellation from repeated LVGL callbacks to the first report past slop reduced it to 7.44%. Both arms flushed exactly 55,532 pixels during the hold and 201,600 in each arrow case. The cost harness uses the synthetic pointer fallback, which samples through LVGL while held. The hardware path uses its evdev report observer. [Final PARTIAL comparison](evidence/perf-lab-partial.json)
- The model includes quantization, correlated coordinate noise, irregular reports and accelerated flicks. It exercises 8, 10 and 13 ms reporting intervals around the published 120–125 Hz reference range and slower cases. The noise model is a stress assumption, and the traces carry no measurements of the Kobra controller. Casiez et al. motivates increasing the cutoff with speed. Android's velocity-driven deceleration is a reference for modeling flings. The app uses Motion's existing cubic curve. [Input sampling study](https://research.google/pubs/modeling-and-reducing-spatial-jitter-caused-by-asynchronous-input-and-output-rates/) · [1€ filter paper](https://direction.bordeaux.inria.fr/~roussel/publications/2012-CHI-one-euro-filter.pdf) · [Android OverScroller](https://android.googlesource.com/platform/frameworks/base/+/android14-d1-s3-release/core/java/android/widget/OverScroller.java)

## Cross-track hunks and integration

- **Motion:** The new thresholds live in `ui_motion.py` with `TOUCH_MS`, `HOLD_SECONDS`, `PRESS_OUT`, `SETTLE` and `FLICK`. Hold rendering continues to use the existing 4 px underline and elapsed-time confirm.
- **Files:** Coordinated on `current.files_drag_surface` as the retained grid child of a fixed clipped viewport. Preserve the Files track's grid geometry, clickable background, `files_tap()`, `files_turn(delta, swipe=True)` and enabled-only `files_arrows`. When combining the patches, take the Files layout and keep Touch's classifier, offset and snap handlers. A local composition passed all 11 replay cases on Files' layout and retained 101 LVGL objects through 50 page flips. [Merge check](check-files-merge.sh) · [Results](evidence/files-merge.log)
- **Pipeline:** The observer receives the calibrated position and kernel timestamp of each distinct ordered SYN_REPORT. A batch replay that reached LVGL in one app tick still flung to the intended page. SYN_DROPPED resets the active gesture and clears its visual offset. The ordered-reader test also passed taps during a background root build and across a navigation boundary, plus the first deliberate tap after wake. The KMS host replay uses native LVGL partial rendering, the production rotation and two-page writer, and an emulated DRM device. The pressed pixel appears on the presented page before release. Hardware latency remains a separate measurement.
- **Rotation:** The app calibrates evdev coordinates against 0–800 × 0–480 and LVGL then rotates both axes. In calibrated pixel space the mapping is `(799 − x, 479 − y)`. The injector applies the inverse pixel transform before emitting position events. The clean-boot log independently records the panel's configured axes and five contacts. EVIOCGABS supplies the live axis bounds and filtering metadata. The driver's configured report rate can sometimes appear in dmesg, but evdev's ABS queries do not encode scan frequency. [Kobra clean-boot log](../fx60-rga/results/clean-boot/printer/kernel-before.log#L216) · [FocalTech driver example](https://android.googlesource.com/kernel/msm.git/+/79abacc734a41f348fa9a45f69e02f4d660725b2/drivers/input/touchscreen/ft8716/focaltech_core.c)

## Reproduction

`bash check-host.sh` checks 1,320 modeled classifications and both native LVGL arms. It writes one CSV per arm and asserts down pixels, slide-off, hold timing, no scrolling clicks, page selection and final grid position. `bash check-motion.sh` also passed the existing wake, modal, press, hold, Files and progress regressions. After `bash panel.sh queue`, `bash panel.sh wait-run` stages the arms only after acquiring the lock. The hold runs `evdev_info.py`, two rounds of `rp.py lat` per arm, and the same replay in both arms before restoring and checking the deployed process.

## Owner-validate later

1. On Files, tap near two opposite panel corners and confirm highlight follows the actual finger. Hold one point steady for five seconds and draw one slow horizontal stroke. Those gestures let a read-only evdev capture quantify stationary noise, report rate and interval jitter.
2. Swipe slowly, flick both directions, pull past the first and last pages, and return a short drag to its starting tile. Check that the grid settles once and that scrolling opens no file.
3. For physical DOWN/UP latency, film a finger press and lift in high-speed video with the display visible. Measuring contact-to-report latency separately requires aligning the video and evdev clocks with a shared marker. The evdev replay and DRM probe measure injected event to scanned-out buffer changes.
