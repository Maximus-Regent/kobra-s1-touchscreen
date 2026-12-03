# Review of the `bench` track (measurement toolkit + baseline)

Reviewer: independent review sub-agent, 2026-12-02. Report-only: no bench, project, or deployed files were changed.
Material reviewed: `perf/bench/` (README, BASELINE, REPORT, PATCH.diff, perfmon.py, bench_app.py, fbprobe.py,
scenarios.py, summarize.py, panel-run.sh, run-track.sh, verify.sh, fakemoon.py, results/baseline2 and baseline6),
plus `perf/baseline/` and BRIEF-COMMON.md (including the 15:25 rule "Test copies must not impersonate the
deployed app"). Analysis scripts I used are in this folder (`analyze.py`, `quant.py`). Reproduction: see §R.

## Verdict: **usable with caveats** (fix S1 and S2 before the next panel session)

The plumbing works. Every action got a response, the lock and queue handling is careful, the fake proxy holds, the
patch costs nothing when the flag is unset, and the in-app trace is accurate and well structured. But:
- Two safety gaps would let injected touches or app traffic reach the real printer in plausible failure cases
  (S1 and S2).
- The headline navigation numbers are not comparable between sessions. Two sessions of the identical baseline
  differ by about 2× (M1).
- Short latencies are quantized to the 8.33 ms sample grid (M2).
- Several summary columns can be misread or gamed (M3 and M4).

Until M1 is fixed, a track must compare against a baseline session run back to back with its own, not against
BASELINE.md.

---

## Safety and robustness (ranked)

### S1 (critical): touch injection is not tied to the bench app actually holding the touchscreen grab
- **Evidence.** At 15:22:32 and 15:22:47 today, `/tmp/kobra-ui.out` shows two deployed supervisors taking over
  15 s apart, then `lv_evdev_grab_device: ioctl EVIOCGRAB(1) failed: Device or resource busy`. I saw two deployed
  `python main.py` processes at the same time: PID 3162 (parent 1, an orphan) and PID 3307 (supervised).
  MemAvailable was 59.6–61 MiB. The lead traced this to test copies writing `/tmp/kobra-ui-app.pid`. It was not
  caused by bench tooling. The bench has no defence against it, though:
  - `panel-run.sh` stops the app with `app.sh stop`, which only kills the PIDs named in the pid files.
    `check_normal` only looks at the PID in `/tmp/kobra-ui-app.pid`.
  - `require_bench_app()` (fbprobe.py:208) checks the PID, cwd, and environment of the bench app. It never checks
    that this app owns the evdev grab, or that no other app is reading the device.
- **Failure scenario.** An orphaned deployed app survives `app.sh stop` and keeps its EVIOCGRAB. The bench app's
  grab fails with only a warning. Every scripted tap then goes to the orphan, which talks to the **real**
  Moonraker on :7125 and shows the real (idle) printer:
  - rail taps
  - Files next/previous
  - (520,426) and (400,309)
  - two 700 ms holds at (722,425)

  On Files or other screens these coordinates can land on real buttons. The fake-POST check only looks at the
  fake proxy's log, so the run would even report "zero command requests".
- A related case: if the bench app dies mid-suite, `scenarios.py` keeps injecting for up to 420 s. With no grab
  in place, the events queue in the other readers' evdev buffers, including the SIGSTOPped K3SysUi. They would
  be replayed as stale taps when it resumes.
- **Fix (panel-run.sh plus scenarios.py):**
  1. After `app.sh stop`, scan `/proc/[0-9]*`. Abort, and keep the lock with a message to the lead, if:
     - any `python` process still has cwd `/useremain/home/rinkhals/apps/90-kobra-ui`, or
     - any process other than K3SysUi has `/dev/input/event0` open (`readlink /proc/*/fd/*`).
  2. After `app.ready`, run the same scan. Require that the only openers of `event0` are K3SysUi and the bench app
     PID. Also fail if `app.out`/`app.log` contains `EVIOCGRAB`.
  3. In `scenarios.py`, before every `phase()`, call `os.kill(pid, 0)` and re-check that `/proc/<pid>/fd` still
     links to `/dev/input/event0`. Abort the suite (no more writes) if either fails.
  4. Optional extra check: open `event0` read-only in scenarios and try `ioctl(EVIOCGRAB, 1)`. It must fail with
     EBUSY. If it succeeds, nobody holds the grab: release it at once with `ioctl(EVIOCGRAB, 0)` and abort.

### S2 (high): nothing blocks the app's own traffic to :7125; only `moon.BASE` is checked
- `bench_app.py:172` checks only `moon.BASE == KOBRA_MOONRAKER`. Every track ships its own `moon.py`. Moving
  Moonraker traffic to a websocket on `ws://127.0.0.1:7125/websocket`, or adding any direct URL, is a natural
  performance change, and it would bypass the fake proxy completely. Tap coordinates are fixed to the baseline
  layout, so on a changed layout a scripted tap can hit a command button.
- **Fix:** in `bench_app.py`, before `import main`, wrap `socket.socket.connect`, `connect_ex`, and
  `socket.create_connection`. Raise, and log to `app.out`, for any TCP destination port other than 7199 on
  127.0.0.1/localhost, or at least for port 7125. The fake proxy is a separate process and is unaffected. Add a
  `verify.sh` assertion that `urlopen('http://127.0.0.1:7125/...')` raises under the launcher.

### S3 (high): the restore path can create the orphan, and the bench cannot detect one
- `cleanup()` runs `start_normal || start_normal`. Each attempt runs `app.sh start` (which first runs
  `kill_app`) and waits 35 s. The supervisor sleeps at least 10 s, then starts Python, LVGL, and fonts, and only
  then writes the pid file. On a loaded system that can take longer than 35 s. The second `app.sh start` then
  kills the first supervisor by its pid file, but its `python main.py` child has not written its pid file yet,
  so it is orphaned. That produces two deployed apps, the same state seen today.
- `check_normal` returns success as soon as the pid-file process looks right. It never confirms that exactly one
  exists.
- **Fixes:**
  - Call `app.sh start` once and wait up to 90 s.
  - Then require exactly one process with cwd equal to the deployed directory whose cmdline contains
    `python main.py`. This is the lead's new rule; panel-run.sh does not do it yet.
  - If the count is not 1, don't start again. Leave the lock in place with the owner text
    `BROKEN <track> <ts> <reason>`, and print a message for the lead.
- **Related:** after a failed restore, `cleanup()` still deletes the lock (lines 126–148), so the next track's
  session starts on a broken panel. Keep the lock in that case.

### S4 (lead's question): do bench runs impersonate the deployed app?
- **pid file:** handled. `bench_app.py` imports `main` as a module, so `main.py`'s `__main__` block (which writes
  `/tmp/kobra-ui-app.pid`) never runs. The bench writes its PID to `<session>/app.pid` instead.
- **log:** handled. `/tmp/kobra-ui.log` is redirected to `<session>/app.log`, but only when the filename matches
  that exact string.
- **Not handled:** a track whose copy writes the deployed pid or log path anywhere else (in `App.__init__`, or a
  renamed log) is not caught, and nothing verifies "exactly one deployed main.py" after restore (S3).
- **Fixes:**
  - In `bench_app.py`, wrap `builtins.open`. Raise on any write-mode open of `/tmp/kobra-ui-app.pid`,
    `/tmp/kobra-ui.pid`, or `/tmp/kobra-ui.log*`, so the run fails loudly.
  - Add the one-instance check from S3, both before taking the lock and after restore.
- For my own run I followed the new rule literally: `perf/review-bench/main.py` is the baseline with only those
  two string constants changed. Under bench_app this behaves identically.

### S5 (medium): queue and lock edge cases
- An empty but existing `/tmp/panel.next` makes `check_queue` exit 75 ("reserved for the reservation queue")
  forever, and `--wait` then spins without end. Treat an empty file as absent.
- `sed -i 1d` is a read-then-rename, so an `echo >>` that runs at the same moment can be lost. This is inherent
  to the protocol. Doing the append and delete under `flock` (BusyBox has it) or a `mkdir` mutex would close it.
- When the second `check_queue` fails after `mkdir lock`, `cleanup()` still writes `last-release`. The track then
  serves a 3-minute cooldown although it never ran. This is minor.

### S6 (low): cleanup and memory
- Nothing ever deletes:
  - `/tmp/<track>/` (sources and `.bench`, about 150 KB of RAM per track)
  - `/useremain/tmp/<track>/bench-{results,logs,cache,assets}`

  Add `run-track.sh TRACK --clean`, which removes `/tmp/TRACK` and the flash `bench-*` directories after copying
  the results.
- **Memory:** the bench adds the fake proxy (11 MiB RSS) and the sampler (13 MiB RSS) on top of the app. The
  baseline6 minimum was 65.1 MiB, close to the 60 MiB floor. The 70 MiB preflight, the 2 s watchdog, and the
  abort at 60 MiB are appropriate. Since today's orphan pushed the idle system to about 61 MiB, the preflight is
  doing its job; keep it.

## Measurement validity (ranked)

### M1 (high): numbers are not comparable between sessions, and the baseline was taken right after a reboot
- **Evidence:** the same baseline app, the same tools, two sessions:

  | Session | Tabs up→FB (median) | Files up→FB (median) |
  |---|---:|---:|
  | baseline2 | 219 ms | 170 ms |
  | baseline6 | 524 ms | 357 ms |

  The REPORT puts this down to pacing, but baseline6's provenance shows load averages of `12.13 7.09 2.99`: the
  1-minute figure was climbing, so the run started minutes after the scheduled reboot. Within baseline6, the
  full-screen frames all flushed 384,000 px in one chunk with flush times of about 7–15 ms, yet their wall times
  range from **38.9 to 491.9 ms**. That spread is CPU contention, not app work.
- **Why the contention matters:** the app runs at `nice 10`, as it does in production. It competes with:
  - `gklib` at nice −5
  - `kworker…uvcvideo` at nice −20 (the camera)
  - `mjpg_streamer`
  - Moonraker's `python`

  My `/proc/stat` samples show the system about 50% busy with the normal app idle, and 100% busy while another
  track was building. Load average is useless here: 11 tasks are permanently in D state, so it reads about 12
  even when the system is idle. `/proc/<pid>/schedstat` does not exist on this kernel.
- **Fixes:**
  1. **perfmon:** also record `time.thread_time_ns()` deltas for `frame`, `render`, `tick`, and `handler` (CPU
     time of the main thread). Report CPU ms alongside wall ms. CPU ms is what a track can actually change, and
     it barely depends on background load.
  2. **scenarios.py:** for every phase, store the `/proc/stat` deltas (system idle %) and the CPU of the top
     competitors, read from `/proc/<pid>/stat` for gklib, mjpg_streamer, and moonraker. **summarize.py:** print
     system idle % per scenario.
  3. **panel-run.sh:** write `/proc/uptime` into the provenance file. Refuse to run below 15 min uptime, or mark
     the session `UNSTABLE`.
  4. **README:** require an A/B protocol. Each claim is a baseline session (`--baseline`) and a track session
     taken back to back, in A-B-B-A order where time allows, with identical flags. Report the difference between
     the pairs, not the difference against BASELINE.md.
  5. Re-record BASELINE.md as at least two sessions on a settled system, and give the spread.

### M2 (high): touch→framebuffer latency is quantized to the 8.33 ms sample grid and biased upward
- **Evidence:** `quant.py` on baseline6. Input frames are written at `start + 150 ms` (18 sample periods), on the
  same grid the samples use. Every measured down→first-change latency is an integer number of periods:
  - hold: 8.01, 8.00, and 5.00 periods (66.7, 66.7, 41.7 ms)
  - swipe: 6.00, 6.99, and 5.00 periods
  - dialog close: 4.03, 3.03, and 5.03 periods
  - tabs: 47.02, 43.49, 101.02 periods, and so on

  The true value is always rounded **up** by 0 to 8.3 ms. With 3 samples per scenario, the hold "66.7 / 66.7"
  is two identical grid values, not a measurement of spread. Any improvement under about 8 ms cannot show up,
  and a 1-period shift can show up for no real reason.
- **Fixes:**
  - Dither the input time. In `capture()`, set
    `first_input = now + delay + random.uniform(0, period)`.
  - When `perf.csv` exists, also compute the exact latency in summarize.py: input stamp → `first_flush` of the
    first frame after it whose flushed area meets the ROI. This needs the flush rectangles. Record the union
    bounding box per frame: `min(x1)`, `min(y1)`, `max(x2)`, `max(y2)` in `on_event`.
  - For small ROIs (hold/Stop, 145×58), sample at 240–300 Hz.
  - Print the resolution (±1 sample period) under the table.

### M3 (medium-high): some columns are misleading or depend on the window length
- **Visible FPS / LVGL FPS** for `tabs`, `files`, `dialog`, and `live`: frames divided by a fixed active window
  of up to 3 s. BASELINE's "Rail tabs: 0.4 FPS" is a count of frames per action, not a smoothness figure.
  - A track that adds a 300 ms animated transition would "improve" it by 10×.
  - A track that makes the switch faster would not change it at all.
- **Frame ms med/p95** for tabs mixes tiny press-highlight frames with full-screen rebuilds. The median of 40.4 ms
  describes neither.
- **App CPU %** is divided by the full phase, including idle time after the action, so it changes with
  `--navigation-seconds`.
- **Fixes in summarize.py:**
  - For discrete actions, report:
    - latency: first change, plus "complete", see M4
    - CPU ms per action: `cpu_ticks` delta divided by the number of actions
    - full-frame draw ms for frames with at least 50% of the screen's pixels, separately from partial frames
  - Report FPS only for continuous motion: hold, swipe, and any future animation. Compute it over
    [first change, last change], and add the p95 and maximum frame interval. A hitch of up to 194 ms during the
    baseline6 swipe is hidden in "17.9 FPS".
  - Drop the FPS column for tabs, files, and live from BASELINE.md, or label it "frames per action".

### M4 (medium): "first change" is not "screen ready", and tracks can game it
- In the baseline, first change is a fair stand-in for "ready". Each full-screen frame is drawn into one buffer
  and flushed as one chunk, so the first sampled change matches that frame's `REFR_READY` within a few ms. My
  analysis lined up up→first change with up→REFR_READY of the full frame (median 524 vs 550 ms, per phase within
  0–31 ms).
- That stops being true once a track adds any of these:
  - press feedback inside the content ROI
  - a transition or skeleton screen
  - partial or chunked rendering
  - a smaller draw buffer

  Each of them makes "first change" fast without making the screen ready any sooner.
- **Fix:** also report **settle latency**: the last ROI change before ≥250 ms of quiet, measured externally.
  When instrumented, also report input → `REFR_READY` of the first frame after the `render` row for the expected
  view. README and BASELINE should name "complete" as the navigation metric. "First response" is still useful as
  the press-feedback metric.

### M5 (medium): external-only mode has no baseline and no frame metric
- `--external-only` was never run on the panel; the REPORT says it was only checked in WSL. Without `perf.csv`,
  the summary only offers "FB changes/s", which counts flush chunks: 7–8 per live update. The `lvglbuild` and
  `pipeline` tracks are the likeliest to need this mode, and they would have nothing to compare against.
- **Fixes:**
  - Record a baseline session in `--external-only` mode. Comparing it with an instrumented session also measures
    perfmon's own overhead, which nobody has quantified.
  - In external-only mode, report frame-level figures by merging changes closer than 1 sample period into one
    update.

### M6 (medium): 120 Hz sampling cannot verify 60 FPS
- The 16.7 ms frame period is only 2 samples long, and sample gaps reach a maximum of 27.7 ms (p95 9.1 ms).
  Neighbouring frames merge, and `correlate()` silently undercounts "visible" frames. That direction is
  conservative, but it would hide a real 60 FPS improvement.
- **Fixes:**
  - Use ≥240 Hz on hold and swipe ROIs; they are narrow, so this is cheap.
  - Report `missed = LVGL frames in window − visible frames` in addition to "unmatched".

### M7 (medium): sampler overhead is real, so only identical sampler settings are comparable
- The sampler runs at nice 0 and uses 5.4–7.8% of the single core: about 0.64 ms per sample at 120 Hz. It
  pre-empts the nice-10 app. That was 11.4% in the full-row baseline2 run, compared with 2.2% for the app at idle.
  It inflates absolute wall times by a few percent and adds wake-up jitter. That is acceptable *if* every
  compared session uses the same `--hz`, `--rows`, `--full-rows` and the same ROIs.
- **Fix:** add a `compare.py A B` that refuses mismatched settings and prints deltas per metric with both sessions'
  system-idle %. The README should point to it, not to by-eye comparison with BASELINE.md.

### M8 (medium): thumbnail cache state differs between tracks
- Each track gets its own empty `/useremain/tmp/<track>/bench-cache`. Its first session therefore extracts
  thumbnails from the `.gcode.3mf` zips while the Files phases run. The bench track's baseline6 ran with a cache
  warmed by its earlier sessions.
- **Fixes:**
  - Add an unmeasured warm-up pass that visits Files pages 1–2 before measuring.
  - Or seed `bench-cache` by copying the deployed `cache/` on flash (a read-only source).
  - Record the cache file count in the provenance file.

### M9 (low): smaller points
- The `p95` reported is the maximum for n < 20. That is documented; also print n.
- `tick_inc(int((now-last)*1000))` in the app drops the fractional milliseconds on every loop, so LVGL's clock runs
  a few percent slow. The loop also always sleeps at least 10 ms. Both are app issues, not bench issues, but they
  belong under BASELINE's "where the time went" for the motion and render tracks, alongside the 33 ms refresh
  and input-read periods.
- fbprobe only checks fb geometry and pan (`0,0`) once, at start-up. A track that adds page flipping would be
  sampled from the wrong buffer without any warning. Re-read `pan` each phase and fail if it changes.

## Shipping the hook (PATCH.diff)
- **Zero-cost when unset: yes.** The hook runs one `os.environ.get` at start-up. Nothing is imported or wrapped
  unless `KOBRA_PERF == '1'`. `verify.sh` checks that `install()` returns None when the flag is unset. It is safe
  for the lead to keep.
- **Problems when the flag is set** (fix before shipping):
  1. If `perfmon.py` is missing or throws, `main.py` raises inside its `try`, re-raises, and exits with rc 1. The
     supervisor restarts it, and after 3 crashes in 60 s on an idle printer it **reboots into the stock screen**.
     Wrap the hook in `try/except Exception: log.exception('perf hook disabled')` and continue without it.
  2. `KOBRA_PERF_PATH` defaults to `perf.csv` in the current directory, which is the deployed app directory on
     flash, and the file is never capped. baseline6 wrote 138 KB in 113 s, about 4.4 MB per hour. Require an
     explicit path, or default to `/useremain/tmp/kobra-perf.csv`, and stop writing past about 5 MB.
  3. The hook path itself has never run on the device. bench_app installs perfmon itself, and `verify.sh` only
     tests the unset case. Do one short on-device run of the patched `main.py`, started directly with
     `KOBRA_PERF=1`, under the lock, against the fake proxy.
- **Overhead when enabled:** 6 Python callbacks per refresh plus 2 per flush chunk, and a file write inside
  `timer_handler` once a second. Fine for a profiler, but unmeasured. See M5.

## Usability for other tracks
- **U1:** ROIs and tap points are hard-coded to the baseline layout (`scenarios.py:16–22`). A track that moves a
  control gets "no sampled response", or taps a different button. Allow overrides with
  `--scenario-file PATH.json` (staged with `--include`), covering ROIs, points, and hold times, and record it in
  the provenance file.
- **U2:** there is no way to add a gesture such as list scrolling or a transition animation (BASELINE's "swipe"
  is a slide off the Stop button, not a scroll). The README's ad hoc `fbprobe.py --touch` needs "an active
  session", but `panel-run.sh` tears down the session as soon as the suite ends, so ad hoc touch measurement
  is effectively impossible. Add either custom gesture entries to the scenario file, or a
  `--hold-open SECONDS` mode that keeps the app and lock up (still within the 10 min limit) for fbprobe calls.
- **U3:** the README says to call `monitor.attach(display)` "with the object returned by `install()`", but under
  bench_app that object is discarded. Tell tracks to use `main.App._perf_monitor.attach(disp)`.
- **U4:** the README needs to cover:
  - the A/B protocol (M1)
  - the latency resolution (M2)
  - which metric to quote for which claim (complete latency for navigation; FPS and max gap for motion)
  - that `--baseline` results land in `perf/<track>/results/`
  - the `--clean` step (S6)
  - the new no-impersonation rule (S4)
- **U5:** the commands as written work from WSL; my run used them unchanged (§R). The banner "READY (WSL)" plus
  the three example commands are enough to start a run.

## What is good (keep)
- monotonic_ns on both sides, so app and probe timestamps share one clock. Touch stamps are taken right before
  the write.
- Correct MT-B frames, with rotation handled for both touch and framebuffer.
- Lock ownership is checked before removal. A `nohup` run survives an SSH drop and still restores. There is a
  420 s scenario alarm, a 3-minute cooldown, a memory and K3SysUi watchdog, and an allowlist proxy that 404s
  anything that is not a read.
- `bench_app` blocks `reboot` and `to_stock`. The preflight refuses to run if the real printer isn't idle. The
  "Expected view / page" check against `render` rows confirms that each tap did what it should.
- The in-app trace has enough data to decompose tab latency. Over 15 tab switches in baseline6 (medians):
  - release → `render` start: **21 ms** (indev period)
  - `App.render`: **142 ms**, range 78–1118 ms
  - the frame then starts immediately and draws the full screen in one chunk
  - so up→pixels is roughly **input + Python screen build + LVGL full draw**

  This breakdown should go into BASELINE's bottleneck list.

## §R Reproduction (session `rev1`, 15:28–15:30 EST)
- **Setup.**
  - Queued as `review-bench`. I took the lock at 1796243290 and the runner released it about 135 s later.
  - Command: `bash perf/bench/run-track.sh review-bench rev1 --wait`, run on a copy of the baseline with only
    the pid and log paths changed, per the lead's new rule. That copy is saved as
    `results/rev1/app-main.py`.
  - Default suite settings: 3 rounds, 120 Hz, 10 rows, 3 s navigation windows. Same flags as baseline6.
- **Outcome:**
  - every phase responded
  - every expected view and page was logged
  - `fake-posts.log` was empty
  - the runner restored deployed PID 1239
- **Memory:**
  - MemAvailable was 80.2 MiB before, **65.9 MiB at its lowest** in `health.tsv` (67.1 MiB in my own 20 s
    watcher), and 79.5 MiB after the restore
  - the return to the pre-run level shows exactly one deployed app came back, with no orphan
  - `design` took the lock about 7 s later and stopped the app for its own session, so my own process count
    afterwards found 0 deployed apps
- **Cleanup:** I deleted `/tmp/review-bench` (164 KB) and `/useremain/tmp/review-bench` (528 KB) on the printer.
  The local results were moved to `scratch/review/bench/results/rev1/`, and the `perf/review-bench/` folder the
  runner created was removed.

| Metric (same flags) | baseline6 | rev1 (this review) | Δ |
|---|---:|---:|---:|
| Idle app CPU | 2.2% | 2.1% | ≈ |
| Tabs up→FB median / p95 | 523.6 / 1265.2 ms | 315.3 / 1181.2 ms | −40% median |
| Tabs `App.render` median | 169.3 ms | 148.0 ms | −13% |
| Files up→FB median / p95 | 356.8 / 806.9 ms | **619.6 / 2398.9 ms** | +74% / ×3 |
| Files `App.render` median / p95 | 185.2 / 571.3 ms | 171.5 / **1936.7 ms** | p95 ×3.4 (cold thumbnail cache) |
| Dialog up→FB median / p95 | 73.6 / 124.0 ms | 115.3 / 381.9 ms | +57% |
| Hold visible FPS | 24.3 | 21.9 | −10% |
| Swipe visible FPS | 17.9 | 21.9 | +22% |
| Hold down→FB median | 66.7 ms (8 periods) | 50.1 ms (6 periods) | grid steps only |
| Live frame ms median | 20.2 | 21.4 | ≈ |
| Sampler CPU (idle / tabs) | 7.7% / 7.6% | 8.0% / 7.6% | ≈ |

What this shows:
- **The tooling reproduces end to end from WSL as documented.** Idle CPU, sampler overhead, and the cheap
  per-frame figures (flush ms, flushed pixels, live frame ms) match within a few percent.
- **The figures a track will want to quote do not reproduce.** Navigation latency, dialog latency, and hold/swipe
  FPS move by 10–75% between two runs of identical code (M1).
- **Files was worse in rev1 because the cache was cold (M8).** It was the first session for a new track, so its
  `bench-cache` was empty; it held 24 files after the run, against 58 in the deployed cache. The first
  Files-next render took 1937 ms.
- **Contention shows up inside a single run too.** In rev1's second hold phase, frame intervals were 39–91 ms
  (about 15 FPS). The first and third hold phases held steady at about 33–35 ms (about 29 FPS).
- **The quantization from M2 holds again.** Hold and swipe latencies came out as exactly 4.00, 6.01, 7.01, 5.98,
  7.00, and 8.02 periods.
- **The decomposition is stable.** Release → `render` start is 1–36 ms. The first sampled change lines up with the
  full-screen frame's `REFR_READY`: a median gap of about 4 ms, never more than 34 ms across the 21 tab and
  Files actions in rev1.

## Fix checklist for the Codex agent (priority order)
1. **S1**, grab and opener checks:
   - After `app.sh stop`: no other deployed `python`, and no process other than K3SysUi with `event0` open.
   - After `app.ready`: the only openers are K3SysUi and the bench app, and the logs contain no `EVIOCGRAB`.
   - Before each phase: the app is alive and still has `event0` open.
2. **S2:** socket guard in `bench_app.py` that blocks every destination except 127.0.0.1:7199, plus a test in
   `verify.sh`.
3. **S3/S4:**
   - one `app.sh start`, then wait up to 90 s
   - require exactly one deployed `python main.py`, both before locking and after restoring
   - if the restore fails, keep the lock with owner `BROKEN …`
   - `open()` guard against the deployed pid and log paths
4. **M1:**
   - per-frame and per-render CPU time with `thread_time_ns` in perfmon
   - per-phase system idle % from `/proc/stat`, and uptime in the provenance file
   - an A/B protocol and `compare.py` in the README
   - re-record BASELINE with ≥2 settled sessions and give the spread
5. **M2:** dither the input time; compute exact in-app latency from the flush bounding box; sample small ROIs at
   ≥240 Hz.
6. **M3/M4:**
   - for actions: complete (settle) latency, CPU ms per action, and full-frame draw ms reported separately
   - for motion: FPS over [first change, last change] plus the max interval
   - remove "FPS" for discrete actions from BASELINE
7. **M5/M6/M8:**
   - an external-only baseline session, which also measures the profiler's overhead
   - a `missed` frames count
   - a thumbnail cache warm-up or seed
8. **PATCH:**
   - `try/except` around the hook
   - an explicit or capped `KOBRA_PERF_PATH`
   - one on-device run of the hook path
9. **U1–U4, S5, S6:**
   - a scenario override file
   - custom gestures or `--hold-open`
   - the `App._perf_monitor` README note
   - the empty-queue fix
   - `--clean`
