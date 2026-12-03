# K3SysUi retirement

The R3 retirement delta targets frozen L17.11-REL. Retirement defaults on for normal boots. The deploy tool's warm trial keeps stock available for rollback. The supervisor preserves stock Wi-Fi onboarding, pauses K3SysUi for takeover, and waits for one deployed UI, a completed KMS Home frame, touchscreen ownership, associated Wi-Fi with IPv4, both independent WLAN workers, and a ready Moonraker. It only retires K3SysUi on standby, complete or cancelled with verified idle ACE status. Active or unknown state keeps stock paused for the whole boot. The supervisor records the boot ID before signalling and verifies the stock PID's start time, stopped state and comm. The same-boot marker lets a restarted app come back without K3SysUi, including while the WLAN is reconnecting. [Artifact versions](SUPERSEDED.md)

The delivery patch, both archives, the prebuilt deploy tar, and the exact host test sources are in the dated release rehearsal directory. [Release host results](L17.11-REL-20261203T135700Z.JNlalQ/host-rehearsal.log) · [Archive checksums](L17.11-REL-20261203T135700Z.JNlalQ/SHA256SUMS)

The retirement build carries the [pinned ARM snapshot companion](native/fx_snapshot/README.md) in both archives. The deploy tar contains the same runtime payload as the audited b9114c09 tar with `fx_snapshot.so` added. [File-by-file comparison](L17.11-REL-20261203T135700Z.JNlalQ/file-by-file.tsv) · [QEMU verification](L17.11-REL-20261203T135700Z.JNlalQ/snapshot-verification.log)

The Rinkhals configuration and startup sources describe an overlay-wide skip and stock firmware setup. The checked sources have no supported K3SysUi-only disable switch. The implementation uses the app supervisor and the existing app-specific .skip-once convention. [Local Rinkhals findings](../RINKHALS-CONFIG.md) · [Rinkhals startup overview](https://rinkhals-community.github.io/Rinkhals/about/how-rinkhals-works/) · [Rinkhals startup source](https://github.com/rinkhals-community/Rinkhals/blob/master/files/3-rinkhals/start.sh)

Three exits within 120 seconds enable automatic stock recovery. The supervisor backs off from 2 seconds to a maximum of 30 seconds. A full reboot requires standby, complete, cancelled or error, plus confirmed idle hardware with no pending jobs, zero heater targets, actual nozzle temperature below 50 °C, actual bed temperature below 45 °C, and idle ACE activity. It rechecks after sync. If reboot is blocked, the supervisor schedules stock for a later power-on, logs the reason and keeps retrying. The runtime panel hold suppresses automatic reboot for up to 45 minutes.

Offline provides **Retry connection**, Wi-Fi information and **Stock screen at next power-on**. The hold schedules stock for a different boot and never restarts the printer or sends a printer command. The printer error screen also provides that hold. Settings can request a guarded stock-screen or normal reboot when the printer is online.

Before the app's first frame, the supervisor logs brightness, actual_brightness and bl_power, then verifies the kernel backlight class is at the app's wake brightness of 255 and power state 0. It writes only values that differ. L17 has a dim timer and a fixed wake brightness, with no persisted brightness or sleep state to restore. After launch, the existing app controls dimming. GPIO104 is an input and the exposed stock PWM channel is disabled. The kernel device-tree backlight binds to a different PWM and enable line. If the class is unavailable on cold boot, the supervisor leaves live stock in charge. On a warm start it logs the issue and relaunches the custom UI without changing the reboot state. [Backlight and GPIO evidence](K3SYSUI-DUTIES.md)

The Rinkhals touchscreen App Manager is reached through K3SysUi. Its helper includes a monitor that exits when the stock PID disappears. This menu is already inaccessible while stock is paused. The independent Rinkhals web App Manager remains available. [Rinkhals touchscreen behavior](K3SYSUI-DUTIES.md)

## Changing Wi-Fi

1. Open **Settings** on the custom screen and hold **Stock screen (Wi-Fi setup)**, labeled **Hold · restarts printer**. A tap leaves the printer running.
2. Wait for Anycubic Settings to appear, then join or change the network there. The reboot runs only after fresh local checks clear the print state, queue, heaters, actual nozzle and bed temperatures, ACE dryer, and filament activity. If the nozzle or bed needs more time, the screen says **Cooling down — try again in a few minutes.**
3. Once Wi-Fi works and the printer is idle, restart it normally. The Wi-Fi setup boot consumed the one-time marker, so the next boot opens the custom app automatically.

The Settings action works via the printer's local Moonraker even if it has lost Wi-Fi. If **Offline** or a printer error persists, hold **Stock screen at next power-on**. When the printer is safe to power cycle, turn it off and on to use the stock screen. The checked Rinkhals web portal documentation describes app and firmware management. Use Anycubic Settings for network changes. [Rinkhals web portal documentation](https://github.com/rinkhals-community/Rinkhals/releases/tag/20261118_01_test)

## Restore the stock screen manually

If the custom UI cannot reach Settings, connect over SSH. After checking the panel lock and queue, run `python reboot_guard.py schedule-stock` in the installed app directory to schedule stock for the next boot. Use the shared preflight before a planned reboot. Once the stock screen is up, `sh app.sh start` from the installed app directory returns to the custom app on the same boot after the marker is consumed.

To retain the paused stock process during later custom UI boots, place an empty .keep-stock-ui in the app directory. Remove it to resume retirement. If retirement already happened, a checked reboot can recreate stock.

## Verification

The prior 5-minute stockless trial gained 25.71 MiB MemAvailable. Wi-Fi, SSH, Moonraker, ACE reads, camera, gklib, gkapi and mDNS stayed healthy in that trial. It did not exercise physical rejoin or DHCP renewal. The old supervisor failed its warm restart. This delta has a host rehearsal and a pending physical panel test. [Load report](../REPORT.md) · [K3SysUi evidence](K3SYSUI-DUTIES.md) · [Panel plan](PANEL-PLAN.md)

**Open N6.** The first real print after retirement still needs a separate owner-supervised run after the panel hold. Keep the verified pre-retirement backup available for that run.

## Rebuild or rebase

Run the script in WSL Bash with the frozen release directory containing `app/` and `SHA256SUMS`. For L17.11-REL:

```bash
bash /home/z/kobra/scratch/perf/stockload/retirement/rebase-retirement.sh /home/z/kobra/scratch/integ/stack/L17.11-REL
```

The script verifies the baseline and successor manifests, merges only the six retirement files, and stops on overlapping changes. It applies the resulting patch with zero fuzz to a fresh successor copy. It then rehearses the exact candidate and recovery archives and verifies the deploy tar. Use the printed `source` command from the successful run to select that artifact set for the panel session.
