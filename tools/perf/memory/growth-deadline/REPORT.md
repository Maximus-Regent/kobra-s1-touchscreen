# Adaptive growth deadline

`App.schedule_growth()` now pauses the growth timer while the prebuild queue has work and its deadline is non-finite. The first browse activation sets the existing two-second deadline and resumes pending growth. If LVGL calls back before that deadline, the callback reschedules itself. Once the queue drains, growth proceeds through the existing cache stages.

The boot bridge and Error can keep growth pending indefinitely without timer wakeups. Hidden browse prebuild and speculative cache growth wait for a browse view, so there is no timeout that starts those jobs on Error.

The other two `set_period` calls use the fixed frame period. The other `math.ceil` call uses an update deadline with a finite five-second fallback. `next_update()` starts from the finite watchdog deadline and only shortens it, so the infinite sentinels for optional work cannot reach the conversion.

## Verification

- The patch applies at zero fuzz to copies of L17.8 and L17.8-ART-r4.1. The ART hunks match at offsets of 1, 2 and 2 lines. Only `main.py` differs in either patched copy.
- Both original L17.8 repros failed with `OverflowError` before the fix. The new regression passes bridge, Error and adaptive-off on both patched builds. It verifies that growth starts and drains the queue after entering Home, that a NaN deadline also waits for browse activation, and that hard pressure and recovery still gate growth.
- The existing adaptive-on and adaptive-off suites passed on patched L17.8. The adaptive-on replay covered RICH fill, print shedding, regrowth after file-list and service events, and both pressure tiers. Watchdog, headroom, native tint gates, RICH tint packs and snapshot budget checks passed.
- The existing command and filament gates passed, as did the native LVGL hold suite for Stop, Delete and Reboot.
- The older `check-budget.py` thumbnail and scheduler modes failed identically on frozen and patched L17.8. The thumbnail check expected a different retained set. The scheduler fixture created an `App` without `memory_budget`.

All verification ran on the host. The new test uses in-process Moonraker, display and memory fixtures with stock host LVGL.

## Run the regression

Run these commands from the repository root in WSL.

```bash
delivery=$PWD/scratch/perf/memory/growth-deadline
work=$(mktemp -d)
for build in L17.8 L17.8-ART-r4.1; do
    cp -a "scratch/integ/stack/$build/app" "$work/$build"
    patch --batch --forward --no-backup-if-mismatch --fuzz=0 -p1 \
        -d "$work/$build" -i "$delivery/PATCH-GROWTH-DEADLINE.diff"
    for case in bridge error adaptive-off; do
        KOBRA_LVGL_STOCK=1 /home/z/venv-design/bin/python3 -B \
            "$delivery/check-growth-deadline.py" "$work/$build" "$case"
    done
done
(cd "$delivery" && sha256sum -c SHA256SUMS)
```
