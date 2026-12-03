# Sprint stack conflicts

The base is the 18:47:32 KMS READY tree. Frozen rebase points are [L1 app](stack/L1-touchfeel/app/), [L3 app](stack/L3-idle/app/), [L4 app](stack/L4-files/app/), [L4b app](stack/L4b-files/app/) and [L8 pre-KMS app](stack/L8-pre-kms/app/). Each carries a checksum manifest. The working private candidate matches frozen L8. [L8 checksums](stack/L8-pre-kms/SHA256SUMS)

The working app, pinned inputs and application logs are under [sprint-stack](sprint-stack/). The final Idle export replayed over L2 with the same two context merges and reproduced L3 byte-for-byte. [Idle replay audit](sprint-stack/idle-final-audit/RESULT.txt)

## Current ordered stack on L4b

L4b replays Files-fast's refreshed export from L3. The only differences from L4 are Files' page commit, which uses the existing render request, and the thumbnail retry deadline for an already prepared RAM window. The Files-fast PARTIAL rerun recorded 40.95% fewer next-page instructions and 44.69% fewer previous-page instructions. The native Files, cache and syntax checks passed. [L4b checksums](stack/L4b-files/SHA256SUMS) · [L4 delta](sprint-stack/evidence/L4b-host/from-L4.diff) · [PARTIAL report](sprint-stack/evidence/L4b-host/files-fast-report.md)

| Track | File and hunk | Collision | Stack layer |
| --- | --- | --- | --- |
| Moonclient | `main.py` #2 and #3 | Files' one-line deletion shifts both locations. The export applies at zero fuzz. | L5 on L4b |
| Startup | `moon.py` #1, #4–6 | Startup's independent draft deferred ancillary reads in the old polling loop. The Startup owner supplied a combined export that uses Moonclient's projected bootstrap and defers websocket/catalog work until first present. The combined patch applies with `git apply`, including `startup.raw`. | L6 on L5 |
| Memory | `main.py` #2 and #3, `moon.py` #1 | Refreshed the context around Startup's earlier Moon constructor and post-present method. Heap trim still sets up before Moon worker creation and arms after `show_bright_frame()`. Metadata helper still sits above the Moon class. | L7 on L6 |
| Instant-nav | `main.py` #3 and #9, `kms_display.py` completion hunk | Instant-nav originally attached snapshots before Startup's deferred KMS setup. The owner bridge requires boot claim and a completed first present before idle snapshot attachment, and keeps Startup's first-frame mirror ahead of staged correction. The owner export applied cleanly. | L8 on L7 |
| Hotpath flag delta | `main.py` #6 and #8 | Refreshed context at Startup's early Moon constructor and Instant-nav's idle capture. The flag gates Hotpath GC and cache tuning while idle snapshot capture stays outside it. Hotpath's original L2 export stays pinned. | L8 on Instant-nav |
| Bootscreen | `main.py` #1, #4, #6–8 | The prior export overlaps Instant-nav's first-frame and view activation path. Owner has the L8 snapshot for re-export. | After L8 |

[Startup verification](sprint-stack/evidence/L4b-host/L8-startup.log) · [Moonclient verification](sprint-stack/evidence/L4b-host/final-instant-moonclient.log) · [Memory application log](sprint-stack/evidence/memory.ordered.log) · [Native L8 default tuning](sprint-stack/evidence/L4b-host/L8-hotpath-default.log) · [Native L8 opt-in tuning](sprint-stack/evidence/L4b-host/L8-hotpath-opt-in.log)

KMS-tune and Idle's compatibility delta applied cleanly in that order on frozen L8. The owner KMS tests passed all ten page-ownership and first-flip cases on the combined tree. This is arm C in the combined hold. Print-live's dynamic nice patch applied cleanly on a separate copy of that tree. Its host policy checks passed the active and stale state gates, task identity, kill switch and rolling cap, with a maximum of 1.860 seconds of boost per 10 seconds in continuous simulated activity. [KMS and Idle manifest](sprint-stack/L8-kms-idle/SHA256SUMS) · [Dynamic nice manifest](sprint-stack/L8-kms-idle-nice/SHA256SUMS)

The final panel retry candidate adds Startup's NOFLASH and Files-fast's MEMGATE deltas. Each order applied cleanly and produced byte-identical files. The runner waits for connected Home on scanout. MEMGATE keeps visible Files decoding on the shared serial worker and separately bounds speculative work under memory pressure. [Final C manifest](sprint-stack/L8-kms-idle-noflash-memgate/SHA256SUMS)

## Earlier dry runs on L4

The Files-fast owner rebased its final export on L3 and resolved the catalog wake notification and decoder executor overlaps. The export applied at zero fuzz. Native Files replay, cache checks and syntax passed. [Application log](sprint-stack/evidence/files-fast.L4.apply.log) · [Files replay](sprint-stack/evidence/L4-host/files.log) · [Cache check](sprint-stack/evidence/L4-host/cache.log)

The dry runs below used the exports from before the L4 rebase. Memory, Moonclient, Instant-nav and Startup are rebasing onto frozen L4 in parallel. Their rebased exports will be stacked in that order, followed by Bootscreen and the later KMS tune layer. Further intersections may surface once the preceding layers land.

| Track | File and hunk | Collision | Stack layer |
| --- | --- | --- | --- |
| Memory | `main.py` #1, #2 | Heap trim import and setup overlap Files revision imports and the Idle/Files constructor. | L5 on L4 |
| Memory | `moon.py` #1, #2 | Pruning and cache key changes overlap the Files catalog and size-aware PNG revision keys. | L5 on L4 |
| Memory | `thumb_cache.py` #1, #2, #3, #5, #6, #7 | Cache trimming and held image descriptors overlap the Idle notification callback and Files' shared executor and decoded window. | L5 on L4 |
| Moonclient | `moon.py` #3, #5, #6, #7, #8, #9, #12 | Websocket workers and catalog reconciliation overlap Idle wake notifications and Files' incremental catalog and metadata paths. Files-fast published a bridge for this intersection. | L6, dry-run on L4 |
| Instant-nav | `main.py` #1, #2, #6, #12, #14, #15 | Snapshot imports and rail navigation overlap Files' revised Files-open path. The input/DRM loop overlaps Idle scheduling and Hotpath maintenance. | L7, dry-run on L4 |
| Startup | `main.py` #1, #2, #7, #8, #10, #13 and `moon.py` #2, #3, #5, #6 | Boot profiling and queued input priority overlap the new Files imports, constructor, metadata, pruning and hidden-view schedule. Early status startup overlaps the Idle notifier. | L8a, dry-run on L4 |
| Bootscreen | `main.py` #1, #2, #3, #4, #8, #9 | The current export uses Startup's boot-helper and view activation interfaces. Check the handoff again on L8a. | L8b, dry-run on L4 |

[Memory log](sprint-stack/evidence/memory.after-files.log) · [Moonclient log](sprint-stack/evidence/moonclient.after-files.log) · [Instant-nav log](sprint-stack/evidence/instant-nav.after-files.log) · [Startup log](sprint-stack/evidence/startup.after-files.log) · [Bootscreen log](sprint-stack/evidence/bootscreen.after-files.log)

## Earlier exports after L3

- Hotpath's refreshed L1-based patch applied at zero fuzz. Idle's refreshed patch needed two context merges on top of Hotpath. In `main.py` hunk #1, the imports preserve Hotpath's GC helpers and apply Idle's change from select to its wake-aware selector. In hunk #12, the Hotpath idle-GC call stays beside hidden refresh, inside Idle's tighter dim and pending-wake guard. These were the only manual combinations. [Layer hashes](sprint-stack/LAYERS)
- Files-fast's newest export reconciles the earlier Pipeline module-name collision and accepts L1's gesture code. It still rejects on L3 in `main.py` hunks #1, #3, #4 and #9, `moon.py` hunk #9, and `thumb_cache.py` hunks #3 and #4. The main conflicts cover imports, prebuild order, the Files timer and tick scheduling. The semantic blockers are publishing catalog changes through Idle's wake pipe and sharing the decoder executor while preserving Idle's wait/backoff and worker completion callback. [Files-fast log](sprint-stack/evidence/files-fast.after-idle.log)
- Memory's newest export rejects in `main.py` hunk #2, `moon.py` hunk #1, and `thumb_cache.py` hunks #2, #3 and #5. Constructor and metadata cache changes overlap Idle, and its cache residency change overlaps Idle's worker backoff and publish path. [Memory log](sprint-stack/evidence/memory.after-idle.log)
- Moonclient applies cleanly through L2, including `moonwire.py`. It rejects `moon.py` hunks #3, #5, #6, #8, #9 and #12 after Idle in worker initialization, status and catalog publication, and command completion. Preserve the wake pipe notifications for snapshots from both polling and the websocket. [Moonclient log](sprint-stack/evidence/moonclient.after-idle.log)
- Instant-nav's refreshed L1 patch applies cleanly to L1. It rejects `main.py` hunks #1, #12, #14 and #15 on L3. Snapshot capture and Instant-nav's input/DRM wait loop overlap Idle's scheduling and Hotpath's maintenance call. [Instant-nav log](sprint-stack/evidence/instant-nav.after-idle.log)
- Startup's newest shell hunks apply on L3. It rejects `main.py` hunks #1, #2, #7, #8 and #10 and `moon.py` hunks #3, #5 and #6 where boot profiling and early status startup overlap Idle's notifier, timers and Moon constructor. [Startup log](sprint-stack/evidence/startup.after-idle.log)
- Bootscreen's KMS export applies to 18:47. After L3, `main.py` hunks #1 and #2 still reject on imports and initialization. The later Bootscreen layer must use the Startup owner's resulting handoff. [Bootscreen log](sprint-stack/evidence/bootscreen.after-idle.log)

## Initial dry-run conflicts

| Track | File and hunk | Collision | Stack layer |
| --- | --- | --- | --- |
| Hotpath | `main.py` #11 | Hold ownership and timing changed in Touch-feel. Both patches replace the same motion start call. | L2 on L1 |
| Hotpath | `main.py` #15 | The constructor's post-rotation input and GC boundary now includes Pipeline display creation and pacing. | L2 on L1 |
| Idle | `main.py` #1, #2 | The imports now include signal handling, Pipeline and the L1 gesture module. The old context assumes the earlier fbdev constructor. | L3, rebase on 18:47 |
| Idle | `main.py` #4, #8, #9 | L1 changes contact setup and release. Pipeline already owns pending wake and presents before brightening. Idle inserts wake scheduling at these points. | L3, merge with L1 and Pipeline |
| Idle | `main.py` #12, #15 | The tick now retries KMS while idle. The run loop already services DRM, flip deadlines, SIGTERM and queued input. Idle replaces both scheduling paths. | L3, rebase on 18:47 |
| Files-fast | `main.py` #1, #2 | Files imports and its visibility helper are anchored around the old thumbnail drawing body. Pipeline replaced that body with an asynchronous size cache. | L4, rebase on 18:47 |
| Files-fast | `main.py` #5, #11 | The new grid coordinates overlap L1 contact bounds. The page and grid replacement also overlaps retained card updates and L1 swipe feedback. | L4, merge with L1 |
| Files-fast | `moon.py` #2 | Both versions change Moonraker thumbnail source ranking and size rules. Pipeline exposes `thumbnail_variants`. | L4, rebase on 18:47 |
| Files-fast | `thumb_cache.py` #1, whole new file | Name collision with Pipeline's app-wide thumbnail cache. Files pages and existing `thumb_box` callers need both contracts. | L4, rebase on 18:47 |
| Memory | `kobra-ui.sh` #1 | The patch changes the old literal nice command. The supervisor now uses `UI_NICE=10` and calls KMS recovery. The app sets its own OOM adjustment. | L5, rebase on 18:47 |
| Memory | `main.py` #1, #2 | The heap-trim import and startup hook use old imports and constructor exit. Pipeline adds an initial present at the latter boundary. | L5, rebase on 18:47 |
| Instant-nav | `main.py` #4 | Applies to 18:47 alone. The transition cancel hook at contact-down overlaps L1 gesture initialization. | L7, rebase on L1 |
| Startup | `app.sh` #2, `kobra-ui.sh` #1–2 | Both change process shutdown and startup. Pipeline introduced graceful TERM, forced exit fallback, console restore and a single nice constant. Startup also adds WLAN and the player handoff. | L8a, rebase on 18:47 |
| Startup | `main.py` #1, #2 | Startup import profiling overlaps the KMS and L1 imports. | L8a, rebase on 18:47 |
| Startup | `main.py` #5–7, #11, #16 | Thumbnail profiling assumes synchronous image scaling. Initialization and entry-point hooks overlap Pipeline's first present, SIGTERM handler and OOM adjustment. | L8a, rebase on 18:47 |
| Bootscreen | `main.py` #1, #2 | Handoff imports and constructor flags use pre-KMS context. The boot player must hand off before the first KMS presentation. The alternate Startup patch depends on Startup's resulting handoff interface. | L8b, after Startup |

The initial Moonclient patch applied to both 18:47 and L1. The current L3 results above account for Idle's additional status notifications.

## Post-scaler layers

| Track | File and hunk | Collision and disposition | Stack layer |
| --- | --- | --- | --- |
| Idle VIEWDEADLINE | `main.py` #2, `next_update` | NICE-REBASE moved the trailing temperature-target deadline loop. Reanchored the owner insertion above the following Filament deadline block. Both deadline calculations are preserved. [Context replay](sprint-stack/evidence/L8-post-scaler/viewdeadline-context.diff) | After K3PID and NICE-REBASE |
| Instant-nav FRESH/HERO/CAPTURE | `main.py` #6, release timestamp | NICE-REBASE adds `ui_priority.extend()` in the same context. Returned to Instant-nav to preserve both operations. | After VIEWDEADLINE and MMU |
| Instant-nav FRESH/HERO/CAPTURE | `main.py` #16, idle work deadline | VIEWDEADLINE adds the retained-view wake deadline here while NICE-REBASE moves the temperature-target loop. Returned to Instant-nav to preserve both wake conditions. | After VIEWDEADLINE and MMU |
| NICE-REBASE | `kobra-ui.sh` #2, Python launch | SCALER2 adds a launcher-scoped vendor library path. Kept that environment assignment and applied NICE's removal of `KOBRA_RESTORE_NICE`. [Context replay](sprint-stack/evidence/L8-post-scaler/nice-scaler2-context.diff) | After SCALER2 and K3PID |

Instant-nav's refreshed export resolves both returned conflicts and replays at zero fuzz after MMU on both the scaler and SCALER2 stacks. The Bootscreen rebase then applies cleanly and preserves the first-frame priority calls and the NOFLASH grace period.


## r5 and round 2 review

| Track | File and hunk | Collision and disposition | Stack layer |
| --- | --- | --- | --- |
| Design r5.1 | `main.py` Controls and shared views, `moon.py` versions | Prototype layout hunks overlap the retained views and managed callbacks. Hand-ported the shared design intent, retained `move_command()` and `hard_exit()`, and integrated all version fields together. Confirmed the ready-view motion callbacks reject printing, paused and busy states. | L12 after FLASHGATE |
| Files retry review | `thumb_cache.py`, `request`, `set_lean` and worker retry | Worker completion could overwrite the deadline published for a newer window. Request replacement, LEAN invalidation and conditional worker publication now share one narrow lock. The draft PRINTMODE peak-memory worker hunks still apply without fuzz. | After memory budget |
| FX60 and PRINTMODE | `instant_nav.py` effect admission | The provisional PRINTMODE hunk from the earlier FX export expects the previous clock context. Sent the new FX export and stack hashes to the owner for re-export. | PRINTMODE after FX60 and Memory |

| FX-CACHE-KEY | moon.py subscription table, hunk 1 | UX1 adds PAUSE_STATS and Filament reason_for_pause in the same context. The owner re-exported the shared Home/Files projection on UX1 and verified the paused fields. | L17.2 after UX1 and Adaptive RICH r2 |

### Final Touch Feel after K3PID

The post-K3PID replay includes only the final report-driven press and hold cancellation. Hotpath's native Stop bar retains its existing draw and completion callbacks. Design's spool visual cleanup remains in the release handler, and the early-release hint stays on the native release event. The one-shot raw-motion cancellation enters below the existing priority and contact handling. Both exact layer deltas are limited to main.py.
