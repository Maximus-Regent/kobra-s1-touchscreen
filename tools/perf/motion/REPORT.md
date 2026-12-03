# Motion track · fix round 1

The patch is based on `perf/baseline/` and targets the standalone motion copy under `scratch/perf/motion/`.

## MOTION TOKENS

`ui_motion.py` is the shared source of timing, gesture thresholds, and hold geometry. `main.py` imports the tokens it uses. The visual palette and the scrim come from `design/SPEC.md`.

| Use | Token | Behavior |
| --- | --- | --- |
| Motion and contact timer | `FRAME_MS = 16` | Tick shared motion tracks and recognize a released contact. Request a refresh only for a dirty frame. |
| Proposed input timing | `TOUCH_MS = 8` | Pipeline integration token. The standalone app leaves the binding's input period in place. |
| Touch-down | Immediate | Apply the pressed fill in the input callback and request a frame. Hit areas stay fixed. Disabled controls have no press handler. |
| Release | `PRESS_OUT = (0.13, spring_out)` | Ease back to the current resting fill. The curve is `1 + 1.65(t − 1)³ + 0.65(t − 1)²`, bounded at 1 for color and opacity. |
| Surface commit | `TAB_IN`, `DIALOG_IN`, `DIALOG_OUT`, `BANNER_IN`, `BANNER_OUT` are all `0.0` | Commit the complete surface in one redraw. Dismiss on release and remove the surface from hit testing immediately. |
| Dialog or error card | Black at opacity 204 | Apply the scrim on open. Settle outgoing press fills with the first paint. Freeze live widgets and same-view signature rebuilds while the modal is open. |
| Hold | `HOLD_SECONDS = 1.0` | Apply `S2` on down. Grow a linear 4 px underline from x 16 to w−16 at y h−10 with fixed radius-2 ends. The underline is `BAD` for destructive actions and `TX` otherwise. |
| Wake | `WAKE_SWALLOW_S = 0.4` | Guard the full wake contact and its trailing click. Clear the window at the first down of the next deliberate contact. |
| Live progress | `PROGRESS_STEP_PX = 3` | Update the retained bar and marker when the change reaches 3 px, and always at 0% and 100%. |
| Info banner | `BANNER_SECONDS = 6.0` | Show for six seconds or until tapped. |
| Files paging | `PAGE_SWIPE = 52`, `PAGE_DOMINANCE = 1.6`, `TAP_SLOP = 20` | Commit one valid horizontal swipe per contact. Paint the corresponding enabled arrow in `S2` before the page rebuild. |
| Settle | `SETTLE = (0.22, spring_out)` | Shared contract for the 3D hero and Files paging. |
| Flick | `FLICK = (0.28, ease_out)`, `FLICK_SAMPLE_MS = 80` | Use cubic ease-out, `1 − (1 − t)³`. Estimate release velocity over the last 80 ms. Initial displacement is `release_velocity × 0.28 / 3`, clamped to the available travel. |

Hero settle and flick are integration contracts. This copy exercises Files paging through the arrow acknowledgement and page swap.

## Findings

| Finding | Status |
| --- | --- |
| F1 · Lost evdev edges | Pipeline owns the edge-preserving input reader. The standalone copy still uses stock evdev and can miss a contact during blocking render work. |
| F2 · Wake consumed the next tap | Reproduced on the pre-fix code through native LVGL. A Files tap 150 ms after wake release failed to paint. The same test now paints `S2` and navigates. The wake contact itself stays inert. The independent panel trace also captured the original failure 238 ms after wake release. [Pre-fix panel trace](../../review/motion/evidence/r2/candidate-rv-wake/probe.json) |
| F3 · Hold completion | An explicit `armed` flag clears on release, slide-off, input reset, and before confirmation. The native test invokes a previously captured completion after lift and verifies zero commands. A full hold sends exactly one fake cancel and keeps the pressed screen until lift. |
| F4 · Entrance cues | Removed from rail selection, Tune, slot picker, and the error card. |
| F5 · Variability | Blocked by printer connectivity before a paired warm-cache capture completed. Earlier 8/16 ms prototype traces are historical evidence. |
| F6 · Scrim and live updates | Both modal surfaces use black at 204. Tests verify the alpha blend against a real rendered pixel, frozen live progress during a dialog or error card, and a queued rebuild applying after dismissal. A mode change may replace the screen. |
| F7 · Hold geometry | Native pixel checks verify the 4 px underline, the inset, the unchanged `S2` field, and clearing the underline on release. Hold and live bars share the fixed caps and square strip in `LinearFill`. |
| F8 · Swipe feedback | The enabled arrow paints before changing pages, including when the release point first finishes the swipe. Both directions, the disabled edge, and tile tap after a drag are checked through native LVGL. |
| F9 · Render integration | The contact timer flushes deferred rebuilds at release and respects modal ownership. Use `set_fill()` for retained resting colors. Keep one hold and one progress path and preserve the renderer's callback lifetime and dialog update API when integrating. |
| F10 · Pipeline integration | `FRAME_MS` and `TOUCH_MS` are exported only by `ui_motion` for integration. The non-dimmed first-contact reset follows the wake branch. |
| F11 · Token coverage | Wake window, live progress step, banner lifetime, and hold geometry are named tokens. |
| F12 · Visual details and tooling | The info banner uses the spec's mode-specific x positions, y 8, height 48, and right edge x 656. The centered error card uses width 560, radius 20, a 2 px border, and a primary 512×64 OK. The selected Tune value has a TX outline, and the banner lightens on press. The probe uses `Monitor.write()` and the shared settle token for its optional grid experiment. |

## Physical A/B

The shared runner stages the baseline and candidate together. It warms both Files pages in each arm and measures back-to-back with the same stock binding, workload, and sampler. Framebuffer timing excludes optical scanout. Measure latency and hold cadence from matched responses and report missing or censored phases with the raw summaries.

```sh
bash ../bench/run-track.sh motion fix-r1-slot1-final --ab --wait --warm-cache --include ui_motion.py --navigation-seconds 4
bash ../bench/run-track.sh motion fix-r1-slot2 --ab --wait --warm-cache --include ui_motion.py --navigation-seconds 4
```

Neither slot produced measurements. The final source was staged for slot 1, and the runner queued `motion 1796249816`. The last successful status check showed `render` holding the lock, with motion next in the FIFO. At the next check the printer returned `No route to host`. The bench invocation then exited after an SSH timeout and two `No route to host` errors, leaving restoration to the detached runner if it had acquired the panel. The motion results directory was never created. Slot 2 did not start. No current-slot latency, FPS, or spread is available.

The brief requires stopping panel work when the printer is unreachable. The local bench invocation ended, and the deployed app and `project/app/` were left untouched by this track. Final lock ownership and the deployed process count could not be verified across the outage. The motion FIFO entry and staging under `/tmp/motion/bench-fix-r1-slot1-final` and `/useremain/tmp/motion/bench-fix-r1-slot1-final` may remain.

## Verification and handoff

`check_patch.sh` compiled the track tools, applied `PATCH.diff` to a fresh baseline with `patch -p1`, and checked byte equality for `main.py` and `ui_motion.py`. The native Rinkhals LVGL checks passed for pointer input and framebuffer pixels, including retained fills that change during release easing and a dialog scrim intercepting a tap over an existing banner. Verification follows the supplied independent Opus review. [Native check](check_desktop.py) · [Patch](PATCH.diff)

The benchmark's guarded staging rewrites the app PID and log to its own directory under `/tmp/motion/`. The printer runner uses fake Moonraker on port 7199, takes the shared panel in FIFO order, and verifies exactly one deployed app and the touch grab during restoration. [Bench runner](../bench/run-track.sh)

Earlier motion experiments and the independent review remain available as raw traces. [Historical motion evidence](evidence/) · [Independent review](../../review/motion/REVIEW.md)
