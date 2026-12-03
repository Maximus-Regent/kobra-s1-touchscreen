| Metric | Before | After | How measured |
| --- | --- | --- | --- |
| Tab release → complete destination, median / p95 | 96.66 / 213.33 ms | **12.92 / 41.06 ms** | Same-slot 18:47 panel A1/B1/A2/B2, 24/24 valid taps per arm. Cut meets the 60 ms p95 target. |
| Tab release → first slide frame, median / p95 | — | 22.89 / 52.26 ms | 24/24 valid panel taps, sampled scanout joined to DRM completion. Misses the 18.12 ms target. |
| Tab release → complete slide destination, median / p95 | — | 396.84 / 600.25 ms | Same 24 slide taps. Median flip spacing 13.12 ms, with 96/504 spacings above 1.5 vblanks. |
| Visible stale temperature | — | 91.84 ms | One injected Controls temperature change on the staged pre-Fresh pair. Misses the one-frame correction target. |
| Final frame, all five tabs | Normal render | Exact RGB match | SHA-256 for rotated RGB on host and physical scanout. All five matched in both cut blocks and the slide arm. |
| Snapshot CMA | 0 | 7,500 KiB | Five packed 1,536,000 B buffers. Vendor `CmaReleased` fell from 29,564 to 22,064 KiB. |
| Warm UI RSS | 29,492–29,540 KiB | 30,780 KiB | Panel `/proc` after each 5 s idle window. Same-app KMS control with snapshots disabled was 30,760 KiB. |
| Warm UI PSS | 22,916–22,957 KiB | 24,204–24,212 KiB | Same windows, from `smaps_rollup`. Same-app KMS control was 24,195 KiB. |
| Idle UI CPU | 1.0–1.2% | 1.2–2.2% | Two 5 s Home windows per arm. Cut captured 14 snapshots in 186.58 ms cumulative UI-thread CPU, averaging 13.33 ms each. |
| Controls navigation work, fbdev fallback | 22,365,013 instructions | 22,351,618 instructions | Ordered stack through Memory, three Callgrind PARTIAL runs, host only |
| First Filament frame after hidden color changes | Obsolete snapshot submitted | First destination RGB hash matches live render | L8-pre-kms host regression, with the tap before the next hidden refresh |

## Implementation

The rail reuses five retained roots. After two seconds of idle input, the app renders one dirty root per idle tick through the pinned LVGL snapshot implementation. The existing LVGL draw allocation supplies the unrotated temporary pixels. Each cache page holds the rotated XRGB8888 image in the Rockchip CMA heap. The display layer imports each page into DRM and keeps both the visible and pending pages immutable.

A cached hard cut queues a page flip before activating the destination root. The display seeds its rotated recovery shadow from the cached frame. LVGL suppresses the screen-load invalidation and paints the accumulated dirty regions and changes to live controls. If that work finishes while the destination flip is pending, the display can prepare the corrected frame in a separate writable page before vblank. The next ordinary refresh repairs the other working page.

The default effect is `cut`, the path for the 60 ms completion target. `KOBRA_INSTANT_NAV_EFFECT=slide` or `fade` uses the FX60 NEON row compositor on each completed flip, with the selected rail held stationary and the exact cached frame used as the endpoint. A full slide uses 22 frames and a full fade uses 17, about 289 ms and 223 ms respectively at 76.22 Hz. Their first-frame latency is measured separately. The event loop selects on DRM and evdev. A press requests transition completion and returns from the input callback. The track chose the NEON backend based on the existing FX60 integration points. RGA and VOP pan are separate engines.

Allocation checks `CmaReleased` on the vendor firmware and `CmaFree` on other kernels. The cache reserves 8 MiB for other CMA users and stops admitting buffers at the integration memory floor. Allocation or import failure falls back to the normal LVGL route for the affected tab. Snapshot refresh and presentation currently run in standby and complete states. Active printing uses ordinary navigation.

LVGL still renders each idle snapshot on its owning UI thread. A touch that begins during that render waits for the current capture to finish. The integrated evdev queue preserves its reports. The cache-hit path has no render preparation or vblank wait.

## Verification

The host harness compared each cached tab against a normal full repaint using the real Inter and Material Icons assets. It also changed a hidden nozzle reading before entry to Controls, verified two partial damage regions, and compared the result to a full repaint by SHA-256. A separate scanout simulation verified that a correction never writes the visible snapshot and that both normal pages regain the correct pixels. The FX60 host compositor passed forward and reverse slide, blend and stationary-rail pixel checks. [Host log](evidence/host.log)

The integration input replay also passed with the candidate event loop. It exercised a complete contact during an intentionally stalled prebuild, two backlogged contacts targeting successive roots and a swallowed wake contact followed by a valid rail tap. [Input replay](evidence/pointer.log)

Perf-lab stubs DRM, so its Controls run covers the fallback route. The ordered-stack result was effectively flat at −0.06%, with 390,992 pixels flushed in each arm. Earlier comparisons on L4 and L1 showed +2.75% and +3.68% instructions with the same flushed area. Snapshot presentation and panel compositor timing require the hardware run. [Ordered PARTIAL results](evidence/perf-lab-ordered.log) · [L4 PARTIAL results](evidence/perf-lab-partial.log) · [L1 PARTIAL results](evidence/perf-lab-L1-partial.log)

## Integration and cross-track hunks

- `PATCH-INTEG.diff` applies without fuzz to the ordered stack through Memory, based on L4b plus Moonclient and Startup. The tested base was `integ/sprint-stack/ordered/app`. The queued panel pair uses the published 18:47 KMS build before those layers.
- `main.py` keeps Startup's boot-player claim and first presentation. The snapshot cache attaches on the first eligible idle refresh after the initial frame, with the current root as its tracked view. Touch Feel's contact-start hook and Idle's wake pipe remain in use.
- `kms_display.py` adds snapshot allocation, submission and staged damage repair. The completion branch mirrors the first frame after the real DRM event, before it queues any staged correction. Both regular and cached submissions use the same first-mirror rule. `fbdev_180.py` lets Startup drain pending flips when it waits for a visible frame. Transfer these narrow completion and mirror rules when KMS Tune changes page ownership.
- Build and stage `fx_snapshot.so` next to `main.py` unless the installed LVGL already exports the snapshot entry point. Install `libinstant_fx.so` alongside it to enable the slide and fade options. Both binaries are generated by `build.sh` from the pinned LVGL and FX60 track sources. Set `KOBRA_INSTANT_NAV=0` for normal retained navigation with the same display pipeline.
- `check-patch.sh` validates patch application and source syntax. Run `verify-host.sh` for the host checks. The panel runner stages under `/useremain/tmp/instant-nav`, uses the fake Moonraker fixture on port 7199, and requires the track to reach the FIFO head.

## Panel gate

The first hold acquired the lock with 84,640 KiB available. A preflight request reached the fake Moonraker port before the fixture started accepting connections. The runner released the lock before stopping the deployed app. The retry adds a fixture-readiness check and uses the same 18:47 pair. [First hold](evidence/rebase-pair/session.log)

The dispatcher now polls for the fixture's HTTP 200 and matching PID, then the app PID and first Home scanout, at 200 ms intervals with a 20 s deadline. The dry-run extracted the exact staged archive and used a fake lock with a proxy delayed by 1.35 s. The staged 18:47 LVGL renderer also passed the rail-marker checks. [Staged dry-run](evidence/panel-staged-dry-run.log) · [Staged host replay](evidence/staged-18-47-host.log)

The retry acquired the lock with 80,332 KiB available, completed all six arms, and restored exactly one deployed app (PID 906) before releasing the lock. Minimum MemAvailable in the guard log was 69,328 KiB. The same-app KMS control with snapshots disabled measured 100.71 / 181.89 ms median / p95 for 24 valid taps. The cut latency and hashes above are for the frozen 18:47 pair. The stale case was measured on that same pre-Fresh code. The current Fresh and Capture Gate checks run on the host, where known stale snapshots are rejected before submission. [Session and restore](evidence/rebase-retry/session.log) · [Panel timing, hashes and memory](evidence/rebase-retry/summary.log)

## L8 freshness delta

`PATCH-FRESH-DELTA.diff` applies without fuzz to `integ/stack/L8-pre-kms/app`. It checks each cached screen against its rendered revision, current data and outstanding visual invalidations before submitting it. The idle renderer refreshes structural parts before capture. A changed destination falls back to normal LVGL navigation. After a fresh capture, the cached path remains available.

The host regression first reproduces the obsolete Filament page on L8, then requires the fixed implementation to bypass that page and match a live redraw by hash. It also recaptures a second hidden color change before the retained-root refresh and checks that the next cached tap is exact. The delta changes `main.py` and `instant_nav.py`. The 18:47 panel pair precedes this delta. [Failing baseline](evidence/fresh-baseline.log) · [Passing delta](evidence/fresh-host.log)

## Home hero snapshot hooks

`PATCH-HERO-HOOK-DELTA.diff` applies without fuzz to L8 + KMS Tune + `PATCH-FRESH-DELTA.diff`. The host check also passed on the published `integ/sprint-stack/L8-kms-idle-nice/app` plus Fresh, and on L8 with KMS Tune, Fresh, the hero hooks, Idle's `VIEWDEADLINE` and Moonclient's `MMU` delta applied in order. It adds two optional callbacks to `View`. Register them when the Design r5 Home port attaches the hero to its retained root. The callbacks should read state without rendering or allocating image buffers. [Stacked host check](evidence/hero-hook-stack.log)

```python
def hero_color():
    return loaded_filament_color(self.st().get('mmu'), parse_hex)

home_view.snapshot_busy = lambda: hero.phase != 'idle' or hero.timer is not None
home_view.snapshot_key = lambda: (
    hero.frame, bool(self.moon.light), hero_color(), hero.ok and hero.image is not None,
)
home_view.parts.append(lambda: hero.update(hero_color(), allow_intro=False))
```

Capture waits until the hero is idle with no pending timer frame. The cache checks the same key before submitting a page. Reading the current lamp and filament values catches updates that reach the app before the retained hero part runs. If preparation itself changes the key, the next idle pass may capture the settled frame. A tap with a mismatched key follows the normal live render path.

`check-hero-hook.sh` uses the real Home hero adapter and assets, layered above the base UI's opaque thumbnail where the Design port will reserve a slot. The regression changes the angle and loaded color while Home is hidden, then selects Home before the next hidden refresh. The delta's first destination frame matches the SHA-256 of a live redraw. The unpatched base submits the obsolete page. A second tap changes only the hidden loaded color and verifies that the first frame contains the new tint. The test also blocks capture during a drag and while the hero timer is queued with an idle phase, then verifies a settled capture. [Failing baseline](evidence/hero-hook-baseline.log) · [Passing delta](evidence/hero-hook-host.log)

## Capture gate and NOFLASH integration

Apply `PATCH-FRESH-HERO-CAPTURE-INTEG.diff` to the frozen `integ/sprint-stack/L8-k3pid-nice-viewdeadline-mmu/app` (manifest `a54ae21e…`, `main.py` `32c689f1…`). The export with SHA-256 `29f542c9…` includes Fresh, the Home providers and the capture gate. Release handling keeps NICE's priority extension and records the touch time. The idle work deadline participates in the existing minimum alongside Files retry, VIEWDEADLINE and the priority deadlines. The archive replay verified each of the four can win when it is earliest. [Frozen-prefix replay](evidence/capture-gate-frozen.log)

`PATCH-FRESH-HERO-CAPTURE-NOFLASH.diff` preserves the earlier export for `integ/sprint-stack/L8-kms-idle-noflash-memgate/app` (`main.py` `0c387b48…`). `PATCH-CAPTURE-GATE-DELTA.diff` is the incremental gate after Fresh and Hero on that earlier base. The clock updates the retained revision through `setx`. Both exports preserve NOFLASH's temperature placeholders and offline timing.

Idle capture, retained prebuild and hidden-view refresh share the two-second touch gate and wait at least 600 ms from the last LVGL flush or consumed DRM completion, whichever is later. They also wait for the active view's `snapshot_busy()` provider and LVGL motion to settle. Filament's LED delta supplies `lambda: ace.pending`, and the Home port supplies the hero phase and timer predicate from `HOOKS.md`. Even the initial Files prebuild now gets the quiet window. At most one job runs per pass, with a 400 ms gap after it finishes.

The UI checks queued reports and the readable evdev fd before admission. It checks again after preparation and CMA admission, before entering the synchronous LVGL snapshot draw. An input that arrives during that draw is serviced when the draw returns, before the UI runs another idle job. The draw itself can still delay that input. The trace includes wall-clock `capture_ms`, and captures over 50 ms near an observed touch produce a warning. On press the normal evdev wake callback records `last_touch`. On release the input report records it even if a widget callback never fires. The injected test taps use the same event encoder and evdev decoder as the panel harness.

`PATCH-FX60-ON-CAPTURE-GATE.diff` is the mechanical rebase of FX60's `PATCH-INTEG.diff` and `PATCH-INTEG-DELTA.diff` onto the earlier NOFLASH export. FX60's `start_neon` insertion follows the Fresh trace line, its `cancel` and `advance` changes follow Fresh's simpler `activate`, and the prime delta uses the one-argument `activate(self, screen)` as context. FX60 has these resolutions for its final layer on the through-MMU tree. The capture-gate hunk stays in instant-nav. The scanout timestamp is recorded after the existing DRM completion logic and works with FX60's revised `_complete` signature.

`check-capture-gate.sh` exported the patches, applied them at zero fuzz, built the native host compositor, and replayed from a freshly extracted archive. The pre-gate arm began idle work during the active hero return. With the gate in place, both arms recorded zero capture starts and zero hidden jobs within the hero return, deferred ACE and input quiet windows. An injected touch during an 80 ms preparation prevented native drawing and produced the warning. An injected touch during the draw ran next. The extracted FX60 app also passed all eight transition tests and the hero pixel regressions. [Archive checksum](evidence/capture-gate-archive.sha256) · [Pre-gate replay](evidence/capture-gate-baseline.log) · [Gate replay](evidence/capture-gate-gate.log) · [Replay with FX60](evidence/capture-gate-app.log) · [FX60 tests](evidence/capture-gate-fx60.log) · [Hero pixel checks](evidence/capture-gate-hero.log)
