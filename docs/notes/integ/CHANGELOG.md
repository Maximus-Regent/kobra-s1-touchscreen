# Integration changelog

1. **Render.** Applied the published patch at zero fuzz to a fresh copy of `project/app`. Retained root, region, metadata and callback behavior came from the reviewed source. Idle prebuild now waits until the first browse view has had two seconds to settle, in addition to waiting for idle input.
2. **Motion.** Ported its press and hold handlers onto `widget_event()` and kept deletions in `delete_widgets()`. Motion's contact timer drives Render's `render_pending` after release and resumes metadata work. Dialogs and error cards freeze the retained screen underneath. Tune and slot picker continue refreshing their controls. Files swipes paint the arrow acknowledgement and update the existing six tiles in their persistent grid. The live bar retains its marker and takes the 3-pixel threshold and fixed caps from Motion. Surfaces commit instantly. The hero and Files can use the reserved settle and flick tokens.
3. **LVGL build.** Added optional app-local loading of `artifacts/tuned/lvgl`. The binary stays in the LVGL build artifacts until explicitly staged under the app. A missing or unloadable package uses stock LVGL. `KOBRA_LVGL_STOCK=1` forces stock.
4. **Bench.** Added the opt-in `KOBRA_PERF=1` entry-point hook and `perfmon.py`. The integrated display events use `widget_event()`. The existing two-argument installer still works for the standalone bench launcher.
5. **Pipeline input only.** The first panel run exposed a missing touch while the retained roots were warming. The lead authorized pulling in `queued_pointer.py` before the rest of Pipeline. The app now waits on the input fd, and the reader yields after each complete contact so a pending view loads before the next contact dispatches. The queued reader owns wake suppression. The app still performs one idle prebuild per tick after two seconds on the first browse screen and two seconds since the last touch.
6. **Tune outline.** Expanded the retained preset regions by three pixels on each edge so LVGL can paint the selected outline. The buttons keep their original positions and hit areas.
7. **Pipeline display, recovery and thumbnails.** Added atomic KMS, fused fbdev fallback, the public scanout API, the console restore helper, bounded libpng thumbnails and turntable modules. The run loop services input and DRM with one select call, then checks both LVGL and flip deadlines. Motion and LVGL share the 13 ms refresh period. The supervisor keeps `UI_NICE=10`. The KMS panel pass verified both candidate framebuffer IDs and restored the deployed app.

The current baseline exposes `thumb_box(..., small=False, bg=...)`. Retained previews use the same display-size decoder, which waits during a contact or modal.


## Private r5 layers

- L9 ports the r5 shared visual system and retained printer-only hero to the post-SCALER2 performance stack. L10 applies the Filament r5 restyle and preserves the paired selection ring and bay LED. L11 applies Waiting and stages its matching player and assets in the subsequent L12 freeze.
- L12 includes Files FLASHGATE, the handwritten r5.1 changes, shared temperature positions and pressed spool assets. Controls motion callbacks keep the existing queue guard. About uses reported version fields and disabled jog taps give the local Home all hint.
- L13 adds the round 2 review corrections for snapshot stamps, deferred render recovery, native tint permissions and cancellation cooldown, the Offline warning, and required waiting artwork. The Files deadline race patch follows the memory budget and preserves the immediate retry after page or mode changes.

- L14 applies the FX60 release and includes the verified NEON engine. L15 adds the Memory budget and Files retry-race fix. L16 applies PRINTMODE. L17 applies Adaptive RICH and its native tint executable after PRINTMODE. L17.1 adds the successful exclusive-grab readiness record.

## L17.2 private freeze

- UX1 adds the owner walk fixes and keeps paused-runout load and unload behind the production command guard. The new fake-Moonraker regression checks the printing refusal and the slot and pause-reason constraints.
- Adaptive RICH r2 uses an event-driven cache fill plan, keeps the watchdog independent of screen updates, and yields growth after touch.
- FX shares the Home and Files tool-map subscription projection. UX1's paused-runout fields remain available. Both changes replayed at zero fuzz.

## Touch-feel final reconciliation

The final export from the 18:47 base differs from L1 only in main.py. It releases the current press and cancels an armed hold on the first report past drag slop. Native release, loss, reset and delete cleanup remain active. The [post-K3PID delta](PATCH-TOUCHFEEL-FINAL-DELTA.diff) sits immediately after K3PID. The [L17.2 replay](PATCH-TOUCHFEEL-L17.2-DELTA.diff) preserves the shared pressed-spool assets, short-release hint and current priority callbacks.

## L17.3 memory validation candidate

L17.3 applies the adaptive r3 release at zero fuzz to the frozen L17.2 bytes. Per-buffer mappings release cache pages immediately when an owner sheds them. This validation candidate isolates the memory change. The touch-feel reconciliation has its own frozen stack entry.

## L17.4 private freeze

L17.4 combines L17.3, the approved final touch-feel delta and the warm-cut tab-switch patch. The tab-switch patch keeps a cached cut only when the destination state, rail style and recovery guards allow it. Otherwise the retained view draws normally. Both patches replayed at zero fuzz. [Verified manifest](stack/L17.4/SHA256SUMS).

## L17.5 private freeze

HOME-SLIDE and Memory r4 both apply at zero fuzz on L17.4. Both slide directions now use eight vblanks through the shared transition duration table. Fade retains its 17-frame plan. Memory r4 reserves headroom before admitting Files work and ships the updated ARM tint worker. The combined archive assigns mode 0755 to that worker and runs the two LEAN mapping probes from the runner's monotonic clock. [Verified manifest](stack/L17.5/SHA256SUMS)

## L17.6 private freeze

RENDER-THEN-SLIDE applies at zero fuzz to L17.5. A rail tap can project current telemetry and repair a writable retained destination before presenting it. The preparation is bounded to 25 ms, and a failed or unsafe repair falls back to a live cut. Slides use seven vblank slots and leave a slot for preparation. [Verified manifest](stack/L17.6/SHA256SUMS)

## L17.7 private freeze

Dirty Repair r2 tracks old and new widget bounds and repairs only damaged slide destinations. It keeps the Home and Files MMU dependencies available across the rail and sets a 30 ms clipped preparation deadline. The new ARM helper reuses the existing snapshot and scratch buffers. Idle Telemetry mirrors confirmed dirty regions to fb0 after quiescence. Both layers replay at zero fuzz. [Verified manifest](stack/L17.7/SHA256SUMS)

## L17.8 private freeze

Dirty Repair r3 supersedes r2 and is applied directly to L17.6 before the Idle Telemetry mirror delta. R3 prepares eligible retained rail destinations after their press feedback has scanned out, revalidates at release, and prioritizes native KMS work through a slide. [Verified manifest](stack/L17.8/SHA256SUMS)

## ART-r4.1 separate host layer

The r4.1 printer pack, ACE v5 and the r4.2 status-face pair stage on L17.7. The source delta independently applies at zero fuzz to L17.8. The art layer keeps Memory r4 and PRINTMODE, supplies the matching boot art, and exposes live status on the retained hero with a compact fallback. [Apply instructions](ART-r4.1/APPLY.md)

## ART-r4.1 rebase onto L17.8

The separate host-only app stage now uses L17.8 with the r4.2 renderer and face files verified as one set. The app manifest is cb4ec17a9ea293b4f8c28d380c43ea19a2f02fbe5a41f85ea1597320d74e5aa4. [Apply instructions](ART-r4.1/APPLY.md)

## L17.9 and L17.9-REL private freezes

L17.9 starts from L17.6, applies Dirty Repair r4 and Idle Telemetry, then pins both ARM helpers. R4 owns the seven-slot slide's first submission and completion loop on the existing UI thread. ART-r4.1 remains independently replayable and keeps the current r4.2 faces. L17.9-REL applies Growth Deadline after L17.9 and then the same ART layer. Growth waits for a finite browse prebuild deadline before arming the timer. [L17.9 manifest](stack/L17.9/SHA256SUMS) | [Release manifest](stack/L17.9-REL/SHA256SUMS)

## L17.10-REL private freeze

L17.10-REL composes UX2 r2, the r4.3 runout WARN face manifest, and the ACE dark-spool compositor. Boot assets, ACE pack, and the two ARM transition helpers retain their L17.9-REL bytes. The morning runner's preferred payload now targets L17.10-REL with the previous payload preserved as a fallback. [Frozen manifest](stack/L17.10-REL/SHA256SUMS)

## L17.11-REL

The tab latency r5 layer applied at zero fuzz. It reduces release-side overhead and defers ordinary worker and view work while a validated slide starts. The sealed panel runner keeps scheduler tracing off for the scored cohort and collects a separate 10-tap trace. [Manifest](stack/L17.11-REL/SHA256SUMS) | [Release evidence](evidence/release-l1711-rel/REPORT.md)
