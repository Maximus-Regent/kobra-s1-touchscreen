# Adaptive growth deadline overflow

The cold-start exception reproduces on frozen plain L17.8 and on the frozen L17.2 production code. Both fail during `App.__init__` when a valid boot receipt keeps the app in `BOOT_VIEW`, the first Moonraker status is still pending, `KOBRA_PRINTMODE=0`, and adaptive RAM is enabled. The replay used the two builds' own boot packs, native host LVGL, and emulated KMS. It ran entirely on the host. [Raw reproductions and tracebacks](growth-deadline-repro.log)

| Initial view and configuration | L17.8 | L17.2 |
| --- | --- | --- |
| Boot bridge, PRINTMODE off, adaptive on | Uncaught `OverflowError` | Uncaught `OverflowError` |
| Boot bridge with both enabled | Starts | Starts |
| Boot bridge with both disabled | Starts | Starts |
| Warm start, PRINTMODE off, adaptive on | Starts on Home | Starts on Home |
| Cold receipt with Moonraker ready immediately, PRINTMODE off, adaptive on | Starts on Home | Starts on Home |
| First view Error, PRINTMODE enabled, adaptive on, idle confirmation expires | `OverflowError` during update | `OverflowError` during update |

## L17.9-REL verification

The Growth Deadline layer is staged in L17.9-REL. Both original repro commands now exit successfully on that tree. The owner regression also verified that the scheduler stays dormant on the boot bridge and Error, then starts growth and prebuild after first browse activation. Adaptive-off still uses the legacy prebuild path. [Cold bridge](../evidence/release-l179-rel/growth-bridge.log) | [Error view](../evidence/release-l179-rel/growth-error.log) | [Adaptive off](../evidence/release-l179-rel/growth-adaptive-off.log)

## Root cause

1. `App` initializes `prebuild_at` to `float('inf')` and leaves five retained browse views pending. `activate_view()` assigns a finite prebuild deadline on entering the first browse view. The boot bridge and Error are outside that branch. [L17.8 initial value](../stack/L17.8/app/main.py#L1437) | [First browse deadline](../stack/L17.8/app/main.py#L2301)
2. With `KOBRA_PRINTMODE=0`, `PrintMode` starts with both `active` and `lean` false, so `lean_requested()` is false even with the first printer state pending. `App.__init__` starts adaptive memory and calls `rearm_growth()`. The memory level is zero in the replay, so rearm marks growth pending and calls `schedule_growth()`. [PRINTMODE initialization](../stack/L17.8/app/printmode.py#L12) | [L17.8 startup call](../stack/L17.8/app/main.py#L1505)
3. `schedule_growth()` includes `self.prebuild_at` in `max()` while the prebuild queue is nonempty. The resulting `deadline` is positive infinity. `math.ceil((deadline - now) * 1000)` raises before the timer is updated. [L17.8 failure at line 2557](../stack/L17.8/app/main.py#L2557) | [L17.2 failure at line 2317](../stack/L17.2/app/main.py#L2317)

```text
L17.8 main.py:1507 __init__
       main.py:2570 rearm_growth
       main.py:2557 schedule_growth
OverflowError: cannot convert float infinity to integer

L17.2 main.py:1484 __init__
       main.py:2330 rearm_growth
       main.py:2317 schedule_growth
OverflowError: cannot convert float infinity to integer
```

## Field reachability

`KOBRA_PRINTMODE` is read once in `PrintMode.__init__`. Neither branch rereads it or has a UI toggle for `enabled`. `switch()` changes the current LEAN state without changing `enabled`. A launch with `KOBRA_PRINTMODE=0` inherited from an override can hit the fatal constructor path during cold boot with a delayed first status. The L17.2 supervisor inherits its environment into Python. It can start the boot player on cold takeover or while connecting. [PRINTMODE switch](../stack/L17.8/app/printmode.py#L48) | [Production supervisor launch](../stack/L17.2/app/kobra-ui.sh#L162)

The same scheduling error can also occur with the default settings after startup. If the UI starts directly on Error because `print_stats.state` is `error` while the firmware is ready, `activity_mode()` can classify the printer as idle once it has known zero heater targets and no outstanding activity. After the ten-second idle confirmation, PRINTMODE remains enabled and releases LEAN. The view is still Error and `prebuild_at` is still infinite, so the growth rearm fails at the same line. The host replay advanced only the idle confirmation timestamp and proved the real `App.tick()` path on both builds. This path ordinarily runs inside the guarded LVGL update callback, which logs exceptions, so the replay proves a runtime update failure and does not establish that the normal callback terminates the process. [Idle classifier](../stack/L17.8/app/ui_priority.py#L36) | [View selection](../stack/L17.8/app/main.py#L1901) | [Guarded update callback](../stack/L17.8/app/main.py#L1456)

## Minimal host replay

Run from the repository root in WSL with the existing design host LVGL and Python environment. The first command exits 1 with the constructor traceback. Replace `L17.8` with `L17.2` to repeat it on the production code. The second command shows the default-policy runtime path. The fixtures use no network or panel device.

```sh
KOBRA_PRINTMODE=0 KOBRA_ADAPTIVE_RAM=1 KOBRA_LVGL_STOCK=1 \
  /home/z/venv-design/bin/python3 -B scratch/integ/bugs/repro-growth-deadline.py \
  scratch/integ/stack/L17.8/app bridge

env -u KOBRA_PRINTMODE KOBRA_ADAPTIVE_RAM=1 KOBRA_LVGL_STOCK=1 \
  /home/z/venv-design/bin/python3 -B scratch/integ/bugs/repro-growth-deadline.py \
  scratch/integ/stack/L17.8/app error
```
