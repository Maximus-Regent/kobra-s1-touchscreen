# Motion track: independent review

Reviewer: review-motion (report-only). Inputs: `perf/motion/` (REPORT.md, PATCH.diff, main.py, ui_motion.py, evidence/),
`perf/baseline/`, `perf/render/PATCH.diff`, `perf/pipeline/PATCH.diff`, `design/SPEC.md`, `review/design-r1/REVIEW.md`.
Own tools and raw traces: `review/motion/tools/` (copy of motion's probe with renamed owner/paths, plus
GC/handler-stall/oversleep tracing, per-call tracing and monotonic POST timestamps) and `review/motion/evidence/r2/`
(baseline and candidate interleaved under one lock, 2026-12-02 17:03–17:08 EST). The run ended with exactly one deployed
`python main.py` (PID 2648), the lock free, and MemAvailable 77 MB. The run's minimum MemAvailable was 62.5 MB.

r1 aborted on its first probe, because bench's `perfmon.Monitor` API had changed (`writer` was removed). The
restore was verified, and the probe copy is fixed.

At the end, `/useremain/tmp/review-motion` and `/tmp/review-motion` were removed and my queue line was withdrawn.
The printer runs exactly one deployed app (PID 352, cwd `/useremain/home/rinkhals/apps/90-kobra-ui`).

Note for motion: `perf/motion/panel_probe.py` has the same stale `shared.writer` call and will crash its paired
(`ab`) mode against the current bench `perfmon.py`. Use `shared.write()`.

## Verdict: merge after fixes (and rescope)

The primitives are sound and worth keeping:

- Press feedback lands in the same `timer_handler` pass as the input read.
- One shared 16 ms motion timer.
- Track lifetime is tied to the LVGL object.
- No transforms on hit areas.
- Hold confirm is exactly-once and only on completion.
- Rebuild is deferred until lift, with a flush within one frame of release.
- Module-level event handlers reuse one cffi trampoline. This incidentally stops the per-widget callback leak that
  baseline lambdas cause.

On the panel, every candidate tap, edge, slide and hold check behaved correctly when LVGL saw the input.

It is **not** ready to merge as-is:

1. The lost taps motion reported (the cold Tune tap) are not caused by motion. They come from LVGL's evdev reader
   dropping complete contacts while the loop is blocked. Nobody owns that fix yet, and it is the single biggest
   "taps must never be lost" problem (F1).
2. The wake swallow window silently eats a deliberate tap for 0.4 s after the wake tap (F2, reproduced).
3. The title and glyph "entrance cues" are not one coherent motion language and degrade to 6–20 FPS under load. Cut them (F4).
4. The headline A/B gains did not reproduce in my same-slot rerun, and part of the Tune gain comes from the opaque scrim,
   which deviates from the design (F5, F6).
5. Several pieces conflict with the render track and the design spec and must be reconciled at merge (F7–F10).

## Findings, ranked

### F1. Lost taps: LVGL 9.3's evdev reader coalesces a whole contact into one state (P0, cross-track, not caused by motion)

- **Evidence.**
  - Motion's final smoke run (`perf/motion/evidence/final/candidate-printing-fast/probe.json`): the cold Tune tap was
    injected down at 4010 ms and up at 4421 ms, and there is **no `indev PRESSED` event at all**. The loop was inside a
    2,049 ms print-screen `render` followed by a 1,095 ms first full refresh (ending at 4497 ms).
  - The same mechanism appears in my r2 run in both arms:
    - Baseline: Tune "150 %" tap at 7207–7261 ms was lost during a 520 ms dialog paint and a 71 ms GC.
    - Baseline: Tune tap after wake was lost.
    - Candidate: "close" at 12020–12126 ms was lost inside a 246 ms dialog paint.
    - Candidate: a 1.4 s Stop press at 16610 ms was lost inside a 1,497 ms rebuild plus 615 ms paint.
    - Files, cold thumbnail cache (both arms): every gesture for 6–10 s was lost. Files `render` took 3.4–6.3 s, the
      first paint 2.6–3.3 s, and one candidate `timer_handler` call ran 9.66 s.
- **Cause.** `lv_evdev.c` `_evdev_read()` loops `while(read(fd) > 0)` and overwrites `dsc->state`. Pointer events never
  set `continue_reading`, so a queued down+up yields a single RELEASED sample and LVGL never sees the press. This is
  also why motion's missed Files swipe started at x279 instead of x737, and why pipeline saw "13/20 touches" at 33 ms
  timers.
- **Not motion's code.** No animation, press-feedback object or timer intercepted these taps; there was simply no
  PRESSED.
- **Fix (assign to pipeline; motion must not claim it).**
  - Replace the evdev read callback with an edge-preserving reader. Use the binding's `lv.ffi.callback('void (*)(lv_indev_t *, lv_indev_data_t *)', fn)`
    passed as CData to `indev.set_read_cb`; the generated Python wrapper has an `indev = indev.__new__(indev)`
    shadowing bug, so pass CData.
  - In it, drain `/dev/input/event0` non-blocking. On each `SYN_REPORT`, append the (x, y, pressed) snapshot to a
    queue. Return one queued state per call with `data.continue_reading = len(queue) > 1`.
  - Keep the MT slot/tracking-ID handling and the axis-reset trick from `reset_touch_axes`.
  - A tap queued during a blocked loop then replays as press and release after the stall, so it is late but not lost.
- **Fix (render track).** Long blocking work must go: the cold Files render, signature rebuilds and the cancel rebuild.
  Retained roots already cut rail renders to about 1 ms. Remaining multi-hundred-ms paths are cold Files (thumbnail
  decode inline) and the first print-screen build.
- **Fix (motion test hygiene).** Probes must not inject before the first full paint of the target view (wait for a
  `refresh` with ≥192,000 px after the last `render`). Otherwise "missed tap" results measure the cold start, not the
  feature.

### F2. Wake swallow eats the next deliberate tap for 400 ms, with no feedback (P1, reproduced)

- **Evidence.** `evidence/r2/candidate-rv-wake`:
  - The wake tap at 5512–5616 ms correctly sent 0 commands.
  - A deliberate Light tap 238 ms after the wake release (5859–5935 ms) produced **no press feedback, no call and no
    POST**.
  - A tap at 6616 ms worked.
  - Motion's own `panel3/candidate-wake-hold-fast-capture` shows the same thing. "hold-after-wake" pressed at 5202 ms,
    54 ms after the wake RELEASED at 5148 ms. It produced no animation and no paint, and the `normal-hold-mid.png`
    capture shows an untouched Stop button. The REPORT didn't notice this.
- **Cause.** `_up()` sets `swallow_until = now + 0.4` and `guard()` now gates press feedback (`_tap_down`) and hold
  start as well as CLICKED. The window exists only to catch the CLICKED of the *same* contact. LVGL delivers that in
  the same `indev_proc_release` call, immediately after the indev RELEASED callback (`send_event()` calls
  `lv_indev_send_event` before `lv_obj_send_event`).
- **Fix.**
  - In `App._down`, when `first` and not dimmed, add `self.swallow_until = 0.0` before anything else.
  - Keep `swallow` True for the whole wake contact.
  - Optionally shorten the constant to 0.1 s and name it `WAKE_SWALLOW_S` in `ui_motion.py`.
  - Acceptance: a tap 150 ms after the wake release presses and acts; the wake contact itself still sends nothing.

### F3. Hold confirm is correct; keep the semantics (pass, with one hardening)

- **Evidence (r2 candidate).**
  - A 0.57 s early release sent 0 commands.
  - A slide from Stop onto Tune released over Tune. It produced a PRESS_LOST spring-back at 12670 ms, 0 commands, and
    **no Tune click**: the printer's LVGL does not send CLICKED to an object the finger was dragged onto.
  - A 1.4 s hold sent exactly **one** `POST /printer/print/cancel`, with the action 1,076 ms after LVGL's PRESSED. The
    rebuild was deferred until lift.
  - The wake hold (1.4 s, dimmed) showed no fill and sent 0 commands. The baseline shows the fill animating during a
    wake hold; the candidate correctly doesn't.
  - Motion's final run: 1.8 s hold, one cancel.
- **Hardening.**
  - `complete()` runs inside `Motion.step`. If `cb` raises, `safe()` logs it, so the track is already removed. Good.
  - Add an explicit `armed` flag set in `down` and cleared in `up`/`complete`, and require it in `complete`, so a
    future refactor that lets `done` run after RELEASED (for example, if timer order changes so the motion timer runs
    before the indev read timer in the same pass) cannot fire after lift. Today the order is safe only because LVGL
    inserts new timers at the list head and the indev timer is created after `Motion`.

### F4. Cut the title and glyph entrance cues; one motion language = instant commit + press response (P1, feel)

- **What's there.** The dialog surface commits instantly with an opaque scrim. Only its *title* (Tune, slot picker), the
  error *glyph*, or the selected *rail icon* then slides 12 px from the left over 220 ms.
- **Why cut.**
  - A container that pops in while one child slides reads as a rendering hiccup, not an entrance. iOS never animates
    a title inside a static sheet, and iOS tab switches are instant.
  - Under the real background load it degrades badly. r2 Tune cue: 53–64 FPS in quiet moments, but **6.5 FPS (903 ms
    for a 220 ms token)** and **20 FPS (772 ms)** in loaded moments (`summarize_motion.py` on
    `evidence/r2/candidate-ab-pair2` and `candidate-rv-wake`).
  - It also adds a cross-track hazard. With render's retained roots, `rail()` is no longer rebuilt per navigation, so
    the rail cue silently stops firing.
- **Fix.**
  - Delete `MOTION.enter_cue(...)` calls in `rail()`, `pick_slot()`, `tune()` and `toast_tick()`.
  - Keep `Motion.translate` for the 3D hero settle/flick only.
  - Keep `TAB_IN`/`DIALOG_IN`, but set them to `0.0` (instant), document "instant commit" as the token, and drop
    `CUE_TRAVEL`.
  - The resulting language: press = fill change on the touch-down frame. Release = 130 ms ease-back (PRESS_OUT; the
    "spring" overshoot of about 1.5 % is clamped away on a colour, so call it ease-out). Surfaces = instant.
    Hold = linear progress. Hero = SETTLE/FLICK.
  - That is coherent and holds up at 10 FPS.

### F5. Re-measured A/B claims do not reproduce in my slot (report the spread, don't quote the medians)

Same method and tools as motion (`compare_panel.py`, `ab.json`, 8 ms input and 16 ms refresh), interleaved
baseline → candidate → baseline → candidate under one lock. The printer's load average was **13.4** at lock time.

| Metric | Motion panel3: baseline → candidate | Review r2: baseline → candidate (median, range, n) |
| --- | --- | --- |
| Stop hold FPS | 29.0 → 54.2 | 28.0 (13.0–31.3, 8) → **19.6 (6.0–41.9, 8)** |
| Stop first paint, ms | 39.4 → 22.3 | 38.7 (35.3–69.2, 8) → 45.1 (8.8–373.0, 8) |
| Stop p95 paint gap, ms | 60.5 → 34.9 | 58.4 (46.8–153.1, 8) → **151.8 (63.2–263.1, 8)** |
| Tune press first paint, ms | 33.6 → 8.3 | 96.3 (74.7–117.9, 2) → 143.7 (141.0–146.3, 2) |
| Tune release → full paint, ms | 127.7 → 54.0 | 242.9 (1) → 267.4 (208.4–326.3, 2) |

The planned second slot (r3) was not run. Its pre-lock check found MemAvailable at 51 MB, under the 60 MB floor, while
another track held the panel, and the queue was about an hour deep. I withdrew my queue line. The table above is one
loaded slot. Motion's panel3 is one quieter slot. The truth for shipping is the spread across both.

- **Reading.**
  - In a loaded slot the candidate is not faster and is noisier. Most stalls are preemption, not app work. Candidate
    `timer_handler` calls of 80–120 ms repainted 576–11,088 px, which is about 1 ms of work when quiet. Each A/B arm also had 7–19 sleeps that
    overran by ≥20 ms.
  - Motion's 16 ms track timer asks for about 2× more wake-ups than baseline's 30 ms hold timer, so it loses more under
    contention.
  - The hold-FPS gain is real only on a quiet CPU, and it comes from the timer period (30 → 16 ms), not from the
    drawing.
- **Fix (REPORT.md).** Quote the hold-FPS and first-paint gains as "quiet-slot" numbers with both slots' ranges and the
  load average. Do not present 54 FPS as the shipped experience.
- **Where the 304 ms p95 gap comes from.**
  - It is the *first* hold of a fresh process colliding with the initial print-screen build. Motion's
    panel3 `candidate-ab-fast-pair2` hold 1 was pressed at 4010 ms and got a 293 ms gap containing a 103 ms paint of
    the 11,088 px button, which is a cold first draw of the hold fill.
  - My r2 `candidate-ab-pair1` hold 1: `render` of print finished 614 ms at 4225 ms, the press came at 4226 ms, and
    then a 139 ms **full 384,000 px refresh** fell inside the hold, with `timer_handler` running 758 ms.
  - Other long gaps line up with `handler`/`oversleep` stalls of 50–120 ms from CPU contention (load average 13).
  - GC was not a factor: 0–2 collections ≥5 ms per run, one of 70 ms in a baseline run, one of 107 ms in baseline Files.
  - Fixes: start probe holds only after the post-render full paint (F1 hygiene), and have render eliminate the second
    print-screen rebuild at startup (both arms render `print` twice within about 1 s).

### F6. Scrim: recommend the design's `BG` opa 204, drawn once, with live updates frozen (P1, design conformance)

- **The problem.** Motion made the dialog and error scrims opaque (`bg=BG`, opa 255). That makes LVGL start drawing at
  the scrim and skip the screen beneath. Most of motion's "Tune release → dialog paint 127.7 → 54.0 ms" therefore
  comes from not drawing the print screen, not from motion technique. The baseline arm used an opa-210 scrim. A real
  r2 consequence: the baseline's 520 ms alpha-scrim paint swallowed a Tune choice tap (F1).
- **Recommendation.** Follow SPEC §1.5/§3.10/§3.12: `BG` at opa 204, painted once.
  - Freeze `self.upd` and signature rebuilds while `self.overlay`/`toast_modal` is set, so nothing underneath
    invalidates (render's `overlay_update` already does this for the dialog's own values).
  - The one-off blend over 800×480 is the only extra cost, and F1's edge-preserving input makes a slow first paint
    late rather than lossy.
  - If the lead wants the cheaper path, the design lead must change the spec to opaque. Don't let the two tracks
    diverge silently.
  - Acceptance: release → dialog paint p50 ≤150 ms in a quiet slot, measured A/B against the opaque variant in the
    same slot.

### F7. Hold sweep must become the 4 px underline (P1, design conformance; also cheaper)

- **The problem.** The candidate reveals a full-height r16 shape (`mix(S2, color, 64/255)`) behind the label. Design
  review S-P1-5 and SPEC §3.2 require a 4 px underline. The full-height version also drops the "Stop" label contrast
  while confirming.
- **Fix.** In `hold()`:
  - Replace the `fill` + inner `box` with
    `bar = box(o, 16 - pad_left, h - 10, 0, 4, bg=color, r=2); bar.add_flag(IGNORE_LAYOUT)`.
  - `draw(t)` sets `bar.set_width(max(4, round((w - 32) * t)))`.
  - Keep the `S2` pressed fill from `press_feedback`.
  - Colour is `BAD` for destructive holds and `TX` otherwise.
- **Effect.** The dirty area drops from up to 11,088 px to at most 4×(w−32) ≈ 500 px per frame, which also helps F5
  under contention.
- **Optional.** A one-tick "confirm" flash on completion (design review allows it).

### F8. Files swipe: the logic passes, but feedback is late; add immediate acknowledgement (P2)

- **Evidence.**
  - Motion's panel3 gesture trace passed paging from a gap and from a tile, the first-page edge, diagonal rejection,
    short-drag rejection, and a tap opening a tile.
  - My r2 Files run could not exercise it: the cold-cache Files render blocked input in both arms (F1).
  - Code review: thresholds 52 px and 1.6× dominance, tap slop 20 px, and `files_drag` latched every 16 ms. A 20–51 px
    horizontal drag on a tile does nothing (no open, no page). That dead zone is acceptable.
- **Feel.** Nothing moves during the drag, and the page swaps only after a full re-render (render track measured
  Files paging release → framebuffer 467–491 ms even with retained roots). A swipe with a half-second dead pause
  doesn't feel iOS-like.
- **Fix.**
  - On swipe commit, immediately put the corresponding arrow button into its pressed state (USER_1 with `S2`) and
    `request_frame()` before `files_turn()`, so the gesture is acknowledged within one frame.
  - Release that state when the new page paints.
  - Keep the arrows.
  - Revisit drag-follow only after render makes paging cost under 50 ms.

### F9. Render-track merge conflicts (must be resolved by the integrator)

1. **Deferred rebuild.**
   - Motion defers `render()` while `contact_active()` and flushes `render_queued` in `finish_contact` within 16 ms of
     lift. Render uses `touching()` (8 s staleness plus `finger`) and `render_pending`, flushed by the 400 ms `tick`,
     so up to about 400 ms late.
   - Keep motion's release-time flush (contact timer) driving render's `render_pending`.
   - Keep motion's removal of PRESS_LOST → `_up` (render agrees that PRESS_LOST happens mid-slide).
2. **Overlay safety.**
   - Motion's `finish_contact()` and `tick()` call `render()` for a queued render **without** the
     `overlay is None or now - overlay > 120` check, and `render()` sets `self.overlay = None`. Today `render_queued`
     is set only by a hold completion (`act()`), so it doesn't bite.
   - After merge, any callback that runs during a contact and calls `render()` would tear down a just-opened dialog
     within 16 ms of lift.
   - Gate the queued flush with the same overlay test, or (render's model) refresh in place and keep the overlay.
3. **Rail cue.** Retained roots never rebuild `rail()`. Moot if F4 is applied.
4. **Resting fills.**
   - Render updates retained widgets' colours in place. Every such update on a tappable must go through motion's
     `set_fill()`, or the release ease fades to the stale `_base_fill` and then snaps when USER_1 is removed (one wrong
     frame).
   - Grep target: `set_style_bg_color(` on any object that has `PRESS_COLORS`.
5. **Duplicates.**
   - Progress: motion's `bar()` returns a `change(pct)` with a 3 px threshold, and render retains fill and marker. Keep
     one, either render's or motion's (they're equivalent).
   - Hold: render keeps a 30 ms per-widget LVGL timer. Use motion's shared 16 ms track plus the F7 underline.
6. **Callback lifetime.** Render's `widget_event()` installs per-instance `_callbacks`. Motion's module-level handlers
   then get one trampoline per widget instead of one shared trampoline. Both are fine; pick render's (freed with the
   widget) and route motion's `add_event_cb` calls through `widget_event` for consistency.
7. **Dialogs.** Render keeps Tune open across data updates via `overlay_update`, and motion's `open_overlay(x, y, w, h)`
   returns the panel. Merge the signature, keep render's persistence, and apply the F6 scrim.

### F10. Pipeline-track merge notes (small)

- Both define `FRAME_MS = 16`. Import it from `ui_motion` in `main.py`, so the motion tokens stay the single source,
  together with `TOUCH_MS = 8`.
- Pipeline's loop honours the `timer_handler` deadline. Motion's timers (16 ms motion and contact timers) and
  `refr_timer.ready()` fit it.
- Pipeline's deferred backlight (`_wake_pending` → `show_bright_frame`) is compatible with motion's `guard()`
  including `self.dimmed`, because `wake()` still clears `dimmed` during the PRESSED callback. F2's `_down` change must
  be applied after the `if self.dimmed:` branch.
- F1's edge-preserving reader belongs here.

### F11. MOTION TOKENS: complete enough, but a few hard-coded values bypass them (P2)

Defined: `FRAME_MS`, `PRESS_OUT`, `TAB_IN`, `DIALOG_IN`, `DIALOG_OUT`, `BANNER_IN/OUT`, `HOLD_SECONDS`, `SETTLE`,
`FLICK`, `FLICK_SAMPLE_MS`, `CUE_TRAVEL`, `TAP_SLOP`, `PAGE_SWIPE`, `PAGE_DOMINANCE`.

Not tokens yet:

- the wake swallow window (`main.py` `_up`, 0.4)
- the progress move threshold (`bar()`, 3 px)
- the info-banner lifetime (`toast_tick`, 6 s)
- the hold underline geometry (F7)

`SETTLE`/`FLICK` are untested on the panel and exist for the 3D hero. Fine as a contract, but mark them "unverified".
`DIALOG_OUT`, `BANNER_IN` and `BANNER_OUT` are documentation only (not imported); that's OK. After F4, `TAB_IN` and
`DIALOG_IN` become 0.

### F12. Smaller items

- **Info banner pressed state.** The banner's pressed colour is `S2` on an `S3` banner (darker on press), against
  SPEC's "pressed = one step up" pattern. Use `S3`→`S2` only if the design lead agrees; otherwise lighten.
- **Spec drift the motion patch introduced or kept.** Error-card OK is `s2` 60 tall; SPEC says primary 512×64.
  The banner geometry is (150, 4, 500×56); SPEC §3.11 gives x 120/152/248 to 656, y 8, 48 tall. The design track
  owns these. Don't let motion's copy win at merge.
- **Not applicable.** The brief asked about "taps at the edge of a pressed-scale button". The candidate doesn't scale
  hit areas (good). An edge tap 3 px inside Tune opened it, and a tap in the 8 px gap did nothing (r2).
- **Rapid taps.** Two Light taps 260 ms apart gave exactly 2 POSTs (both arms). A Tune choice tapped 60 ms into the
  dialog cue registered once and closed the dialog. Open and scrim-close during the cue worked. No doubled commands
  were seen anywhere.

## What I could not verify

- Files swipe/tap thresholds and taps during the rail cue on the panel in r2: the cold Files render blocked input in
  both arms, and the warm-cache rerun (r3) could not run (memory floor, queue). Rely on motion's panel3 gesture trace
  plus the code review in F8.
- A second A/B slot (see F5).
- Optical latency (framebuffer delivery only, same as motion).

## Reproduce

```sh
# WSL; stages baseline + perf/motion on /useremain/tmp/review-motion, queues as review-motion, restores and verifies
bash /home/z/kobra/scratch/review/motion/tools/session.sh r2 baseline:ab:fast:pair1 candidate:ab:fast:pair1 \
  baseline:ab:fast:pair2 candidate:ab:fast:pair2 baseline:rv-print:fast candidate:rv-print:fast \
  candidate:rv-wake:fast baseline:rv-wake:fast baseline:rv-files:fast candidate:rv-files:fast
cd /home/z/kobra/scratch/review/motion/tools
python3 compare_panel.py ../evidence/r2            # A/B table
python3 analyze.py ../evidence/r2/*/probe.json     # input, calls, renders, stalls, POSTs
python3 summarize_motion.py ../evidence/r2/candidate-*/probe.json   # per-effect cadence
```
