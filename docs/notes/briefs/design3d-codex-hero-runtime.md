# Codex brief: Kobra panel 3D hero — measure frame formats, then build the hero runtime widget

You are a senior embedded/graphics engineer doing production work for the DESIGN LEAD (Claude Opus) of the 3D
printer hero on the Home screen of a custom touchscreen app for an Anycubic Kobra S1 Combo 3D printer. The design
lead owns every look/behaviour decision below; you own a correct, fast, measured implementation. If a design
decision below is impossible on this hardware, say so with numbers in your report and implement the closest thing.

## Read first (all of them)
- `/home/z/kobra/scratch/perf/BRIEF-COMMON.md` — machine (Windows + WSL), printer access, **shared panel lock
  protocol, fake Moonraker harness, safety rules**. Follow it exactly. Your track name for locks / printer dirs is
  `design3d` (printer dirs `/tmp/design3d/`, optional `/useremain/tmp/design3d/`; clean up after).
- `/home/z/kobra/scratch/perf/bench/README.md` — measurement tools (perfmon, fbprobe, run-track.sh) you may reuse.
- `/home/z/kobra/scratch/perf/pipeline/REPORT.md` (display pipeline facts: XRGB8888 fb, PARTIAL draw buffers,
  software 180° rotation through a temp buffer) and, if present, `/home/z/kobra/scratch/perf/motion/REPORT.md`
  (MOTION TOKENS: easing curves/durations — use them for settle/flick/turn easing when they exist).
- `/home/z/kobra/scratch/design3d/main.py` (the app copy you patch; ~1800 lines; read `App.__init__`, `render`,
  `tick`, `run`, `rail`, `topbar`, `strip`, `scr_home`, helpers `box/text/tap/button/spool`) and
  `/home/z/kobra/scratch/rk/files_3-rinkhals_opt_rinkhals_ui_lvgl___init__.py` (the cffi LVGL 9 binding: how
  structs like `lv.image_dsc_t`, `lv.point`, `lv.area` are created, how pointers/buffers are passed).
- Do NOT edit `/home/z/kobra/project/app/`, the deployed app on the printer, or other tracks' folders
  (`scratch/perf/*`). Work only in `/home/z/kobra/scratch/design3d/` (Windows path
  `C:\Users\<user>\kobra-s1\scratch\design3d\`). Never write to `/home/z/kobra/project/`.

## Hardware facts
Single-core Cortex-A7 (BogoMIPS 48), no GPU, ~70 MB RAM available (app itself ~46 MB RSS), 5 GB free flash on
`/useremain`. Panel 800×480 XRGB8888, mounted upside down → app uses `disp.set_rotation(lv.DISPLAY_ROTATION._180)`
(software rotation). LVGL 9 via Python cffi binding, lodepng PNG decoder enabled. Panel screenshots of the
running app show full 8-bit channels (254 levels), so the build renders in 32-bit colour (verify
`lv.COLOR_DEPTH` / draw-buffer format and state it).

## Part 1 — measure (write `RUNTIME-REPORT.md` section 1 before you build Part 2)
Test material: `/home/z/kobra/project/model3d/device/kobra_combo/light_on/f000..f047.png` (304×404 RGB on black)
and `.../spool/s{1..4}_fNNN.png` (RGBA white+alpha masks; positions unknown, place them roughly over the top unit
around x 60..250, y 20..110 — only cost matters). **Pad every frame to 320×428** (black) — that is the final hero
frame size. Write a converter `tools/pack_frames.py` (WSL python3 + Pillow + numpy) producing every format below.

On the panel (lock held, normal app stopped, a standalone LVGL test script that sets up the display exactly like
`App.__init__` — fbdev, rotation 180, same draw buffers — with a black screen and one 320×428 image object at
screen (104, 52)), measure for each format: per-frame load/decode ms (median, p90), draw+flush ms of the
invalidated 320×428 rect (`lv.refr_now`), achievable fps stepping through frames continuously for 4 s, process CPU
%, RSS (VmRSS) before/after/peak, and bytes on flash for 72 frames:
1. PNG via `image.set_src('A:/path.png')` or a path (lodepng decode at draw time; check whether LVGL's image cache
   keeps decoded frames and how much RAM that costs — the cache must not grow unbounded).
2. Raw **XRGB8888** (or ARGB8888 with alpha 255) file → `f.readinto()` a preallocated buffer → an
   `lv.image_dsc_t` pointing at it (header cf/w/h/stride, data_size, data) → `image.set_src(dsc)`. Find the correct
   way to swap pixel data each frame without stale caches (`lv.image_cache_drop`, re-set src, double-buffering two
   dscs, `image.invalidate()`), and prove it shows the right pixels (screenshot, compare to source).
3. Raw **RGB565**, pre-dithered offline (Floyd–Steinberg or blue-noise in the converter) — same loader.
4. Raw **RGB888**.
5. **zlib-compressed** raw XRGB8888 and RGB565 (Python `zlib.decompress` on the printer): decompress ms + ratio.
6. Warm (page-cached) vs cold file reads (`sync; echo 3 > /proc/sys/vm/drop_caches` is OK a few times).
7. Spool tint overlays: 4 small mask images drawn over the frame with `image_recolor` = slot colour,
   `image_recolor_opa` 255, `blend_mode = lv.BLEND_MODE.ADDITIVE`; try A8 and ARGB8888 masks. Does ADDITIVE work in
   this build (screenshot proof that white+additive brightens, black stays black)? Extra ms per frame?
8. One combined number: steady fps and CPU while scrubbing frames as fast as possible with the winning format
   (+ 4 masks), and the touch-to-flush latency of a tap elsewhere on screen while scrubbing/auto-rotating
   (other UI must stay responsive).
Also note: RSS of the app with the hero idle vs. animating, and whether `/tmp` (tmpfs = RAM!) must be avoided for
frame storage (yes — frames must live on `/useremain`).

**Choose the format** by: crisp 1:1 pixels (no visible banding; RGB565 only if its dithered result is visually
indistinguishable at 1:1 on a panel screenshot — judge dark gradients), ≥ 25 fps scrubbing if at all possible,
RSS growth ≤ 6 MB for the hero, assets on flash ≤ ~40 MB for 72 frames × 2 light variants (state the size).
Write the measurements table + choice + reasoning into `/home/z/kobra/scratch/design3d/RUNTIME-REPORT.md` section 1
(also put scripts + raw logs in `scratch/design3d/perf/`). Then continue to Part 2 without waiting.

## Part 2 — `hero3d.py` + Home patch (design lead's spec)
Deliver `scratch/design3d/hero3d.py` (self-contained module, no new deps) and `scratch/design3d/main.py` patched
minimally, plus `scratch/design3d/PATCH.diff` = `diff -u` with header paths `--- a/main.py` / `+++ b/main.py`
against `scratch/design3d/baseline/main.py`.

Asset layout (the design lead will deliver final renders in exactly this layout; until then use your packed test
frames): a directory `kobra_combo/` with `manifest.json` (fields as in
`/home/z/kobra/project/model3d/blender/render_device.py` `main()` — width, height, frame_count, step_deg,
frames[i].spool_masks{slot: {file,x,y,w,h}} — plus a new `"format"` field naming your raw format), `light_on/`,
`light_off/`, `spool/`. Frame 0 = rest (hero 3/4 view); frame i = rest + 5°·i, 72 frames, full 360°. The module
must read the manifest so frame count/size can change (the lead may ship 320×428 or a slightly different size).
On the printer the app will find it at `<app dir>/hero/kobra_combo/` (env `KOBRA_HERO_DIR` overrides).

Behaviour:
- `Hero3D` object lives on the App (persists across screen rebuilds: `render()` deletes and rebuilds the whole
  screen on many state changes). `attach(parent, x, y)` creates its LVGL objects in the new screen at the
  **current** angle (no replay of any intro, no flash, no blank frame); `detach()` when the screen goes away
  (stop timers, drop references; LVGL deletes children with the screen).
- **Rest** on frame 0. First frame is loaded synchronously before the screen is shown — no pop-in, no layout
  jump. If assets are missing/corrupt: `Hero3D.ok == False` and Home falls back to the old layout (log once).
- **Swipe to rotate**: the hero object is clickable and takes the drag; horizontal finger movement scrubs frames
  following the finger (about 1 frame per 5 px; finger right → model turns as if pushed by the finger);
  vertical drags still rotate (use dx only) and must never scroll or press anything else. A press that starts on
  the hero never triggers any other button; taps elsewhere on Home keep working while the hero animates.
  Tap without movement on the hero: no action.
- **Flick momentum** on release: velocity from the last ~80 ms of the drag, exponential decay (time constant
  ~0.35 s or the motion track's token), then settle to the nearest whole frame; cap the spin at ~1.5 turns.
- **Return home**: 6 s after the last interaction, if the model isn't at rest, ease back to frame 0 the short
  way round (duration ∝ distance, ~0.9 s for 180°, ease-in-out; motion token if available).
- **Intro turn**: on the first time Home is shown after app start and after waking from dim, one smooth 360°
  turn ending on frame 0, ~3.2 s, ease-in-out (cubic), skipping frames as needed to keep real time (never run
  slow-motion). Any touch anywhere on the screen stops it immediately (settle to nearest frame quickly).
- **Never animate** while the screen is dimmed, while not on Home, or while a print is active; stop every
  timer when idle (zero CPU at rest). Only the hero rectangle is invalidated per frame.
- **Light variant** follows the chamber light (`App.moon.light`): on/off switches the frame set at the current
  angle on the next frame (no animation needed; a 150 ms crossfade only if it costs < 2 ms/frame).
- **Spool tint** from live slots (`App.gates()` → list of `{'c': rgb int, 'ok': bool}` for slots 1..4): loaded
  slot = additive tint mask in its colour; empty slot (`ok` False) = no mask (bay shows the dark spool of the base
  frame). Colours change without rebuilding: update recolor styles in place.
- Time-based animation (monotonic clock), frame = round(angle/step) mod N; drive it with one `lv.timer` created
  only while animating (period ~16–33 ms; it may skip frames when the CPU is slow).
- Decode/cache: whatever Part 1 picked; RSS must stay bounded (a small ring of buffers; no per-frame garbage
  that fragments the heap — reuse buffers). If you prefetch neighbours, do it without blocking input.

Home layout (design lead's decision; implement in `scr_home` when `hero.ok`): hero frame at screen (104, 52),
size from the manifest (320×428 target; its black background merges with the true-black screen — no card,
no border). Right column x = 440 … 782 (342 wide): top bar unchanged; "Last print / newest file" card at
y 64 (thumbnail + name + one line of meta, like today, but in this narrower column), the Print / Print again
button below it (keep the same callbacks and the `pk == 'start'` / printing variants), then the 4 slot cards as a
2×2 grid at the bottom (y ≈ 312 … 464, each ~164×72, reuse `strip()` look: spool icon + material + colour name,
tap → Filament screen with that slot selected). Drop the two small "other recent files" cards and the All files
button from Home in this variant (the rail has Files). Keep all existing behaviours for printing/pending states.
If `hero.ok` is False, keep the old Home exactly.

## Test on the panel (lock protocol!)
Run your patched copy against the fake Moonraker (:7199) per BRIEF-COMMON with the packed test frames copied to
`/useremain/tmp/design3d/hero/kobra_combo/` (set `KOBRA_HERO_DIR`). Inject touches/swipes (write a richer swipe
injector in your folder if `ktouch.py` can't do multi-point drags; read `scratch/ktouch.py` and
`scratch/perf/motion/swipe.py`). Verify: rest frame, swipe scrub (screenshots mid-drag), flick + settle, return
home, intro turn, light on/off switch (toggle the light via the **fake** proxy overlay `/tmp/fake.json`
`{"status": {...}}` if possible; the real light toggle on :7125 is allowed only if toggled back), empty slot,
taps on the right column still work during animation, no tracebacks in your app log. Screenshots:
`bash /home/z/kobra/scratch/kdev.sh shot design3d-NAME` (lands in `scratch/shots-app/`). Measure with the bench
profiler if useful: scrub fps, CPU, RSS idle/animating, tap latency while animating.
Hold the lock ≤ 10 min per session, ≥ 3 min gap, always restore the normal app and release (6 agents share it).

## Deliverables (in `/home/z/kobra/scratch/design3d/`)
`hero3d.py`, patched `main.py`, `PATCH.diff`, `tools/pack_frames.py` (input: a directory of 16-bit or 8-bit
PNG frames + spool masks + manifest → the device asset dir in the chosen format; it must NOT re-dither or
resample frames that are already final 8-bit — the lead does the final downsample/dither upstream; only RGB565
needs its own dithering), `perf/` scripts + logs, `RUNTIME-REPORT.md` sections 1 (formats) and 2 (widget: design,
measured fps/CPU/RSS/latency, screenshots list, known issues). Final message: chosen format with numbers, paths,
what you verified on the panel, open issues. No git commits, no secrets in files.
