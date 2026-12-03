# Bench track review fixes

The runner stages only throwaway sources and uses the shared panel FIFO. It collects each run’s traces after restoring the panel. [Usage](README.md) · [App-only patch](PATCH.diff)

| Review | Change |
|---|---|
| S1 | Check the paused stock UI, the deployed process list, all event0 openers, and the kernel’s exclusive-grab result. Repeat ownership checks at bench readiness and each phase. Validate app identity, fd and grab immediately before writing each input frame. Refuse any app log reporting an EVIOCGRAB failure. |
| S2 | Install a Python socket guard before app imports. Only the loopback TCP fake endpoint on port 7199 is allowed. The proxy runs separately from the app, forwards allowlisted real-printer GETs, and blocks upstream redirects. POST and DELETE are logged and swallowed. |
| S3–S4 | Rewrite staged PID and log literals into the bench directory and guard writes outside the owned directories. Allow opening `/dev/null` for subprocess output after render’s A/B caught that legitimate use. Check for one supervised deployed Python app before taking over and after restoring it. Restore with at most one start, allow up to 90 seconds for readiness, and retain a BROKEN lock if verification fails. |
| S5–S6 | Treat an empty queue as absent and serialize bench queue mutations with flock. Keep the 70 MiB memory preflight, 60 MiB watchdog floor, and cooldown after owned slots. Put the sampler and fake endpoint in one helper process. Remove flash and RAM job directories after trace collection. |
| M1 | Record main-thread CPU time for refresh, render, tick, and handler. Record phase CPU, system-idle and background-process ticks, capture settings, and uptime. Add paired A/B and A–B–B–A modes and compare only matching settings from one slot. |
| M2 | Dither input by one sample interval, sample small ROIs at 240 Hz, and trace the timestamps and rectangles of individual flushes. |
| M3–M4 | Separate full and partial refresh costs. Report counts per action and motion FPS with frame gaps. Report first response, settle with a 250 ms quiet tail, and refresh completion after the expected screen render. Show app CPU both per phase and normalized to the actual capture window. |
| M5–M8 | Support a matched external-only arm, coalesce external change clusters, report unseen and unmatched events, and start each arm from a fresh cache with an optional Files warm-up. Record actual sampling gaps and cache counts. |
| M9 | Show cohort sizes and check framebuffer pan at each phase boundary. Record the stock loop’s timing constraints in the baseline. |
| Hook | Log and continue on setup errors. Limit the trace to 768 KiB under a /tmp subdirectory. Exercise the same native hook in a guarded staged copy. |
| U1–U5 | Add JSON target, ROI and gesture overrides, a one-off touch CLI, and the custom-display profiler attach example. Put the same-slot workflow first in README. |

## Verification

`verify.sh` checks patch application, shell and Python syntax, Home readiness, missing-hook recovery, trace truncation, evdev busy/ungrabbed cases, queue ordering, framebuffer rotation, guarded socket and file operations, and fake-proxy read and command handling. The printer-side `--check` staged the tools and captured 120 read-only samples in one second.

The socket and write guards constrain Python operations of the staged app. Native extensions, optical display timing, and queue writers that bypass the shared flock are outside that coverage. 

Render’s trial also exposed that the printer lacks the `rmdir` executable. The runner now releases only its own lock using Python and the WSL wrapper prunes empty job parents the same way. The remaining printer shell commands were checked against the running device.

The first bench attempt measured a low of 60,976 KiB available. The watchdog stopped the single active arm at the memory floor and the runner restored deployed PID 3806 before releasing the lock. The arm’s startup also identified LVGL’s `file -b` probe. The guard now permits this probe only for the running interpreter. A BusyBox variable collision caused an incorrect exit status during that restore and is fixed. The partial capture is retained for diagnostics. [Attempt log](results/fix1-noise/runner.log) · [Memory samples](results/fix1-noise/health.tsv)

The repeat took 513 s under one panel lock, verified the grab at each arm, and completed 29 phases each in the identical A/B pair and external-only E. The combined helper peaked at 14,656 KiB RSS and available memory stayed at or above 63,740 KiB. The three baseline arms completed before the watchdog ended the trailing one-off capture. That arm ran the patched `__main__` hook and wrote 3,512 bytes of real render, frame, flush, tick and handler data. Restoration verified deployed PID 2985 and collection removed both staging directories. [Reference numbers](BASELINE.md) · [Paired run log](results/fix1-paired/runner.log) · [Native trace](results/fix1-paired/hook/perf.csv)

The separate `fix1-one-tap` slot ran the patched native entry point and completed the one-off tap with an exact in-app flush timestamp and a sampled settle result. It recorded both input events, generated zero fake command requests, stayed above 64,464 KiB available at its lowest sample, and restored deployed PID 3541 in a 68 s hold. After collection both printer bench staging directories were absent. [One-off trace and summary](results/fix1-one-tap/run/SUMMARY.md) · [One-off run log](results/fix1-one-tap/runner.log)
