READY (WSL)

# Kobra panel benchmark

## Run a paired comparison

Stage the baseline and your track together, then run both in one panel lock hold. A is the baseline and B is the track. Use the same sampler, layout and cache settings and quote the paired numbers from that slot. Report both arms’ system idle percentages and the range across repetitions. [Shared panel rules](../BRIEF-COMMON.md)

```sh
bash /home/z/kobra/scratch/perf/bench/run-track.sh render trial1 --ab --wait --warm-cache
python3 /home/z/kobra/scratch/perf/bench/compare.py \
  /home/z/kobra/scratch/perf/render/results/trial1/A \
  /home/z/kobra/scratch/perf/render/results/trial1/B
```

`--abba` runs A–B–B–A within one hold. Select a short workload for four arms, for example `--only tabs hold`. The runner allows about eight minutes for capture and reserves the rest of the 10-minute slot for restoring the panel. `--ab --baseline` compares two copies of the same baseline to measure noise. `--baseline` always writes to the **named track’s** results directory. `--external-only` disables the LVGL hooks in every measured arm. Use `--ab --baseline --overhead` to add an external-only arm E and produce a same-slot `OVERHEAD.md`. With a shortened workload such as `--rounds 1`, adding `--native-hook` runs a guarded tap through the patched baseline’s native entry point after E. Baseline reference values are in [BASELINE.md](BASELINE.md).

From Windows PowerShell, run the wrapper through WSL.

```powershell
wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/bench/run-track.sh render trial1 --ab --wait --warm-cache
```

`--wait` appends one entry for the named track to `/tmp/panel.next` and waits for its turn. Keep the invocation running while its entry is pending. The lead coordinates abandoned reservations. Bench queue operations flock the printer’s `/tmp` directory while appending or consuming the head. Other queue writers need to take the same flock to serialize updates. A zero-byte queue is treated as absent. The wrapper observes a three-minute cooldown between holds for a track.

## Measurements

- Quote **trigger → settle** for navigation and dialog completion. The trigger is touch release for taps. Settle is the final sampled change in the ROI followed by at least 250 ms of quiet through the phase end. The instrumented summary validates the expected view/page and separately reports release → first ROI refresh-ready event following that render. Review the warnings for censored or missed phases.
- Quote **down → first framebuffer change** for press feedback, using an ROI that covers the control. Trigger → first ROI flush start uses exact in-app timestamps and the matching flush rectangle. Input is dithered across one sample interval with a reproducible seed. Framebuffer timestamps have nominal resolution of 8.3 ms at 120 Hz and 4.2 ms at 240 Hz. Compare the measured sample gaps as well.
- Quote **motion FPS and p95/max frame interval** for continuous gestures. Instrumented mode counts observed ROI updates matched to LVGL frames and reports unseen ROI frames and unmatched changes. External mode groups consecutive signature changes that are at most one target period apart into estimated updates. The motion window runs from the first to last observed update through touch release. Discrete phases report updates or frames per phase.
- Separate full refreshes (at least 192,000 flushed pixels) and partial refreshes. App CPU milliseconds per phase are derived from the process’s CPU ticks. App, sampler and competitor CPU percentages use the full capture window. Refresh, render, tick and handler rows contain wall and main-thread CPU timing. Each phase records system idle ticks. Uptime below 15 minutes marks the session unstable.
- Match `--hz`, `--small-hz`, `--rows`, `--full-rows`, rotation, workload, ROIs and cache policy. Defaults are 120 Hz, 240 Hz for ROIs up to 160×100, and 10 rows per ROI. Wide ROIs use staggered 16-pixel strips. `--full-rows` increases sampling cost. Both modes measure framebuffer memory. LCD scanout and pixel response require optical measurement.

## Workloads and layout

The standard suite runs idle Home, rail tabs, Files next/previous, Tune open/close against simulated print state, the Stop button’s hold animation with early release, a swipe off that button, and six fake live updates. It needs at least seven files in the printer’s read-only catalog. Each arm starts with its own empty thumbnail cache. `--warm-cache` visits Files pages 1 and 2 before any measured phase, then returns to Home. The results record cache file counts before and after warm-up and at arm end.

Use `--only tabs files`, `--rounds 2`, `--idle-seconds 8` and `--navigation-seconds 3` to control the workload. Pass `--include PATH` for each extra track file or directory relative to its source. Use `--check` for printer-side syntax and a read-only framebuffer capture without taking the panel lock.

Pass `--scenario-file /path/to/layout.json` to override built-in target coordinates, hold duration, swipe endpoint, or ROI. ROI keys can target a whole scenario or one `scenario.action` such as `files.next`. A custom phase accepts a tap, hold, or eased swipe. Logical coordinates range from 0–799 and 0–479. Inspect the layout before using custom input. The JSON is copied with the results.

```json
{
  "targets": {"files.next": {"point": [748, 86], "hold_ms": 110}},
  "rois": {"files": [124, 124, 642, 340]},
  "custom": [{
    "name": "scroll-files",
    "roi": [124, 124, 642, 340],
    "seconds": 3,
    "motion": true,
    "target": {"point": [400, 380], "end": [400, 160], "hold_ms": 550,
               "move_ms": 400, "points": 20}
  }]
}
```

Custom gestures run from the current screen. For a sequence, put the navigation gesture before the scroll in `custom`, then pass `--only custom`. A one-off touch starts its own guarded slot and writes a summary and `external.json` under `run/`.

```sh
bash /home/z/kobra/scratch/perf/bench/run-track.sh bench one-tap \
  --baseline --wait --touch 52,126 --roi 122,64,650,294 --seconds 3
```

Add `--end X,Y --hold-ms 550` for a one-off swipe. On the printer, `fbprobe.py` also supports an explicit `--touch` from the current guarded run directory. It rechecks panel ownership and refuses to inject if a scenario sampler already has the device open.

## Instrumentation and restore

The launcher installs the optional profiler. A custom display driver can attach the active monitor via `App._perf_monitor.attach(disp)` after checking that the attribute exists. The separate app patch adds a native `KOBRA_PERF=1` hook. Its default output is `/tmp/kobra-perf/perf.csv`, or set `KOBRA_PERF_PATH` to a file under a `/tmp` subdirectory. The CSV stops at 768 KiB and the hook logs setup errors. Use `--baseline --native-hook` to exercise the patched app’s native entry point on the panel.

Before loading app code the launcher installs Python socket and file guards. A staged app connects to fake Moonraker on `127.0.0.1:7199`, and the proxy forwards allowlisted reads only. Staging rewrites deployed pid/log literals, guards other writes to deployed paths, and uses its own app PID and log. Python subprocess setup can open `/dev/null` for output. The guard allows the stock LVGL binding’s read-only `file -b` probe of the Python executable. Bench owns Python writes to the touch device. The runner requires the stock UI to remain paused, tests evdev ownership at app startup and before each phase, and verifies the grab before writing gesture frames. It checks memory before taking the panel and watches for the 60 MiB floor. The sampler shares a helper process with the fake proxy to reduce memory use. A verified restore requires exactly one supervised deployed `python main.py` that holds the touchscreen. A failed restore keeps the lock marked `BROKEN` for the lead.

The wrapper collects traces, source hashes, health and restore logs under `perf/<track>/results/<session>/` and removes its own staging and result directories on the printer. Use `run-track.sh TRACK --clean` for finished bench jobs left by an interrupted collection. Shared track files are kept. Run `verify.sh` in WSL for local checks. 
