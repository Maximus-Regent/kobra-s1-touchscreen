# Pinned versions and touchscreen changelog

Update a pin only with an explicit reason and a verified digest. The published [`READY`](../../integ/READY) identifies the 18:47:32 EST KMS build from December 2, 2026. The frozen r5 source prefix extends through L12, with r5.1, FLASHGATE and the production tint worker. The final art and matching boot packs, packaged release, cold boot and full-stack panel and design checks still require release evidence. Use the finalized package manifest as the release identity. [Integration changelog](../../integ/CHANGELOG.md) · [Integration report](../../integ/REPORT.md) · [Lead decisions](../../lead/STATE.md)

## Firmware pins

| Artifact | Version | SHA-256 | Stored at |
| --- | --- | --- | --- |
| Anycubic stock firmware | **2.7.2.7** | — (installed version read by the Rinkhals installer and stored in `/useremain/dev/version`) | Printer |
| Rinkhals KS1 installer | `20261123_01_test` | `e33cbe50db03d3ee9856ca4cb3051aaf6fd6af06f8740b29496a9cf3d232af1e` | `firmware/rinkhals-20261123_01_test/installer-ks1.swu` |
| Rinkhals KS1 update | `20261123_01_test` | `0bac5accdb57f82eb52f04853e4bf17940dac7a36230aacba7456cee052a8198` | `firmware/rinkhals-20261123_01_test/update-ks1.swu` |

This Rinkhals pin includes the KS1 warm-reboot fix from `20261118_02_test` and later Moonraker and ACE fixes. [Original firmware pins](../../../project/VERSIONS.md)

## Published base

The combined [integration `PATCH.diff`](../../integ/PATCH.diff) is the replayable export on `project/app`. Its SHA-256 is `5dd50718e529c7dfe695b84a73dcd5c70257c2b680b0fb0d1caee7e87269c099`. The published [source manifest](../../integ/SHA256SUMS) hashes to `606c52edb30b8eb9b4b1fc23d06e6d767e517a1de7aa45da6f7bcc579438d9f7` and pins `main.py` to `e88c9a5687bf4d1ab43f9f9de9ee7e306cc6c542276d6205075e83eebffa5538`. It passed 65 functional panel assertions with fake Moonraker. These upstream exports identify the base inputs. Replay the combined integration patch to reproduce the merge.

| Base change | Owner patch | Patch SHA-256 |
| --- | --- | --- |
| Render retains rail roots, regions, callbacks and the six Files tiles. | [Render `PATCH.diff`](../../perf/render/PATCH.diff) | `da8942aa262add54a889eb30490cf1a9c0a6ef26f2238649b584f31c30da9e28` |
| Motion gives buttons immediate feedback and a common hold model. Modal scrims block touches and freeze the backdrop. | [Motion `PATCH.diff`](../../perf/motion/PATCH.diff) | `d5e7140298e9cf8747e7c86334cfa912f0675c5776fcce8b704ffb72200a0f99` |
| Pipeline was brought in first for ordered evdev, then for KMS, rotated fbdev recovery, thumbnail decode and turntable support. | [Pipeline `PATCH.diff`](../../perf/pipeline/PATCH.diff) | `4dff83f7b8e0a9efbd0c4a42ac213d0ac3a8562ca526d42a07174ed3af807f4c` |
| Bench exposes the opt-in, bounded perf hook. | [Bench `PATCH.diff`](../../perf/bench/PATCH.diff) | `aa00c891f13ce50767ecbd3a4bb90437b7e375406e2044f4a4030798b5e361a9` |

The combined export also includes the Tune preset outline fix and stock-first packaging via the optional app-local LVGL directory. The later explicit opt-in loader is listed below. [Base merge record](../../integ/CHANGELOG.md)

## L1 through L8

Patch SHA-256s below come from the [frozen L8 layer list](../../integ/stack/L8-pre-kms/LAYERS). L4b replaced the interim L4 Files patch. The layer list and [conflict notes](../../integ/CONFLICTS.md) record the integration context merges.

| Layer | Change | Pinned patch | Patch SHA-256 |
| --- | --- | --- | --- |
| L1 | Touch-feel preserves immediate feedback, cancels slide-off actions and supports short Files flings. | [Touch-feel `PATCH-INTEG.diff`](../../integ/sprint-stack/inputs/touch-feel.diff) | `9c0b17a6533408862dd279493a90fb36642ce4458b2cdfff5c768ca8183c687d` |
| L2 | Hotpath puts the Stop hold sweep in a narrow native redraw. GC and cache tuning become opt-in at L8. | [Hotpath `PATCH-INTEG.diff`](../../integ/sprint-stack/refreshed/hotpath.diff) | `fd15fec7c837a27dd909a73fd0ff1b86342a7a125f0f67bdbd01a9625b6a4654` |
| L3 | Idle uses wake notifications and deadlines to cut steady polling and freezes dimmed labels until wake. | [Idle `PATCH-INTEG.diff`](../../integ/sprint-stack/refreshed/idle.diff) | `41e2378396045f72ef06143fd150244515550ded830f2b63fe88133dc5cb15a2` |
| L4 | First Files-fast integration. Superseded by L4b. | [L4 owner export](../../integ/sprint-stack/refreshed/files-fast.L4.diff) | `9004342aaa237682dcd288c9f934b204b0830c3169d9f13f505cd3df2b0927a6` |
| L4b | Files-fast retains six tiles and improves catalog reconciliation, page publication and the size-aware thumbnail cache. | [Refreshed Files-fast `PATCH-INTEG.diff`](../../integ/sprint-stack/refreshed/files-fast.L4b.diff) | `625336e51645c32dd5865ca8045f409add974b256aa58eddec1df8b8e760a7ef` |
| L5 | Moonclient replaces periodic status queries with WebSocket subscriptions, keepalive and targeted refresh. | [Moonclient `PATCH-INTEG.diff`](../../integ/sprint-stack/refreshed/moonclient.L4b-probe.diff) | `364147df40e9c3319360dc3ebd97264ff245fad43379fd464f97166ae9165d88` |
| L6 | Startup gates ancillary I/O on first present and adds the bounded Home bootstrap, WLAN gate and startup profiling. | [`startup.after-moonclient.diff`](../../integ/sprint-stack/refreshed/startup.after-moonclient.diff) | `2afa79cacae3824543b8d5c5ab80d22e8b311d63bec1543a3ae783ccd0e83c2c` |
| L7 | Memory bounds metadata and thumbnails, frees cold roots, schedules heap trim and sets the UI OOM adjustment. | [`memory.L5.diff`](../../integ/sprint-stack/refreshed/memory.L5.diff) | `440db942c0c75bf28b62b19e83a4539b0960c17a059aa18670e0bd370e347373` |
| L8 | Instant-nav attaches rail snapshots after boot claim and first confirmed presentation. | [`instant-nav.final.diff`](../../integ/sprint-stack/refreshed/instant-nav.final.diff) | `41c3694d96a59b56f6acdef3737e83a828a0be0b8ecff4fe2027c09b962d4783` |
| L8 follow-up | Keeps Hotpath GC and cache experiments off by default. | [`PATCH-FLAG-DELTA.diff`](../../perf/hotpath/PATCH-FLAG-DELTA.diff) | `af06e65586e3899d20e9478422d1b2d68cd99958c3b9c730285faf867c551d88` |

## L8 to the r5 port

Apply order follows the [integration report](../../integ/REPORT.md) and [context merge record](../../integ/CONFLICTS.md). Hashes identify the linked inputs. The frozen prefix manifest records the result after context adjustments.

| Layer | Change | Patch | Patch SHA-256 |
| --- | --- | --- | --- |
| KMS-tune | Pipelines a third page when available. Adds default-off tunables with restoration. | [`PATCH-INTEG.diff`](../../perf/kms-tune/PATCH-INTEG.diff) | `51a560735089888c2ccd7c7187d0503d27050be1dfd26e3bcc27d5394407ba7e` |
| Idle compatibility | Stores the next update deadline independently of the `tick()` return value. | [`PATCH-COMPAT-DELTA.diff`](../../perf/idle/PATCH-COMPAT-DELTA.diff) | `ce5e1be0ec71cdbcf6cc0355cd3ac337c5b064d1781ca615f59f7252c8d8d131` |
| NOFLASH | Shows warm Home with placeholders on startup and gives the connection a grace period before Offline. | [`PATCH-NOFLASH-DELTA.diff`](../../perf/startup/PATCH-NOFLASH-DELTA.diff) | `1035e18f63d42a5c4f3a2c53f2766cb3d14fc789dee18245ddca1c3681e75d21` |
| MEMGATE | Keeps the visible Files page eligible while shedding speculative work under pressure. | [`PATCH-MEMGATE-DELTA.diff`](../../perf/files-fast/PATCH-MEMGATE-DELTA.diff) | `4172fcffa5703ababab7fe3c35ae7b5684471ce3e55498212332750ca1fcdc86` |
| SCALER | Contains native loader failures per tile and adds area scaling fallback. | [`PATCH-SCALER-DELTA.diff`](../../perf/files-fast/PATCH-SCALER-DELTA.diff) | `5fe0fb0d8929d2b241e68ca6fe27dba64a0945eabb59f7e4885ee094508fd820` |
| SCALER2 | Appends the vendor library path for the Python child. Hidden Files uses cached tiles. | [`PATCH-SCALER2-DELTA.diff`](../../perf/files-fast/PATCH-SCALER2-DELTA.diff) | `dd9e94c32bfa29294bf8641165a9f5ece7d4f8f8a04e270917f5f73dccf1db21` |
| K3PID | Rechecks the stock process identity before the watchdog pauses it. | [`K3PID-DELTA.diff`](../../perf/K3PID-DELTA.diff) | `89fc1562e427fab90e749b3b3415b1074e5a65d1362f73c425a08af86664a931` |
| NICE-REBASE | Uses nice 0 only for known idle and +10 for active or unknown. Covers owned native UI threads and leaves the interaction boost opt-in. | [`PATCH-NICE-REBASE.diff`](../../perf/print-live/PATCH-NICE-REBASE.diff) | `dc092d1de8b7e7309e4415e43b066850699386255cf068a7b1cf509b8107d566` |
| VIEWDEADLINE | Lets the active retained view advertise its next wake, including Home hero animation. | [`PATCH-VIEWDEADLINE-DELTA.diff`](../../perf/idle/PATCH-VIEWDEADLINE-DELTA.diff) | `1e9ca88e646d1e76c5b93ce3d7d893db349e2050731af8012a8c0e585a3212a5` |
| MMU | Keeps filament and gate information available while Home is hidden. | [`PATCH-MMU-DELTA.diff`](../../perf/moonclient/PATCH-MMU-DELTA.diff) | `2517704df734e217b53ee98b5ba39a3f5a290c38e4ffe131326d594146fc7ff4` |
| Instant-nav FRESH, HERO and CAPTURE | Rejects stale snapshots. Gates capture and hidden refresh on touch, paint and composite activity. | [`PATCH-FRESH-HERO-CAPTURE-INTEG.diff`](../../perf/instant-nav/PATCH-FRESH-HERO-CAPTURE-INTEG.diff) | `29f542c9122fcc558e69ab6db46d1210a29b4a1551504e1483d09ee2551e8c0b` |
| Bootscreen | Native cold Wi-Fi wait player and verified frame handoff. Preserves NOFLASH and first-frame priority setup. | [`PATCH-INTEG-REBASE.diff`](../../perf/bootscreen/PATCH-INTEG-REBASE.diff) | `d5c869e4116a210027db064af8b612129bfd6cee86e91b9c9462bc4eb3fd893f` |

The [SCALER2 panel payload](../../integ/evidence/panel-l8-scaler2-final/payload.sha256) was `1ab25a867917dbbd1db03763530e849ce011cc9c4407064de4a7c42c13fc9c07` and passed 65/65. The later [SCALER2-through-Bootscreen manifest](../../integ/sprint-stack/L8-scaler2-final-boot/SHA256SUMS) has SHA-256 `a70f3abaf6634a2221dc5e4e4edf60eb7b66fdc4c8ada88b9982d43ad11cd220`.

## Frozen r5 layers

| Layer | Change | SHA-256 and artifact |
| --- | --- | --- |
| L9 Design r5 port | Retained r5 surfaces, managed modals, six Files tiles and a stable printer-only Home hero with tint, freshness and boot hooks. | The [L9 manifest](../../integ/stack/L9-design-r5-port/SHA256SUMS) hashes to `e6657b401969ba53631feac367053b312e1dfc73ed990652cc8e734a54b147f5`. It pins `main.py` to `3e75ff1d81d2f1e68e80250a5edc6131d0e7a97b70d31fc54965e27849f156cc`. |
| L10 Filament r5 | Retains the ACE composite with individual spool tint and selection. | `331d96a119307e590d5568a30eae790588c311c853e2d968efd333f37272b667` for [`FILAMENT-R5.diff`](../../design3d/integ3d/fil/FILAMENT-R5.diff). The [L10 manifest](../../integ/stack/L10-filament-r5/SHA256SUMS) hashes to `4f802f1b97fa5b9111725e395b329ba7ead895076ac49fe5e807415686ac69b4`. |
| L11 waiting | Shares the native hero placement, artwork and status layout across boot, Startup and Offline. | `68e5433202aefcdcba07b76ab918ee3dd01361325228cc017e0c5c7c554e928d` for [`PATCH-R5-WAITING.diff`](../../perf/bootscreen/PATCH-R5-WAITING.diff). The [L11 manifest](../../integ/stack/L11-r5-waiting/SHA256SUMS) hashes to `86a175e08a7589065892b2789ad73151335bbc4bb3a5598f1aae580fa739add5` and pins `main.py` to `7ab5881419fbf893e09d8256bca51a7aa00e2de996ab6a4997e7ffa767410604`. |
| Filament LED | Updates the ring and bay LED together and blocks capture during a pending composite. | `9194fb35665ba2d83bf9e1a8efd1024feb542396defcda4d0d4f80cbd8c7048b` for [`FILAMENT-LED-DELTA.diff`](../../design3d/integ3d/fil/FILAMENT-LED-DELTA.diff). The r5 port carries this behavior. |
| L12 r5.1 | Finishes the r5 follow-up on typography, controls and retained settings and Start regions. | `c4c8b10962db51c0c72d6f527240427dc6a04a65b155fd17e8f91e2e7bd05b3d` for [`PATCH-R5.1-DELTA.diff`](../../design/PATCH-R5.1-DELTA.diff). The [L12 manifest](../../integ/stack/L12-r5-shared/SHA256SUMS) hashes to `b8f2fa04e8bf123ce9b8096f3a230df11bf38303d9a42caeeccbc41fd4c8ca65` and pins `main.py` to `f47f025c782710515fccbd22d00bd1bb061891e168d292eefcc31cedf013bdc6`. |
| L12 FLASHGATE | Allows existing flash tile hits to publish while a PNG job is pending. Gates new decode separately. | `5df79722777afffd9f2798f04f428f75bc2195f185f35f97de06a099b10d3d74` for [`PATCH-FLASHGATE-DELTA.diff`](../../perf/files-fast/PATCH-FLASHGATE-DELTA.diff). The integration report records identical replay after the visual layers. |
| L12 native tint worker | Replaces background Python tint generation with a bounded ARM executable. Retains live tint while cached frames build. | `440bfecdb7d504eb405bbc9a0a8cff9f6057d39eb35640eaf4c2bdd215dc8086` for `hero_tint_worker`, pinned in L12 and in the [owner manifest](../../design3d/integ3d/home/SHA256SUMS). Use the release manifest for the matching final art. |

## Release additions awaiting the complete release manifest

| Layer | Release behavior and available artifact |
| --- | --- |
| FX60 | Primed native NEON slide/fade, dropped-slot recovery, consumed transition contacts, and `KOBRA_FADE=cut`. The L11 export's [`PATCH-INTEG.diff`](../../perf/fx60-rga/.build/shipping-l11-export/PATCH-INTEG.diff) is `10ce0355a37a9c91dad4cff0498362cdd5bd6c1480450698cbac59379b18f062`, [`PATCH-INTEG-DELTA.diff`](../../perf/fx60-rga/.build/shipping-l11-export/PATCH-INTEG-DELTA.diff) is `72dba7abe3eed366d9e33a0c0e59f23d4bd613a9dab662edaad27a88c1fdefc0`, and [`PATCH-INTEG-FIXES-DELTA.diff`](../../perf/fx60-rga/.build/shipping-l11-export/PATCH-INTEG-FIXES-DELTA.diff) is `302abdda97725d28389b06d919cf0b7241d0893480e417fef086cd4f50ec5ee1`. Final-stack panel verification of the pre-submission watchdog remains open. [FX60 report](../../perf/fx60-rga/REPORT.md) |
| Memory budget | Sheds unbound previews and neighbor tiles, caps snapshots under pressure, and shrinks ACE backing pixels. The host L11+FX export [`PATCH-BUDGET-L11-FX.diff`](../../perf/memory/PATCH-BUDGET-L11-FX.diff) hashes to `a60226c3bbff144b5400e0c90e3b3eb8428d355b80c5a23515e6fd6ece4c6302`. [Budget and replay](../../perf/memory/BUDGET.md) |
| PRINTMODE | Adds rich idle and lean print policy over NICE. Rich runs at nice 0 after 10 s confirmed idle. Lean protects the print at +10, cuts motion and sheds caches. The reviewed draft of [`PATCH-PRINTMODE-PROVISIONAL.diff`](../../perf/print-live/PATCH-PRINTMODE-PROVISIONAL.diff) hashes to `ff790e5c1a51c954cfddc989d5b3a176ffd62d5a9b2a62186f6d0dd0c007b5aa`. The planned final export is `PATCH-PRINTMODE.diff` after FX60. Use the release manifest for its digest. |
| Live Print optimization | Batches in-place live label and progress updates. The track's [`PATCH-INTEG.diff`](../../perf/print-live/PATCH-INTEG.diff) hashes to `7a2ed60fb25bd62639a0cbe9fce1e8d2208c944f025b417ef130bc978d1406f0`. Confirm the final port in the release manifest. |
| Explicit tuned LVGL loader | Stock default, opt-in via `KOBRA_LVGL_TUNED=1` with verified ELF, and stock retry after a tuned crash. The owner [`PATCH-INTEG.diff`](../../perf/lvglbuild/PATCH-INTEG.diff) hashes to `092c992c85294afdacb7b1c430f7abf279a015a2d27977b4b939fe69ff9aced3`. The optional ELF is `a8d1362bbe58c114bb74b4aba86cc080c2eebb6dd79ca71ad43b1ef649ac60ed`. Confirm the loader in the release manifest. [LVGL verification](../../perf/lvglbuild/REPORT.md) |

The final build needs matching Home, ACE and boot asset packs. Keep the release archive and its SHA-256 with the deployed version and verified backup. See the [deployment README](../../deploy/README.md) for the package and rollback procedures.
