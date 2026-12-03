# Review: `pipeline` track (KMS scanout, 16/8 ms timing, deadline loop, thumbnail cache, turntable)

Reviewer: review-pipeline (report-only). Reviewed `perf/pipeline/` (REPORT.md, PATCH.diff, main.py, kms_display.py, fbdev_180.py, thumb_cache.py, turntable.py, pack_turntable.py, runner and results). I also ran one panel session on 2026-12-02 from 17:38 to 17:45 EST, after the lead's reboot. Raw output is in [session.log](session.log), captures are in `shots/`, and the probe is [rp.py](rp.py).

## Verdict: merge after fixes

The KMS path is sound in the normal case. It takes DRM master, flips at vblank without tearing, survives a second instance and a foreign master by falling back, and the kernel hands the panel back to fbdev on exit. Fix the five items marked **MUST** before deploying it. The headline latency claim also needs restating, because it doesn't measure what the owner sees.

## What I ran on the panel

The session used one lock with the fake Moonraker. The order was robustness tests first, then baseline and candidate runs interleaved as base, cand, base, cand. A tear check would need an optical observer, so I didn't attempt one.

I couldn't use `/dev/fb0` as the oracle because the app now scans out its own pages. `rp.py` reads the scanned-out framebuffer ID from debugfs, so it never opens card0. It also maps the buffer the CRTC is currently scanning (root `GETFB` + `MAP_DUMB`), which works for both the fbdev and KMS arms. The latency test times from writing a touch-down to `event0` until the pixel in the scanned buffer changes, polled every 0.5 ms. It's the same method for both arms.

| Check | Result |
|---|---|
| Normal start | KMS active. The CRTC scans `fb 71/74` (allocated by python) and the app is the only card0 client with master=y. The capture of the scanned page is correct: rotated, complete Home, thumbnails ([cand-boot.png](shots/cand-boot.png)). |
| Memory | `CmaAllocated` went from 2,252 to 5,252 kB, so the two dumb buffers come out of CMA (`CmaFree` was already 0). VmRSS was 31.8–32.0 MB for cand against 26.8–28.4 MB for base, mostly the 1.5 MB shadow plus mapped pages. That fits the claimed +4.4 MiB. `MemAvailable` differences between arms were within noise. |
| Second instance while the first holds master (R1) | The second instance logged `Using single-page fbdev: A different process is DRM master`. No crash, and the first kept scanning out. With two apps, `MemAvailable` fell to 67.4 MB. |
| `kill -9` during navigation redraws, ×2 (R2) | The CRTC returned to `fb 73 [fbcon]` within ≤100–200 ms both times, and the dumb FBs were freed (`nfb=1`, CMA back to 2,252). **But the panel then shows stale fb0 content, not the app's last frame**: [afterkill8.png](shots/afterkill8.png) is an older Home frame with loading placeholders that a different process had written. See F1. |
| Another card0 opener alive when the app dies (R3) | `fb=0`, so the plane is disabled and **the panel is black** for as long as the other fd stays open. It recovered to fb 73 only when that process exited. See F2. |
| `app.sh stop` equivalent: `kill -9` then `cat stopped.raw > /dev/fb0` (R5) | Works. The CRTC is on fbcon and fb0 matches `stopped.raw` byte for byte. |
| Foreign master present before start (R4) | The app falls back to fbdev and is visible ([foreign-master.png](shots/foreign-master.png)). After the foreign master exits, the app **stays on the single-page tearing path for its whole life**. See F9. |
| Restore | Exactly one deployed `python main.py` (PID 3591) with cwd in the deployed dir, fb 73 active, lock released. Printer-side test files were deleted. |

### Same-slot A/B (base = `perf/baseline` copy, cand = pipeline copy; both nice +10, fake proxy, idle printer)

| Metric | base run 1 | cand run 1 | base run 2 | cand run 2 |
|---|---:|---:|---:|---:|
| Touch → pixel in scanned buffer, p50 / p95 / min (ms), 12 taps | 30.7 / 96.2 / 3.2 | **11.5 / 64.2 / 5.3** | 39.3 / 73.2 / 12.2 | 43.1 / 170.2 / 5.8 |
| Light taps → POSTs at the proxy (lost or double taps) | 12/12 | 12/12 | 12/12 | 12/12 |
| Idle CPU over 10 s (ticks, 100 = 1 core-second) | 19 | 33 | 40 | 34 |
| CPU during 12 taps (ticks over 11–12 s) | 34 | 54 | 36 | 53 |

- **Touch to scanout:** pooled over 24 taps per arm, the median is **18.6 ms for cand against 32.6 ms for base**. The tails overlap, with roughly p90 71 ms against 64 ms. The candidate is bimodal: half the taps land in 5–20 ms and the rest in 43–170 ms. The early taps of cand run 2 were the slow ones (170, 93, 71 ms). The pipeline's quoted 6.1/12.1 ms is input to the LVGL `PRESSED` callback, not to pixels, and the final direct-write variant never had a touch-to-scanout measurement. **Don't quote 6.1/12.1 ms as press latency.**
- **CPU:** the 8 ms touch poll and 16 ms loop cost about +1.5 percentage points while idle (base itself varied from 1.9 to 4.0 %). During taps the candidate used about 50 % more CPU, roughly 3.4 % against 5.4 % of the core.
- **Rotation and touch accuracy:** both are correct. The Light taps hit, the Files/Home rail taps navigated, and the scanned page is upright.
- **Navigation:** I couldn't measure it in this slot. Files navigation took about 1.33–1.47 s in both arms whenever it landed inside my 1.5 s window, and most attempts missed the window. That cost belongs to the render track and dwarfs anything the pipeline changes.
- **Redraw rates:** I didn't re-measure the forced-invalidation rates (51.3 small / 14.8 full per second). The pipeline's own data shows KMS full redraws (14.8/s, 8.7 ms flush) at about half the fused-fbdev rate (21–31/s, 2.6 ms). See F5.

## Findings, ranked

### F1 MUST: on any non-atexit exit, the panel falls back to a stale pre-app image

While KMS is active, nothing is written to `/dev/fb0`. The shadow-to-fb0 sync lives only in `DisplayPipeline.close()`, registered with `atexit`. It doesn't run on `os._exit(3)` ("Restart screen", main.py lines 824, 1543, 1779), on `os._exit(1)` (the render-failure loop, line 798), on SIGTERM or SIGKILL (`app.sh stop` uses `kill -9`), or on a segfault.

When the app dies, the kernel restores the fbdev CRTC, which is good, but fb0 still holds whatever was there before the app started. After a cold boot that is K3SysUi's stock screen. After `app.sh start` it is `stopped.raw`. The panel shows that for the whole supervisor restart, which is python startup plus the first render, several seconds. R2 showed exactly this. The baseline kept the app's own last frame in that window.

The same staleness breaks `kdev.sh shot`, the bench sampler, and any tool that reads fb0, for every track once this merges.

**Fix:**

1. Mirror the shadow to fb0 when idle. In `DisplayPipeline.present()`, or from a 250 ms LVGL timer, if `scanout.damage` is empty and the shadow has changed since the last mirror (set a dirty flag in `Scanout.write` when `last` is true), `ffi.memmove(fb0_pixels, scanout.pixels, 1536000)` and clear the flag. That's about 2–3 ms, once per idle period. It is invisible while KMS is active and makes crashes and fb0 screenshots show the real last frame.
2. Add `def hard_exit(code)` in main.py that calls `self.display_pipeline.close()` inside a try block and then `os._exit(code)`, and use it at all four `os._exit` sites.
3. Install `signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))` so atexit runs on TERM.

### F2 MUST: black screen if any other process has card0 open when the app dies

The kernel removes the dying client's framebuffers, which disables the plane. It restores fbdev only on lastclose, when no card0 fds remain. R3 reproduced this: `fb=0` (black) until the other fd closed.

Nobody else opens card0 on this printer today. But this track's own bench, `rp.py`, the fx60-kms, rga and neon tools, and any future helper would all trigger it. With K3SysUi paused, nothing would ever repaint.

**Fix:** add a tiny `kms_restore.py` that opens card0 and, if master, calls `drmModeSetCrtc` with the fbcon fb. Find that fb as the CRTC's `buffer_id` recorded at app start (write it to `/tmp/kobra-ui.fbcon`) or as the only FB whose debugfs `allocated by` is `[fbcon]`. Call it:

- from `kobra-ui.sh` right after `python main.py` returns, before `sleep 2`/`continue`;
- from `app.sh stop()` before `cat stopped.raw > /dev/fb0`.

Mirror the restore code in `Display.restore()`. Also document the rule: diagnostic tools must not keep card0 open (read debugfs `state` instead).

### F3 MUST: fallback after a mid-frame error can leave stale regions

`Scanout.close()` copies the shadow to fb0 only when `self.damage` is empty. After a fallback, the rest of the session writes only damaged rectangles to fb0, which was never kept in sync (F1). Any region not redrawn keeps old content. The same applies when `present()` falls back.

**Fix:** in `close(restore=True)`, always memmove the shadow to fb0. The shadow already includes this frame's flushed areas. In `DisplayPipeline`, after any runtime fallback, call `lv.obj_invalidate(lv.screen_active())`; for safety also invalidate `lv.layer_top()`. Unit-test both paths in verify-local.sh.

### F4 MUST: dimmed-crash brightness regression

The patch removed the early `backlight(255)` ("a crash while dimmed must not leave the screen dark") in favour of `show_bright_frame()` at the end of `__init__`. If `__init__` raises, for example in `render()` or `Moon()`, after a previous instance died while dimmed, brightness stays at 70 through the whole crash loop.

**Fix:** in `__main__`'s `except`, write 255 to `/sys/class/backlight/backlight/brightness` before `raise`. Also add `echo 255 > /sys/class/backlight/backlight/brightness` in `kobra-ui.sh` after the app exits.

### F5 SHOULD: frame pacing beats against the 76 Hz panel, and full redraws halved

debugfs reports `800x480p76` (13.16 ms vblank). A 16 ms refresh timer feeding vblank-latched flips gives 62.5 Hz content on a 76 Hz display. About one frame in five is held for two vblanks, which shows as micro-judder in animations and scrolls.

**Fix:** set `FRAME_MS = 13`, or better, a refresh period equal to the vblank interval. Let `settle()`, which blocks until the previous flip completes, phase-lock frames to vblank. Confirm CPU stays acceptable with the motion track. If it doesn't, use 26 ms (38 Hz) rather than 16 ms.

Full-screen frames rotate twice, into the shadow and into the write-combined page. That gives an 8.7 ms full flush against 2.6 ms for fused fbdev, and halves full redraws per second. **Fix to try:** for full-width rectangles, rotate once into the shadow and do one `memmove` of the contiguous rows to the page. The per-row Python loop that made the "RAM copy" variant slow only applies to narrow rectangles. Keep double-rotate for narrow ones. Measure both on the panel.

### F6 SHOULD: thumbnail source change slows cold Files and adds an unlogged cliff

`thumb_box` now prefers the full `thumb` over `thumb_small` for Files and the Home side cards. That decodes larger PNGs, synchronously, on the navigation path. The pipeline's own pair measured a 377.85 ms Files median against 219.30 ms for baseline.

**Fix:**

- Choose the smallest source whose dimensions are at least the target box, so `thumb_small` is used when it covers 194×66 or 232×70.
- Prewarm the cache for the current Files page and the Home cards from a low-priority LVGL timer after a render, a few per tick.
- When `_reserve` fails, log once. Today it silently falls back to path sources that re-decode on every redraw if LVGL's image cache is 0. Also make `_reserve` evict nothing unless it can actually free enough.
- On eviction, call `lv._lvgl.lv_image_cache_drop(entry.source)` before dropping the pixels, to avoid any dangling variable-source entry.

The key (dev, ino, size, mtime_ns, geometry) gives correct invalidation. Moon's tagged filenames change on file edits anyway. Memory is bounded at 2 MiB plus one working buffer.

### F7 SHOULD: merge readiness

- **render and motion:** both still pass `small=True` to `thumb_box` (motion has 2 call sites, render 1) and still have the old `tick_inc` 10–50 ms `run()`. The patch removes the `small=` parameter, so a mixed merge raises `TypeError`. Either keep `small=False` as an accepted, ignored keyword, or update all callers. Take pipeline's `run()` and keep motion's `lv.refr_now()` calls, which work with KMS because the next frame's `settle()` throttles. With render's retained screens, live thumbnails stay pinned (`users > 0`). The current screens total about 1 MB, within the 2 MiB budget, but log `_reserve` failures (F6).
- **lvglbuild (tuned .so):** compatible. I checked that `lv_draw_sw_rotate`, `lv_display_flush_is_last`, `lv_display_get_buf_active`, `lv_image_cache_drop`, `lv_canvas_init_layer` and `lv_tick_set_cb` are exported. The pinned `lv_linux_fbdev.c` installs the `CLOCK_MONOTONIC` tick callback (lines 99 and 350), so dropping `tick_inc` is safe. Tuned allocates one 1,536,000-byte draw buffer, which satisfies the `data_size >= size` check.
- **rga, fx60-kms, fx60-neon, fx60-rga:** there are now four divergent `kms_display.py` copies (fx60-kms rewrote it to atomic commits), and fx tracks reach into `Scanout.pages` tuples, `back`, `front`, `damage`, `previous`, `pixels`, and a patched-in `adopt()`. Before the fx tracks merge, give `Scanout` a small public API, for example `begin_frame() -> (fb_id, page_ptr)`, `submit(fb_id, rects)`, `front_page()`, `shadow_ptr()`, `wait_idle()`, and make the lead pick one implementation. F1–F3 fixes must land in whichever copy wins.

### F8 SHOULD: page 1 starts uninitialised

Damage repair assumes strict alternation. `previous = [(0,800,480)]` initialises only page 0, and page 1 is a zeroed dumb buffer that becomes correct only because the first LVGL refresh is full-screen. **Fix:** in `Scanout.__init__`, memmove the shadow into both pages (about 3 ms once).

### F9 SHOULD: no re-acquire after a fallback

After any fallback (foreign master, low `MemAvailable` at start, or a flip timeout), the app stays on the single-page path, which tears, until it restarts. The 67 MiB gate is checked early in `__init__` with partial RSS. During a print, `MemAvailable` can plausibly be lower, so a restart mid-print would silently tear.

**Fix:** retry `Scanout(...)` from the 400 ms tick at most every 10 s while `self.scanout is None`, with the shadow taken from the current fb0, which the fallback keeps up to date. Report the active path in the Settings or diagnostics screen. Measure `MemAvailable` after the allocation and keep the 60 MiB floor.

### F10 NICE: turntable

- The bounded mmap and 5-frame trim are correct. Hashes match, and +2.3–2.8 MiB is consistent with the pipeline's numbers.
- **Risk:** an in-place overwrite of a pack while it's mapped (`scp` truncates) causes SIGBUS inside an LVGL draw, which can't be caught. Deploy packs by writing a temp file and `mv` (`pack_turntable` already does this on the build side), and document it.
- Each light state is a separate 25–34 MiB file on flash. Fine.

### F11 NICE: other observations

- **Touch:** the axis-reset gotcha is kept and calibration and rotation are unchanged. No lost or double taps in 48 injected taps.
- **Vblank event loss:** `wait()`'s 0.5 s timeout only fires if the CRTC stops. That is handled, and with F3 it recovers cleanly.
- **Dim/wake:** sysfs backlight is independent of KMS, and wake renders and presents before brightening. That's correct; the pipeline's own trace measured 8.7 ms.
- **Cold boot:** K3SysUi uses fbdev only and no other card0 users exist, so the app reliably gets master. Its pre-app fb0 content is K3SysUi's screen, which is why F1 matters.

## Notes for the lead

- `rp.py` is a reusable scanout tool. `rp.py fb` reads debugfs only and is safe anytime. `rp.py shot` captures the real scanned page. `rp.py lat` measures touch to scanned pixel. While a KMS app is running, never keep card0 open while that app might exit (F2).
- My first session attempt aborted at the "deployed app still stopped?" check because the app lingered more than 1 s after `app.sh stop`. It restored correctly. The second attempt ran after your reboot.
