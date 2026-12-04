# Kobra S1 screen maintenance

Run these commands from the repository root on Linux or in WSL. Set `P` to the printer's SSH address. Wait until the printer is idle, the print queue is empty, and the heaters and ACE are off. Hold new print submissions while the trial runs.

## 1. Deploy

Set `PKG` to the approved tar's WSL path. Keep the matching `.sha256` alongside it. The printer needs free flash equal to three times the tar size plus the app backup. A 61 MiB tar and a similarly sized app need about 245 MiB free after upload. Allow a few minutes for copying, verification and the trial.

~~~sh
P='root@<printer-ip>'
PKG=/path/to/kobra-ui-20261203T000000000000Z.tar
ssh "$P" 'mkdir -p /useremain/tmp/kobra-deploy'
scp -O deploy/{deploy.sh,rollback.sh,stock-screen.sh,transaction.py,tree.py,journal.py,printer_idle.py,stockload_idle.py} \
  "$PKG" "$PKG.sha256" "$P:/useremain/tmp/kobra-deploy/"
name=$(basename "$PKG")
run=$(ssh "$P" "cd /useremain/tmp/kobra-deploy && sh deploy.sh '$name'" |
  sed -n 's/^Trial started in background\. Results: //p')
test -n "$run" && printf 'Run folder: %s\n' "$run" || echo 'Deploy did not start'
~~~

## 2. Check it worked

~~~sh
test -n "$run" && ssh "$P" "cat '$run/run.log'; if [ -f '$run/result.json' ]; then cat '$run/result.json'; fi"
~~~

Repeat the check while the result is pending. The trial continues if SSH disconnects. Success shows `Healthy main.py PID … (Home, touch grabbed, KMS; 20s stable)`, `Deploy complete. Active build …`, and `{"status": "ok"}`. A fresh `Using normal rail navigation` line fails the trial and triggers automatic rollback. `Automatic rollback verified` followed by a failed result means the previous app restarted.

**Optional owner-attended cold-boot check.** Once the trial passes, stay at the printer, confirm it is still idle, and restart it normally. This is the first test of cold startup and the boot animation. Watch the startup animation, wait for Home, and confirm touch works on a read-only screen such as Settings. Once SSH reconnects, check the current boot's app logs.

~~~sh
ssh "$P" 'cat /proc/sys/kernel/random/boot_id /tmp/kobra-ui-app.pid; tail -60 /tmp/kobra-ui.log; tail -40 /tmp/kobra-ui.out'
~~~

Look for `home rendered`, `touch grabbed pid=…`, and KMS startup. Use rollback if the screen fails to start.

## 3. Roll back

~~~sh
run=$(ssh "$P" 'cd /useremain/tmp/kobra-deploy && sh rollback.sh' |
  sed -n 's/^Trial started in background\. Results: //p')
test -n "$run" && printf 'Run folder: %s\n' "$run" || echo 'Rollback did not start'
~~~

Use the check in step 2. Look for `Rollback complete. Active build …` and `{"status": "ok"}`. Repeating the default command reports `Already at build …; no rollback needed`. For an earlier retained build, use the **build number** printed by `--list`. Substitute the listed number for `2` below.

~~~sh
ssh "$P" 'cd /useremain/tmp/kobra-deploy && sh rollback.sh --list'
ssh "$P" 'cd /useremain/tmp/kobra-deploy && sh rollback.sh --to 2'
~~~

If the journal or backup folder was deleted, the following command observes the running screen and adopts it as build 1. It leaves the app running and preserves any surviving unindexed copies in an `orphaned-*` directory. Check its run folder as in step 2. A new deployment then creates a new verified rollback backup.

~~~sh
ssh "$P" 'cd /useremain/tmp/kobra-deploy && sh rollback.sh --rebuild-journal'
~~~

## 4. Emergency if the screen stays blank

Reopen SSH and try rollback first.

~~~sh
ssh -o ConnectTimeout=5 "$P" 'cd /useremain/tmp/kobra-deploy && sh rollback.sh'
~~~

If the installed firmware still provides the stock screen, run this while the printer is idle. The command checks the printer's idle state before disabling the custom screen and restarting.

~~~sh
ssh "$P" 'cd /useremain/tmp/kobra-deploy && python -c "from printer_idle import preflight; print(preflight())" && . /useremain/rinkhals/.current/tools.sh && disable_app 90-kobra-ui && sync && reboot'
~~~

To return to the custom screen after it has been repaired, re-enable it and restart while idle.

~~~sh
ssh "$P" 'cd /useremain/tmp/kobra-deploy && python -c "from printer_idle import preflight; print(preflight())" && . /useremain/rinkhals/.current/tools.sh && enable_app 90-kobra-ui && sync && reboot'
~~~

If SSH is unreachable, wait until the printer is idle and boot with an empty `.disable-rinkhals` file at the root of a FAT32 USB stick. Use the stock screen to check the network. Remove the stick before the next boot to return to Rinkhals. If a cancelled SSH session left a panel lock and recovery reports that the lock is held, check that the PID in `/tmp/panel.lock/owner` has exited before clearing it. A normal restart also clears the temporary lock.

## Package and backup details

Release first-install and update archives contain timestamp caches for CPython 3.11,
including the source files and their original archived timestamps. The updater
preserves those timestamps through extraction and the directory swap. Rollback
copies the saved tree with its timestamps intact. The supervisor's direct
`python main.py` launch compiles the entry script and uses the caches for imports.

Build from the integrated app with the ARM transition library, tint worker and PID-tagged touch-grab marker. The app root must hold the [pinned ARM `fx_snapshot.so`](../native/fx_snapshot/README.md). The packager rejects a missing file or any SHA-256 other than `b0cab191175b3bdb39dfaafbcb27fb680cf95830a22f84d0b856883d3922a76d`. Stock LVGL relies on this companion for snapshot capture. The legacy `libinstant_fx.so` composer remains optional and is checksummed when bundled. Use CPython 3.11 with SSL and CFFI.

~~~sh
export KOBRA_PYTHON311=/path/to/python3.11
sh deploy/build-package.sh app \
  --host-path /path/to/host/lvgl-binding --output-dir /path/to/packages
~~~

Stock LVGL is the default. To package the tuned variant, include `artifacts/tuned/lvgl/` and add `--with-tuned-lvgl --host-lvgl-so /path/to/host-lvgl.so` to the build command.

`stockload_idle.py` vendors the read-only functions from stockload's `reboot_guard.py` so the deploy tools can run independently of the installed app. Keep these functions in sync with `app/reboot_guard.py` when the app ships it. To regenerate before then, run `python3 deploy/tests/sync-stockload-guard.py /path/to/reboot_guard.py`. Pass the same path as `KOBRA_GUARD_SOURCE` when running `deploy/tests/dry-run.py` to check for drift. The rehearsal checks `app/reboot_guard.py` automatically when it is present.

Keep `/useremain/home/rinkhals/.kobra-ui-backups`. The tool retains two verified backups and protects the active and default rollback references. Thumbnail caches are excluded. Once a trial has finished, old uploaded tar files, matching checksum files and completed `run-*` folders in `/useremain/tmp/kobra-deploy` can be deleted individually.

The tool flushes the verified stage and exchanges the directories atomically. A power cut after exchange can boot the complete candidate before the warm trial passes. Rollback can recover the recorded previous build. Use `--health-seconds 30` to extend the observation window. The original framebuffer build uses its display, input and log handles as legacy readiness evidence.
