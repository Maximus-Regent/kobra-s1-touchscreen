# Review: Pipelined NEON First-Frame Latency Regression (`l8-kms-panel`)

## Executive Verdict (Findings First)

**The working hypothesis is refuted on the median path, and "prime frame 0 in `start_transition` alone" will NOT reach `≤ 33 ms`.**

1. **Frame 0 does NOT wait for the pipeline to fill (`slot 2`) and does NOT queue behind an in-flight LVGL page in the median run.**
   - `Scanout.service()` (`kms_display.py:536-539`) calls `_fill_transition()` #1 (which renders **and immediately calls non-blocking `drmModePageFlip` for slot 1**) *before* `_fill_transition()` #2 pre-renders slot 2.
   - `nav → begin` is only `1.51 ms` (slide) / `1.90 ms` (fade) median — `backend.busy` is `False` at release because touch-down's `show_press()` flush finished ~30 ms earlier and `_tap_up()` does not trigger a frame at `t=0`.
   - There is **no** next-next-vblank pacing or seed flip in integrated `kms_display.py` (`q0 → ts0` is identical across all four arms: `7.88–8.67 ms` median).
2. **The `+24.2 ms` (slide) / `+36.8 ms` (fade) release-to-first regression (`+1.84` / `+2.80` vblanks) comes from three serial stalls stacked *before* slot 1's `drmModePageFlip` (`begin → q0` jumped `12.0 → 39.6 ms` slide, `17.3 → 48.4 ms` fade):**
   - **#1 (Dominant — ~21 ms slide / ~27 ms fade wall):** `RailSnapshots.start_neon()` (`instant_nav.py:209-215`) performs **two synchronous 1.536 MB `memmove`s** (`shadow → snapshot_scratch` and `entry.page.pixels → shadow`, **`9.25 ms` CPU**) before `start_transition()`, plus for fade `FrameProducer.__init__()` (`ui_transition.py:45-47`) runs `fx_dirty_rows()` (`+1.82 ms` CPU steady-state, **`+14.8 ms` CPU on Run 1** from cold CFFI `'uint8_t[]'` parse + lazy symbol bind). On UP `nice 0` under camera/Moonraker/`gklib` load (wall/CPU `2.2–2.4×`), this burns **`20.9 ms` (slide) / `27.4 ms` (fade)** before painting a single pixel. `serial` does **zero** upfront copies (`instant_nav.py:230`).
   - **#2 (~5–6 ms median, up to 20–26 ms tail):** `Scanout.start_transition()` (`kms_display.py:438-455`) records `self._transition` and returns without rendering/queuing slot 1. Thus `show_view()` (`main.py:1374-1416`: `activate`, `refresh_parts`, `refresh_labels`, `update_layout`) executes **serially before** slot 1 is painted at `main.py:3270`. In `serial`, `start()` calls `advance()` (`instant_nav.py:189`) immediately, hiding `show_view()` completely behind slot 1's vblank wait.
   - **#3 (~11.0 ms slide / ~14.5 ms fade wall):** Slot 1 (`initial=1`, copying the 104 px rail + unchanged fade rows) only starts painting inside `display.service()` (`main.py:3270` → `kms_display.py:537` → `ui_transition.py:67`) after `lv.timer_handler()` returns.
3. **Why priming frame 0 in `start_transition` alone falls short:** It only recovers Stall #2 (`~5–6 ms`), leaving Stall #1 (`20.9–27.4 ms`) + Stall #3 (`11.0–14.5 ms`) + vblank (`~8 ms`) ≈ **`45 ms` (slide) / `56 ms` (fade)** — still failing `≤ 33 ms`. Removing the two upfront `memmove`s, priming slot 1 in `start_transition()`, and pre-warming CFFI + deferring/fusing `fx_dirty_rows` drops expected release-to-first median to **`~21–24 ms` (slide) / `~25–28 ms` (fade)** (~1.7–2.1 vblanks) while preserving full 3-page pipelined FPS.

---

## 1. End-to-End Trace & Exact Vblank Count (`13.12 ms` / vblank)

Paths verified against `L8-kms-idle-noflash-memgate/app/{kms_display.py,fbdev_180.py,queued_pointer.py,ui_events.py}` and `scratch/perf/fx60-rga/integ/{main.py,instant_nav.py,ui_transition.py,ui_transition_rows.c}` (line-identical to `.build/joint-l8-kms-panel/candidate/`) and all 80 trials in `scratch/perf/fx60-rga/results/l8-kms-panel/{session.log,printer/*.trace.log}`.

### Code Path: Touch Release → First Confirmed Hardware Scanout

1. **Release → `nav()` (`up_ns → nav_ns`):**
   - `main.py:3279` (`WakePipe.wait` → `ui_events.py:29` `select.select([ui_wake.fd, pointer.fd, drm_fd])`) wakes on `pointer.fd` → `main.py:3285` `self.touch.read()` → `queued_pointer.py:89-144` pops the release `SYN_REPORT`, calls `observe_report(down=False)` (`main.py:1087-1104`) → `release_contact()` + `self.contact_timer.ready()`.
   - LVGL fires `RELEASED` → `_tap_up()` (`main.py:404-433`, starts `PRESS_OUT` track whose `update(0.0)` returns `False` so `MOTION.request_frame()` is **not** called) and `self._up()` (`main.py:1079-1085`, `self.finger = False`, `contact_timer.ready()`), then `CLICKED` → `self.nav(k, rail=True)` (`main.py:1837, 1320-1326`: sets `rail_target`, `render_pending=True`, `contact_timer.ready()`).
2. **`nav()` → `RailSnapshots.start()` (`nav_ns → begin_ns`):**
   - Next loop iteration (`main.py:3254`): `display.service()` (idle), `snapshots.advance()` (no transition), `lv.timer_handler()` (`main.py:3265`).
   - Because LVGL prepends new timers at list head, `contact_timer` (`main.py:803`, created after `disp`'s `refr_timer`) runs **before** `refr_timer` → `finish_contact()` (`main.py:1149-1169`) → `render()` → `commit_view()` → `show_view()` (`main.py:1362-1374`) → `snapshots.start(previous, entry)` (`instant_nav.py:175`).
   - **LVGL last-flush interaction:** Touch-down's `show_press()` (`main.py:389-401`) flushed ~45 ms earlier and completed ~30 ms before release. Only if a background telemetry/animation flip happens to be in flight (`backend.busy == True`) does `instant_nav.py:180` / `kms_display.py:447` return `False`, setting `snapshots.waiting = self.render_pending = True` (`main.py:1376`) and deferring `start()` until the next DRM completion (`main.py:3259`). In the median run `backend.busy` is `False` (`nav → begin` = `1.51–2.45 ms`).
3. **`start()` → First `drmModePageFlip` (`begin_ns → queued_ns`):**
   - **Serial (`instant_nav.py:187-189, 254-278`):** `pause_flushes(wait=False)` → `Transition(...)` → **immediately calls `self.advance()`**, which borrows a free page (`try_begin_frame()`), reads `backend.shadow_ptr()` and `entry.page.pixels` **directly** via `libinstant_fx.so:instant_fx_frame` (`instant_fx.c:5-20`, `3.70 ms` slide / `5.77 ms` fade CPU, **0 `memmove`s**), and immediately calls `backend.submit(page, wait=False)` → `Scanout._queue(page)` → `Display.queue(fb_id)` (`kms_display.py:203-207`: non-blocking `drmModePageFlip(..., flags=1, NULL)` on `O_NONBLOCK` `card0`). Then `start()` returns and `show_view()` (`start → view`, `5.1–5.5 ms` median) runs **in parallel with the vblank wait**.
   - **Pipelined NEON (`instant_nav.py:205-230`, `kms_display.py:438-455, 529-540`, `ui_transition.py:34-70`):**
     1. `start_neon()` calls `pause_flushes(wait=False)` then executes **two 1.536 MB `memmove`s** (`instant_nav.py:211, 214`: `shadow_ptr → snapshot_scratch` and `entry.page.pixels → shadow_ptr`, **`9.25 ms` CPU**).
     2. For `fade`, `FrameProducer.__init__()` (`ui_transition.py:45-47`) calls `engine.new_rows()` (`self.ffi.new('uint8_t[]', 480)`) and `fx_dirty_rows(old, incoming, 696, self.dirty)` (`ui_transition_rows.c:93-101`, `memcmp` across 480 × 2784 B = 1.34 MB, 423/480 dirty rows per `verify.log:15`: **`+1.82 ms` CPU** on Runs 2–10; **`+14.8 ms` CPU** on Run 1).
     3. `backend.start_transition(producer, finished)` (`kms_display.py:438-455`) only sets `self._transition = Transition(...)`, marks `_stale = [FULL_FRAME]`, clears `_mirror_at`, and returns `True` — **nothing painted or queued**.
     4. `show_view()` (`main.py:1374-1426`) runs `activate()`, `refresh_parts()`, `refresh_labels()`, `update_layout()` **serially before** `lv.timer_handler()` returns (`start → view`: `5.91 ms` slide / `4.83 ms` fade median; up to `20–26 ms`).
     5. `main.py:3270` calls `display.service()` (`fbdev_180.py:153-166`) → `Scanout.service()` (`kms_display.py:529-539`) → `_fill_transition()` #1 (`kms_display.py:464-483`) → `FrameProducer.next_frame(1 / slots)` (`ui_transition.py:49-70`) → `fx_paint(..., initial=1)` (`ui_transition_rows.c:103-121`, `~5.5 ms` slide / `~7.5 ms` fade CPU) → `submit(page, wait=False)` → `_queue(page)` → **non-blocking `drmModePageFlip` (`queued_ns`)**.
     6. `Scanout.service()` (`kms_display.py:538-539`) then immediately runs `_fill_transition()` #2 to pre-render slot 2 into `_prepared` **after** slot 1 is already queued with the kernel (so slot 2 does *not* delay slot 1's `timestamp_ns`; it only shifts userspace entry into `select()` at `main.py:3279`, causing just 1/40 slot 1→2 misses across all NEON runs: `slide-B3 r9`).
4. **Flip → Scanout & DRM Event (`queued_ns → timestamp_ns → seen_ns`):**
   - `drmModePageFlip` is non-blocking (`flags = DRM_MODE_PAGE_FLIP_EVENT = 1`) and has **no** frame-pacing/next-next-vblank deadline. `q0 → ts0` is **`7.88–8.67 ms`** median in all 4 arms (~0.5 vblank mean phase + ~1.7 ms VOP commit/`REG_CFG_DONE` latch margin; 1–5/20 runs arrive within ~1.5–2 ms of vblank and latch on the next vblank at `13.3–17.2 ms`).
   - On vblank IRQ, `select()` (`main.py:3279`) wakes on `drm_fd`, `main.py:3282-3283` prioritizes `display.present(ready=True)` → `Scanout.drain_events()` (`kms_display.py:499-510`) → `os.read(fd, 4096)` (no nested `select()`) → `_complete()` (`kms_display.py:541-550`) immediately queues `_prepared` in **`0.04 ms`** (slots 2..N; `0.55 ms` on slot 1→2 only from `joint-app.py:114` logging `'first'` inside `recorded_drain`).

### Measured Stage Breakdown & Vblank Periods (Medians over 20 Runs Each, `1 vblank = 13.12 ms`)

| Stage | Slide Serial | Slide NEON | Fade Serial | Fade NEON |
|---|---:|---:|---:|---:|
| `up → nav` (evdev → `select` → `CLICKED`) | 3.63 ms | 3.58 ms | 4.73 ms | 3.71 ms |
| `nav → begin` (`contact_timer` → `start()`) | 2.45 ms | 1.51 ms | 2.12 ms | 1.90 ms |
| `begin → start` (`prep`: CPU in parens) | 12.03 ms *(3.70, incl. flip)* | **20.88 ms** *(9.25, 0 frames)* | 17.27 ms *(5.77, incl. flip)* | **27.36 ms** *(11.07; **25.9 r1**)* |
| `start → view` (`show_view` + layout) | *(overlapped: 5.48)* | **5.91 ms** | *(overlapped: 5.13)* | **4.83 ms** |
| `view → q0` (`service()` → `fx_paint` slot 1 → flip) | *(already flipped)* | **10.98 ms** | *(already flipped)* | **14.51 ms** |
| **Subtotal `begin → q0`** | **12.03 ms** | **39.55 ms (+27.5)** | **17.27 ms** | **48.42 ms (+31.2)** |
| `q0 → ts0` (vblank latch wait) | 8.67 ms | 7.88 ms | 8.64 ms | 8.28 ms |
| **Cached endpoints → first (`begin → ts0`)** | **22.04 ms (1.68 vb)** | **50.33 ms (3.84 vb)** | **23.53 ms (1.79 vb)** | **59.42 ms (4.53 vb)** |
| **Release → first scanout (`up → ts0`)** | **32.91 ms (2.51 vb)** | **57.12 ms (4.35 vb)** | **34.00 ms (2.59 vb)** | **70.76 ms (5.39 vb)** |

*(Note: Serial's worse Release→first p95 of `289 / 235 ms` came from 2–3 `up → nav` stalls of `133–333 ms` where `contact` delivery stalled before `nav`, unrelated to the transition engine.)*

---

## 2. Why Cached-Endpoint Fade p95 Doubled (`64.33 → 126.74 ms`)

In `summarize-joint.py:15`, p95 for `n = 20` is index `18` (2nd-worst of 20). Ranked `begin → ts0` tails:

- **`fade/serial`:** `[16] 46.60`, `[17] 53.27`, **`[18/p95] 64.33 ms`** (`fade-A3 r5`: `prep 50.52 + q→t 13.81`), `[19/max] 120.09 ms` (`fade-A3 r10`: `prep 112.08 + q→t 8.01`).
- **`fade/neon`:** `[15] 77.14`, `[16] 82.09` (`fade-B4 r1`: **`prep_cpu 25.58 ms`**), `[17] 87.20` (`fade-B4 r6`: `prep 50.88 + v→q0 26.07`), **`[18/p95] 126.74 ms`** (`fade-B4 r3`: `prep 102.77 + s→v 3.31 + v→q0 15.16 + q→t 5.41`), `[19/max] 136.06 ms` (`fade-B1 r1`: **`prep_cpu 26.12 ms`**, `prep 99.88 + s→v 17.69 + v→q0 17.71 + q→t 0.71`).

Four compounding causes doubled p95:
1. **Cold CFFI first-call spike on Run 1 of *both* fade blocks (`fade-B1 r1` & `fade-B4 r1`):** `prep_cpu` jumped from `10.47–11.47 ms` (Runs 2–10) to **`26.12 ms`** and **`25.58 ms`** (`+14.8 ms` pure main-thread CPU) **only** on Run 1 of `fade` (absent in `slide`, where `new_rows()`/`fx_dirty_rows` are never called). `Neon.__init__()` (`ui_transition.py:17-23`) parses `uint8_t *` in `cdef()`, not `uint8_t[]`; the first `self.ffi.new('uint8_t[]', 480)` (`ui_transition.py:26`) invokes CFFI's Python `pycparser` type parser and caches it, plus lazily resolves `self.native.fx_dirty_rows`. That pushed `fade-B1 r1` to `#20` (`136.06 ms`), promoting the single ~90 ms UP preemption outlier (`fade-B4 r3`, `126.74 ms`) from max into **p95**.
2. **3.6×–7× larger synchronous CPU window before `q0`:** `fade/neon` runs `~22–24 ms` CPU (`~39 ms` on Run 1) before `drmModePageFlip` vs `5.77 ms` in `fade/serial`, multiplying the odds of crossing a CFS/`uvcvideo` (`nice -20`)/`gklib` (`nice -5`)/`mjpg_streamer`/`NET_RX` burst (wall/CPU median `2.39×`, max `8.96×`).
3. **Additive tail stacking:** `prep`, `start → view`, and `view → q0` run serially before `q0`, so separate preemptions add (`fade-B4 r6`: `50.88 + 4.35 + 26.07 = 81.3 ms` before flip; `fade-B4 r9`: `25.87 ms` `show_view` spike sits directly on the critical path instead of behind vblank).
4. **Structural upper-quartile shift:** Even excluding the two `>120 ms` outliers, ranks 14–17 shifted from `31–53 ms` (serial) to `76–87 ms` (NEON).

---

## 3. Concrete Minimal Fix & Option Evaluation

### Option Evaluation
- **Prime frame 0 synchronously in `start_transition()` + remove upfront `memmove`s + defer/fuse `fx_dirty_rows` & pre-warm CFFI (RECOMMENDED):** Targets all three stalls directly, preserves 3-page pipelining for frames `2..N`, zero tearing, minimal diff (~40 lines across 4 files). Projected median `up → ts0`: **slide `~21–24 ms`**, **fade `~25–28 ms`** (both well under `≤ 33 ms`, beating serial's `33–34 ms`).
- **Prime frame 0 in `start_transition()` alone (INSUFFICIENT):** Still leaves `~21 ms` (slide) / `~27 ms` (fade) upfront `memmove` + `fx_dirty_rows` stall → `~45 / ~56 ms` median.
- **`DRM_MODE_PAGE_FLIP_ASYNC` (REJECT):** Unsupported on RV1106 VOP (`rockchip_drm_vop` latches on `REG_CFG_DONE` at vblank, does not advertise `DRM_CAP_ASYNC_PAGE_FLIP`, returns `-EINVAL`), would tear on DPI RGB666, and targets `q0 → ts0` (`~8 ms`) which is *not* the regression.
- **Pre-render frame 0 at touch-down (DEFER / NOT RECOMMENDED for minimal fix):** Could theoretically approach `~14–18 ms` (1 vblank), but conflicts with `show_press()` (`main.py:389-401`) mutating `shadow_ptr()` and submitting an LVGL flip at touch-down, wastes 5–7.5 ms CPU on drags/cancels (`PRESS_LOST`), risks stale pages on telemetry updates during finger-down, and complicates 3-page ownership. Unnecessary to hit `≤ 33 ms`.

### Pseudo-Diff (Minimal Fix)

**1. `kms_display.py` (`Scanout.start_transition`, `_fill_transition`, new `mark_shadow_current`)**
```python
# kms_display.py:438-455 — prime slot 1 immediately onto the currently free page (non-blocking flip),
# leaving slot 2 to Scanout.service() after show_view() finishes.
 def start_transition(self, producer, on_finished):
     ...
     self._transition = Transition(producer, on_finished, producer.slots)
     for page in self._stale:
         self._stale[page] = [FULL_FRAME]
     self._mirror_at = None
+    self._fill_transition()  # renders slot 1 into free page != _front and issues non-blocking drmModePageFlip
     return True

# kms_display.py:475 — do NOT mark shadow_current before on_finished() copies incoming -> _pixels.
-            self.submit(page, wait=False, shadow_current=final)
+            self.submit(page, wait=False, shadow_current=False)

# kms_display.py (new helper on Scanout) — called by on_finished(True) right after updating shadow_ptr().
+    def mark_shadow_current(self):
+        if self._front in self._stale:
+            self._stale[self._front] = []
```

**2. `instant_nav.py` (`RailSnapshots.start_neon`, lines 205–231)**
```python
 def start_neon(self, entry, reverse):
     backend = self.backend
     if not self.pipeline.pause_flushes(wait=False):
         return False
-    old = self.pipeline.snapshot_scratch
-    incoming = backend.shadow_ptr()
-    self.lv.ffi.memmove(old, incoming, SIZE)
+    old = backend.shadow_ptr()        # immutable while LVGL flushes are paused
+    incoming = entry.page.pixels      # cacheable CMA snapshot; immutable while self.transition is set
     accepted = False
     try:
-        self.lv.ffi.memmove(incoming, entry.page.pixels, SIZE)
         producer = FrameProducer(self.neon, backend.begin_frame, old, incoming, CONTENT, self.effect, reverse)
         screen = entry.screen

         def finished(presented):
             self.transition = None
+            if presented:
+                self.lv.ffi.memmove(old, incoming, SIZE)  # 1 copy after final flip, off critical path
+                backend.mark_shadow_current()
             self.pipeline.resume_flushes(redraw=not presented or self.active is not screen)
             self.display.get_refr_timer().ready()

         accepted = backend.start_transition(producer, finished)
         if accepted:
             self.transition = producer
         return accepted
     finally:
         if not accepted:
-            self.lv.ffi.memmove(incoming, old, SIZE)
             self.pipeline.resume_flushes(redraw=False)
```

**3. `ui_transition.py` (`Neon.__init__`, `FrameProducer.__init__`, `next_frame`) & `ui_transition_rows.c` (`fx_paint`)**
```python
# ui_transition.py:14-26 — pre-warm CFFI type parse and dlsym once at startup (eliminates +15 ms Run-1 spike)
 class Neon:
     def __init__(self):
         ...
         self.lib = self.ffi.dlopen(str(path))
+        self.dirty_buf = self.ffi.new('uint8_t[]', HEIGHT)
+        self.dirty_rows_fn = self.lib.fx_dirty_rows
+        self.paint_fn = self.lib.fx_paint

# ui_transition.py:43-47 — do NOT run fx_dirty_rows before slot 1; compute lazily on slot 2
# (while slot 1's flip is already in flight) or fuse into slot 1's NEON loop.
-        self.dirty = engine.ffi.NULL
+        self.dirty = engine.ffi.NULL
+        self.dirty_ready = effect != 'fade'
         self.dirty_rows = HEIGHT
-        if effect == 'fade':
-            self.dirty = engine.new_rows()
-            self.dirty_rows = self.native.fx_dirty_rows(old, incoming, width, self.dirty)

# ui_transition.py:67 — in next_frame(t):
+        if fade and not self.dirty_ready and slot > 1:
+            self.dirty = self.engine.dirty_buf
+            self.dirty_rows = self.engine.dirty_rows_fn(self.old, self.incoming, self.width, self.dirty)
+            self.dirty_ready = True
         self.engine.paint_fn(page.pixels, self.old, self.incoming, self.width, fade,
                              progress, self.reverse, initial, self.dirty)
```
```c
// ui_transition_rows.c:111 — treat dirty == NULL as all rows dirty (used on fade slot 1; initial == 1 anyway)
-        else if (dirty[row])
+        else if (!dirty || dirty[row])
             fade_row(out, old, next, bytes, progress);
```
*(Optional micro-win in `ui_transition_rows.c:25-28`: load all 4 `vld1q_u8` into locals before the 4 `vst1q_u8` stores, matching `fx60.c:73-80`.)*

### Risks & Mitigations
- **Tearing:** None. Uses synchronous vblank-latched `drmModePageFlip(..., 1, NULL)` onto `P1 != _front`.
- **`EBUSY` on flip while previous flip pending:** Prevented by `kms_display.py:447` (`if self._pending is not None: return False`) and `instant_nav.py:180` (`if backend.busy: return False`). If `_fill_transition()` inside `start_transition()` ever raises, `_fill_transition()` (`kms_display.py:476-479`) clears `_writable`, calls `_end_transition(False)` (which resumes flushes with `redraw=True`), and propagates `DRM_ERRORS` to `RailSnapshots.start()` (`instant_nav.py:192`) → clean fbdev fallback.
- **Stale pages / shadow desync (`close()`, `cancel()`, partial LVGL repair):** Passing `shadow_current=False` for the final slot keeps `_stale[final_page] == [FULL_FRAME]` until `on_finished(True)` finishes `memmove(old, incoming, SIZE)` and calls `mark_shadow_current()`. Thus an abrupt `close()` during the final flip sees `_stale[_front] != []` and mirrors `_front.pixels` (`kms_display.py:582`), never stale `_pixels`. On mid-transition `cancel()` (`finish_transition()`), `on_finished(True)` updates `_pixels` before `main.py:3259` starts the reverse transition, so the reverse transition reads fresh `old`. On failure (`on_finished(False)`), `_pixels` was never overwritten.
- **Slot 1 → Slot 2 miss on slow Run-1 `show_view()`:** Because `show_view()` (`5–6 ms` median, `13–20 ms` on Run 1) now runs between slot 1's flip and `service()`'s slot 2 pre-render, a slow Run-1 `show_view()` + short `q0 → ts0` can drop 1 vblank between slot 1 and slot 2 (never frame 1, never hangs). Steady-state frames `2..N` stay 100% triple-buffered.

---

## 4. Panel Verification Checklist (≤ 8 min, 20 Runs Each)

Run the existing paired `ABBA` / `BAAB` `joint-session.py` harness (20 runs each: `slide` and `fade`, camera `mjpg_streamer` running, `nice 0`, 2 blocks × 10 runs + 2 mid-transition return taps per arm) with phase timestamps (`begin_ns`, `pager_enter_ns`, `first_next_enter_ns`, `first_queue_return_ns`, `view`, `first_flip_ns`):

1. **Primary latency targets (pass bar):**
   - `Release → first scanout` (`up → ts0`) median **`≤ 33 ms`** (expected `~21–24 ms` slide, `~25–28 ms` fade).
   - `Ready endpoints → first` (`begin → ts0`) median **`≤ 23 ms`** and fade p95 **`≤ 65 ms`** (verify `fade` Run-1 `prep_cpu` drops from `~26 ms` to **`< 1 ms`**!).
2. **Phase sanity checks:**
   - `prep_ns` (`begin → pager_enter`) median **`< 1 ms`** (confirms zero upfront `memmove` / `fx_dirty_rows`).
   - `view → q0` is **negative** (`q0` occurs *before* `view`, confirming `show_view()` overlaps vblank wait).
   - `q0 → ts0` stays `~8 ms` median (1 vblank, no `EBUSY`).
3. **Throughput & pipelining non-regression:**
   - Slide & fade median FPS remain **`≥ 71 FPS`**; total missed vblanks remain near `≤ 70` (slide) / `≤ 45` (fade); check slot 1→2 misses separately (`≤ 2/20`).
   - CPU ms/frame drops further (~`-0.2–0.3 ms/frame` from removing the redundant `snapshot_scratch` copy).
4. **Correctness & safety:**
   - Ordered mid-transition return taps **`2/2`** on every arm, zero visual corruption on reverse transition or first partial LVGL flush after transition (verifies `mark_shadow_current()`).
   - Graceful stop restores `/dev/fb0` cleanly, zero new `dmesg` DRM/VOP errors, `MemAvailable > 60 MiB`.
