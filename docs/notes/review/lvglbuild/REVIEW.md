# Review: `lvglbuild` track (tuned LVGL shared library)

Reviewer: independent, report-only. Date: 2026-12-02. Evidence lives next to this file
(`scratch/review/lvglbuild/`); nothing in `perf/lvglbuild/`, `project/app` or the deployed app was edited.
Panel sessions restored the deployed app every time (exactly one `python main.py`, cwd = deployed dir,
K3SysUi present but paused) and released the lock. Printer files were removed.

## Verdict

**Ship opt-in only, after fixes 1–4 below. Don't ship default-on yet.**

- ABI: I found no break. I checked independently, going beyond the track's own check: all 796 binding
  constants/enums, the register class of every parameter and return value of all 1,563 binding functions,
  68+2 record layouts, ELF/float ABI, imports, and stack frames.
- Rendering: pixel-identical within 4/255 on all 19 app screens and states.
- Speed: the speedup is real. It comes entirely from LVGL's NEON blend assembly, not from clang -O3.
- Not ready on two counts:
  - **Memory.** In the real app, tuned RSS was ~6 MiB above stock (34.4 vs 28.4 MiB), not the claimed
    +3.2 MiB, and MemAvailable fell to 61.6 MB during the walk (floor is 60).
  - **Crash handling.** A native crash in the tuned `.so` has no automatic fallback. During a print the
    supervisor would restart it forever.

Panel coverage:
- **Done:** one complete walk session (`results/walk1`, 282 s hold). One tuned arm then one stock arm. Each
  arm covered all 5 rail tabs, Files pages 1→2→1, file → Start screen, the slot picker open/close, Cancel,
  and the fake print states printing → Tune open/close → paused → done → error card → idle.
  - No tracebacks or ERROR lines in either app log.
  - The tuned arm loaded `artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so` (checked in `/proc/PID/maps`).
    The stock arm loaded Rinkhals' `.so`.
  - No POSTs were sent during the session.
- **Not done:** three follow-up sessions, meant for interleaved real-app timing and cold vs warm `.pyc` RSS:
  - walk2 and walk3 aborted safely. walk2 hit the 60 MB floor in a **stock** arm. walk3 found a second
    `python main.py` still running after `app.sh stop`.
  - walk4 was invalidated by a lead reboot.
  - walk5 was withdrawn after the lead's queue changes.

  The real-app timing comparison (item 3) and the cold/warm split are therefore **not measured by me**.

## Ranked findings

### 1. [High: crash safety] A native crash in the tuned library never falls back to stock

`PATCH.diff` falls back only on `ImportError`/`OSError` raised while `import lvgl` runs. Any SIGSEGV/SIGBUS later
(NEON blend, a truncated or corrupt `.so` that still dlopens, …) kills Python. `kobra-ui.sh` then:
- restarts the same tuned build;
- when idle, after 3 crashes in 60 s, reboots into the stock screen;
- **while printing, or when Moonraker is unreachable, restarts the tuned build in a loop forever.**

The only escape is `KOBRA_LVGL_STOCK=1`, which nothing sets.

**Fix (Codex):**
1. In `kobra-ui.sh`, after `rc=$?`: `if [ $rc -ge 128 ] && [ -d artifacts/tuned ] && [ ! -f .lvgl-stock ]; then
   touch .lvgl-stock; log "native crash rc=$rc: tuned LVGL disabled until next deploy"; fi`. That is a sticky
   marker after the *first* signal death. Do it before the crash counter, so the next restart is stock.
2. In `main.py`, treat `os.path.exists(os.path.join(HERE, '.lvgl-stock'))` like `KOBRA_LVGL_STOCK=1`.
3. Deploy removes `.lvgl-stock`.
4. Also integrity-check the private `.so` before use. Compare its size, or its sha256 (≈0.1–0.3 s on this
   CPU), against a pinned digest file shipped beside it, so a half-copied file is never dlopened.

### 2. [High: memory] Real-app RSS is +6 MiB, not +3.2 MiB, and headroom is already marginal

Walk session `results/walk1/mem.tsv`: same panel slot, same app copy, same 19-step walk, tuned arm first:

| arm | VmHWM | VmRSS (start → end) | MemAvailable min (app copy + fakemoon running) |
|---|---:|---:|---:|
| tuned | 34,436 kB | 34,288 → 34,436 kB | 61,628 kB (Tune dialog) |
| stock | 30,352 kB | 28,308 → 28,524 kB | 66,356 kB (Tune dialog) |

Contributors:
- **2 MiB `LV_CACHE_DEF_SIZE`**, filled by Files thumbnails. Most of the thumbnail gain comes from this
  cache, which stock can get with one `lv.image_cache_resize()` call (the track's own equal-cache control
  gives 7 % CPU and 4 % with no cache).
- **The 636 KB private copy of the binding, which ships without a `.pyc`.** Stock Rinkhals ships
  `__pycache__/__init__.cpython-311.pyc` (963 KB). The private copy is compiled from source on first start.
  On x86-64 that compile peaks at +35 MB RSS (`python3 -c compile(...)`: 10 → 45.6 MB). It is
  proportionally less on 32-bit ARM, but it happens at app start next to K3SysUi, which has already been
  OOM-killed once today.

The tuned arm ran first with a cold binding (no `.pyc`). Its VmHWM equals its VmRSS from the first sample
onward. So either the compile spike stayed resident (Python/uClibc don't return the arenas) or there was
no spike. **Unverified:** I couldn't run the warm-`.pyc` arm (see Verdict).

**Is +3.2 MiB acceptable?**
- For the renderer change alone (NEON, single 480-row buffer, which by itself *saves* draw-buffer pages):
  yes.
- For +6 MiB measured in the real app, on a printer whose MemAvailable swung 55–90 MB this afternoon with
  a 60 MB floor: **no**, not as default.

A second session meant to split cold-`.pyc` from warm-`.pyc` RSS aborted on the 60 MB floor while running
**stock**: ambient MemAvailable swung 55–90 MB over the afternoon. That is the margin this +6 MiB eats into.

**Fix:**
1. Build with stock cache defaults (`LV_CACHE_DEF_SIZE 0`, `LV_IMAGE_HEADER_CACHE_DEF_CNT 0`) and let the app
   own cache policy at runtime (`lv.image_cache_resize(N, True)`). This keeps the renderer change and the
   memory-policy change separate, and avoids double caching with the pipeline thumbnail cache (finding 5).
2. Don't ship a copy of the binding. Load the *stock* binding (stock `.pyc`) against the tuned `.so`; see
   finding 3. If a copy is kept, ship a `.pyc` compiled on the printer with Python 3.11 during deploy, while
   the app is stopped.
3. Re-measure real-app VmRSS and MemAvailable stock vs tuned (warm), back to back, before any default-on.

### 3. [Medium: robustness/design] The fallback import path is narrow, and the private binding copy is unnecessary

- The binding raises a plain `Exception('Unable to find library …')`, not ImportError/OSError. Module-level
  binding code can also raise `AttributeError`/`ffi.error` on a symbol problem. Either escapes the `except`,
  and the app dies at startup in a crash loop. **Fix:** catch `Exception` for the tuned attempt (still
  re-raise when `use_tuned` is False).
- `logging.warning(...)` runs before `logging.basicConfig(..., force=True)`. The warning goes to an implicit
  stderr handler, which basicConfig then removes, so the fallback reason never reaches `app.log`.
  **Fix:** store the exception text and `log.warning` it after logging is configured. Always log the
  selected `lv._library_path` (stock included).
- Simpler and lighter alternative: the stock binding looks for `lvgl-arm-linux-uclibc.so` in **`os.getcwd()`
  first** (binding line 63). Ship only the tuned `.so`, say `artifacts/tuned/lvgl-arm-linux-uclibc.so`.
  Before `import lvgl`, check that the stock binding's sha256 equals the pinned
  `158aa37f…dc2a8` (the binding the `.so` was verified against). If it matches, `os.chdir(tuned_dir)`,
  import, then `os.chdir(HERE)`. If dlopen fails, `del sys.modules['lvgl']`, chdir to `HERE` and import
  again (stock). This reuses the stock `.pyc`, drops 636 KB plus the compile spike, and a Rinkhals update
  that changes the binding automatically disables the tuned `.so`.
- Note: dlopen can't be undone. If the tuned `.so` loads but a later module-level step fails, the stock
  `.so` is loaded into the same process. That is harmless with cffi's RTLD_LOCAL default but untested.
  Prefer the digest pre-check over relying on import-time failure.

### 4. [Medium: verification gap] The ABI check covered layouts and names, not types. I closed the gap; one pre-existing hazard surfaced

The track compared export names, record sizes and offsets. That misses parameter/return *types*: an int vs
float swap keeps the same size and offset. I added:
- `cffi_dump.py`: on the printer, read-only, no `lv_init`. Dumps the installed binding's 345 typedefs,
  84 enums, 796 constants and 1,637 lib members.
- `sigcheck.py`: all 796 constants are `_Static_assert`ed against the tuned headers. **796/796 match.**
  The one apparent mismatch, `lv_style_const_prop_id_inv`, is an extern variable, not a compile-time
  constant.
- `abiclass.py` + `resolve.py`: for each of 1,563 functions, compares the hard-float register class (int32,
  int64, float, double, pointer, struct by value) of every parameter and return value, binding vs tuned
  headers. **Only 12 differ, and all are `lv_value_precise_t`:** the binding declares `int32_t`, the
  headers have `float` (`LV_USE_FLOAT 1`). Affected: `lv_arc_set/get_*angle*`, `lv_point_precise_set`,
  `lv_draw_arc_get_area`.
- Disassembly shows **stock has the same `float` ABI** (`lv_point_precise_set: vstr s0,[r0]`;
  `lv_arc_set_start_angle: vmov.f32 s16,s0`). So the tuned build matches stock exactly, and this is a
  pre-existing binding bug. The app calls none of these today. Any future use of arcs/precise points
  through this binding passes garbage on both builds.

Also verified:
- ELF: EABI5 hard-float, `Tag_ABI_VFP_args: VFP registers`, enum size int, NEON/VFPv4 D32. The CPU
  advertises `neon vfpv4 vfpd32`.
- `NEEDED` libstdc++.so.6 / libgcc_s.so.1 / libc.so.0. Every import resolves in the printer's own libraries
  (`-z defs` against the copied sysroot). New versus stock: `__aeabi_*`@GCC_3.5 from libgcc_s, plus `bcmp`
  and two GLIBCXX_3.4 symbols, all present.
- Tuned has a non-executable stack. Stock is `RWE`.
- Static stack frames: no growth that matters for the 32 KiB draw thread. The largest frames (tvg
  lzw/rle, LZ4) are equal to stock. The biggest growth is +592 B in `lv_bar_event` and +504 B in
  `tiny_ttf_draw_data_cache_create_cb`.

The two non-matching records (`lv_font_fmt_txt_glyph_dsc_t`, `lv_thread_sync_t`) match stock ARM, not the
cdef, and the app never instantiates them. I agree with the track.

**Fix (Codex):** add `cffi_dump.py`, `sigcheck.py`, `abiclass.py` and `resolve.py` (in this folder) to the
track's `check-build.sh`, and fail the build on any new mismatch outside the known 12 precise-value
functions. Record those 12 as a known binding bug.

### 5. [Medium: merge] Conflicts and overlap with the pipeline track

- **Textual conflict:** both `PATCH.diff`s rewrite `main.py` lines 15–18 (the `sys.path`/`import lvgl`
  block), so `patch -p1` of the second one fails. **Fix:** put the loader in a new module `lvgl_loader.py`
  that exports `lv` (finding 3's logic), and make `main.py` do `from lvgl_loader import lv`. The pipeline
  hunk then only adds its `from fbdev_180 …` / `from thumb_cache …` lines.
- **Double caching:** the pipeline's `ThumbnailCache` (2 MiB, display-size) already calls
  `lv_image_cache_drop` after rendering. With pipeline merged, the tuned library's built-in 2 MiB decoded
  cache mostly holds redundant data and only adds RSS, while the report's 45 % thumbnail gain mostly
  disappears. That is another reason to build with cache defaults 0 (finding 2.1).
- **Flush path:** the pipeline replaces fbdev's flush (direct `lv_draw_sw_rotate` into the mapped fb) and
  sets its own full-screen draw buffer with `display.set_buffers(...)`. That makes the track's
  `LV_LINUX_FBDEV_BUFFER_COUNT 1 / SIZE 480` change irrelevant, though harmless: the fbdev buffer allocated
  in `lv_linux_fbdev_set_file` stays untouched. The track's "rotation on" numbers include the stock
  two-pass rotate. With pipeline merged, the remaining tuned win is the NEON blend in rendering, roughly
  the track's "rotation off" figure: 22.5 → 12.9 ms CPU per full redraw, synthetic.
- The pipeline's CFFI types (`lv_layer_t`, `lv_draw_image_dsc_t`, `lv_image_dsc_t`, `lv_image_header_t`,
  `lv_area_t`, `lv_draw_buf_t`) are all among the 68 verified records. `lv_draw_sw_rotate` and
  `lv_draw_buf_width_to_stride` are exported with identical class signatures. No ABI interaction.
- The pipeline's `fb_rotate.so` (custom NEON) is not used by its candidate, so it doesn't interact.
- **Order:** merge pipeline first, which has the larger measured win (full flush 7.8 → 2.6 ms and touch
  latency). Then re-measure tuned vs stock on top of it, since the residual gain is what decides whether
  this is worth +RSS.

### 6. [Low/Medium: performance claim] Real, but it is NEON assembly, not the compiler, and text barely gains

- The track's own `synthetic1` compiler-only control (clang -O3, VFPv4-D16, no NEON, n = 1 process) was
  **slower than stock GCC**: full redraw 39.9 vs 33.1 ms, text 32.6 vs 25.2 ms.
- So the entire gain is `LV_USE_DRAW_SW_ASM_NEON`, and clang may be costing something in scalar paths
  (glyph rasterising, which is why the text scene gains only 9 % CPU).
- **Suggest (optional):** build with the same Buildroot GCC 11.4 that built stock
  (`-O2 -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard` + NEON asm). It likely keeps GCC's scalar
  code and gains NEON, and it removes the "different compiler than stock" risk class.
- Thumbnail "45 %" is mostly the decoded cache (the track says so too). Quote the renderer gain as
  full-redraw CPU −35 % (rotation on) / −43 % (rotation off), partial −16 %, text −9 %, thumbnails −4…7 %
  at equal cache.

- **Real-app interactions are unmeasured, by the track and by me.** The track measured only synthetic
  scenes; its real-app smoke stopped at Home. My sessions 2–5 didn't complete. The synthetic method is
  sound: 3 paired stock/tuned runs, alternating order, the same process settings, tight per-run median
  ranges, and every pair favouring tuned. But Python screen building (`render()` rebuilds whole screens)
  is the same in both builds, so the tab-switch gain will be well below 35 %.
  - **Fix/next step:** the integrator should run the shared bench
    `run-track.sh <track> <session> --abba --warm-cache --include artifacts/tuned --only tabs files hold`
    on top of the pipeline merge, or use my `walk2.sh` timer-handler hook, which logs every
    `lv.timer_handler()` call over 4 ms with wall and CPU time and per-step markers.
  - Before reusing `walk2.sh`, change its queue check to the lead's new polling rule: plain `cat`/`head`,
    no Python on the printer, at most one poll per 45 s, and stage only after taking the lock. My
    uptime ≥ 900 s guard also must not hold the queue head; the head must take the lock within 3 min.

### 7. [Low] Behavioural config changes worth knowing

- Asserts: `LV_USE_ASSERT_NULL/MALLOC 0`. The stock handler is `while(1);`, which **hangs** the UI forever
  without the supervisor noticing. With asserts off, the same bugs segfault and the supervisor restarts.
  That is arguably better, but only once finding 1 is fixed.
- Logging: `LV_LOG_LEVEL_NONE` drops LVGL warnings. The app registers no LVGL log callback, so nothing
  observable is lost today.
- Visual: max channel delta 4/255 on anti-aliased circle edges (spool icons), ≤3/255 elsewhere, from NEON
  rounding. Not visible: compare `results/walk1/crop_*.png`.

### 8. [Low] Reproducibility and licensing

- `build.sh` rebuilt the tuned `.so` from scratch (fresh cache, GitHub fetch, read-only sysroot copy from the
  printer) in **61 s**. At the track's cache path (private mount namespace) the result was
  **bit-identical** (sha256 `f0d806d4…501`). At another path it differs only through 7 embedded
  `__FILE__` strings (thorvg rapidjson, stb asserts). **Fix:** add
  `-ffile-prefix-map=$LVGL_WORK=/lvgl` to `flags` in `compile_lvgl.py`.
- Not pinned: the clang-18/lld-18 package versions (record `clang-18 --version` in the results) and the
  printer as sysroot source (record the sysroot tarball's sha256s; the `.complete` marker skips any
  re-check).
- Licensing:
  - LVGL is MIT, and `LICENCE.txt` ships beside the `.so`, which is fine.
  - The `.so` also contains ThorVG (MIT), LodePNG (zlib), stb_truetype (MIT/PD) and **LZ4 (BSD-2, which
    requires reproducing its notice)**. Add a `THIRD_PARTY_NOTICES.txt` from `lvgl-src/src/libs/*/LICENSE*`.
  - The private copy of Rinkhals' `__init__.py` is Rinkhals code (check Rinkhals' license before any
    redistribution). Finding 3's chdir approach avoids copying it at all.

## What I ran

| Check | Evidence |
|---|---|
| lv_conf diff (pinned port config → tuned) | `confdiff.sh` → `confdiff.txt` (only DRAW_SW_ASM, log level, 2 asserts, cache sizes, BMP/TJPGD/BARCODE/THEME_MONO/demos, glyph cache, fbdev buffers) |
| Binding constants / function classes vs tuned headers | `cffi_dump.json`, `sigcheck.py`, `abiclass.py`, `resolve.py`, `abiclass-tuned.txt` |
| Stock float ABI | `float.sh` → `float.txt` |
| ELF phdrs / imports | `phdr.sh` → `phdr.txt` |
| Stack frames | `frames.py`, `frames.txt` |
| Rebuild | `rebuild/run.sh`, `rebuild/run2.sh`, `rebuild/run.log` |
| Full-app walk, tuned vs stock, 19 steps | `walk.sh`, `results/walk1/` (PNGs per step, `mem.tsv`, logs), `pixdiff.py`, `crops.py` |
| Memory/timing sessions | `walk2.sh` (hooked copy), `results/walk2-aborted/` (floor in stock arm), `results/walk3-aborted/` (foreign `python main.py` after stop), `results/walk4-invalid-reboot/` (no app ran), `walk5.out` (withdrawn) |

## Panel incidents (my own process)

- **walk4.** During the lead's reboot my waiter found no queue file and a free lock, so it took the lock at
  17:32:38 (boot + ~50 s) and ran `app.sh stop` while the deployed supervisor was still coming up.
  - No test app, touches or POSTs ran: the `/tmp` tools and staging were gone after the reboot.
  - The script's restore started the deployed app. I verified afterwards one deployed `main.py` (pid 1973),
    K3SysUi in state T, and the lock released.
  - The lead later reported that the app had come up on its own.
- **walk5.** My hardened waiter, which needed uptime ≥ 900 s and my line at the head, then sat at the queue
  head for over 3 min after the lead's next clean reboot, blocking others. I withdrew it.
- **Both.** My waiter polled with `python -c` over SSH every 30 s, which the lead has since banned.
- **Final state.** No lock held, no queue line, `/tmp/review-lvglbuild` and `/useremain/tmp/review-lvglbuild`
  removed, and the unused bench staging copy `perf/review-lvglbuild/` deleted. Walk3 (17:28:55) found **one stray
  `python main.py` (pid 2145, RN) still running right after `app.sh stop`**, not mine. The lead may want to
  check which track leaves app copies running across `app.sh stop`.

## Fix list for a Codex agent (in order)

1. `kobra-ui.sh`: sticky `.lvgl-stock` marker on the first signal exit (`rc >= 128`). `main.py`: honour it
   like `KOBRA_LVGL_STOCK=1`. The deploy step deletes it. (Finding 1)
2. Pin and check the tuned `.so` digest before use, and catch `Exception` (not only ImportError/OSError) on
   the tuned import. Log the fallback reason after `basicConfig`, and always log the chosen library path.
   (Findings 1 and 3)
3. Prefer the cwd-load design: ship only the `.so`, use the stock binding plus its `.pyc`, and gate on the
   stock binding sha256 `158aa37f…dc2a8`. Otherwise ship a printer-compiled `.pyc` for the private binding.
   (Findings 2 and 3)
4. `compile_lvgl.py`: drop the `LV_CACHE_DEF_SIZE` / `LV_IMAGE_HEADER_CACHE_DEF_CNT` changes (keep stock
   0/0) and add `-ffile-prefix-map=<work>=/lvgl`. Rebuild, then re-run `check-build.sh` plus this review's
   `sigcheck.py`, `abiclass.py` and `resolve.py`. Expect only the 12 known `lv_value_precise_t` functions.
   (Findings 2, 4 and 8)
5. Move the loader into `lvgl_loader.py` so the pipeline patch merges cleanly. Merge pipeline first.
   (Finding 5)
6. Re-measure on the merged app, back to back and interleaved, in one panel slot: tab switch, Files page and
   Stop hold, plus warm-`.pyc` VmRSS and MemAvailable. Go default-on only if RSS ≤ stock + 2 MiB and the
   tab/Files trigger→settle times improve beyond run-to-run noise. (Findings 2 and 6)
7. Optional: try Buildroot GCC 11.4 + NEON asm. Add `THIRD_PARTY_NOTICES.txt` (LZ4 BSD-2 etc.).
   (Findings 6 and 8)
