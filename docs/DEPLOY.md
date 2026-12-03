# Deploy and rollback

> [!IMPORTANT]
> The tooling in [`deploy/`](../deploy/) is a **release candidate**. It has passed a full host rehearsal against
> a fake printer root (`deploy/dry-run.py`). Always deploy with the printer idle, and keep the verified backup
> until the new build has been through a cold boot and a print.

> [!WARNING]
> **Known issue in v0.9.0-rc1.** On a real printer, the deploy tool's health check requires the app to log a
> PID-tagged touch-grab marker (`touch grabbed pid=<pid>`). That marker comes with the next app layer
> (touch-grab, in progress). The tool will therefore refuse this rc1 app tree at the staging step, with
> "Deployment package lacks the integrated PID-tagged touch marker". Deploy rc1 by hand (see
> [Manual install](#manual-install)) or wait for the touch-grab release.

The app installs as the Rinkhals app `90-kobra-ui` at `/useremain/home/rinkhals/apps/90-kobra-ui/`. The Rinkhals
app manager starts it at boot when it's enabled.

## Prerequisites

- A printer running Anycubic firmware 2.7.2.7 with Rinkhals `20261123_01_test` (or a compatible build), reachable over
  SSH as root (`root@<printer-ip>`).
- On the build host (Linux or WSL): CPython **3.11** with SSL, plus the host build of the Rinkhals LVGL Python
  binding and its CFFI module. The packager imports every module from a fresh extraction to catch missing files.
  It also compiles bytecode that must match the printer's Python, so it checks the magic number `a70d0d0a`.
- Free flash on `/useremain`: about three times the tarball size plus the current app's backup. A 61 MiB tar
  needs ~245 MiB free after upload.
- An idle printer: empty print queue, `standby`, nozzle, bed and ACE dryer targets at zero. Hold new print
  submissions until the transaction finishes.

## 1. Build a package

```sh
scripts/verify.sh                                  # manifest + syntax check
export KOBRA_PYTHON311=/path/to/python3.11
deploy/build-package.sh app --host-path /path/to/host/lvgl-binding --output-dir dist
```

The builder copies the app tree and leaves out host tooling, caches, C sources and docs. It sets the executable
bits on `boot-player` and `hero_tint_worker`, checks the ARM ELF headers of the native files, precompiles
CPython 3.11 bytecode and import-checks the exact extracted payload. The output is
`dist/kobra-ui-<stamp>.tar` with an adjacent `.sha256`.

The stock Rinkhals LVGL is the default and recommended choice. To opt into a tuned LVGL build, stage
`artifacts/tuned/lvgl/` in the app tree and pass `--with-tuned-lvgl --host-lvgl-so <host .so>`.

## 2. Deploy

```sh
P=root@<printer-ip>
PKG=dist/kobra-ui-<stamp>.tar
ssh $P 'mkdir -p /useremain/tmp/kobra-deploy'
scp -O deploy/{deploy.sh,rollback.sh,stock-screen.sh,transaction.py,tree.py,journal.py,printer_idle.py} \
    "$PKG" "$PKG.sha256" $P:/useremain/tmp/kobra-deploy/
run=$(ssh $P "cd /useremain/tmp/kobra-deploy && sh deploy.sh '$(basename "$PKG")'" |
      sed -n 's/^Trial started in background\. Results: //p')
echo "$run"
```

The transaction runs **in the background on the printer**, so it survives an SSH disconnect. It works through
these steps:

1. **Preflight.** Moonraker must report an empty queue, `standby`/idle Klippy, zero heater targets and every
   ACE dryer stopped. The panel lock must be free, and there must be enough flash and `MemAvailable`.
2. **Backup.** The live app is copied to a verified, journaled backup under
   `/useremain/home/rinkhals/.kobra-ui-backups/`, outside the Rinkhals app list. Thumbnail caches are excluded.
3. **Stage.** The tarball is checked against its `.sha256`, extracted, and verified file by file.
4. **Swap.** Everything is flushed to flash. One `renameat2(RENAME_EXCHANGE)` then swaps the live and staged
   trees together on ext4, so the live path always holds a complete tree.
5. **Health trial.** This is a warm start. There must be exactly one deployed `main.py`, Home drawn, the
   touchscreen grabbed by that PID, KMS active, no traceback, and more than 60 MiB `MemAvailable`, stable for 20 s
   (`--health-seconds 30` extends it). A failure restores the previous build automatically and verifies it.

Check the result. Repeat while it's pending:

```sh
ssh $P "cat '$run/run.log'; [ -f '$run/result.json' ] && cat '$run/result.json'"
```

A success shows `Healthy main.py PID … (Home, touch grabbed, KMS; 20s stable)`, then `Deploy complete. Active
build …` and `{"status": "ok"}`. `Automatic rollback verified` together with a failed result means the
previous app is back. The trial covers a warm start only. The next normal power-on is the first test of cold
startup and the boot screen.

## 3. Roll back

```sh
run=$(ssh $P 'cd /useremain/tmp/kobra-deploy && sh rollback.sh' |
      sed -n 's/^Trial started in background\. Results: //p')
ssh $P "cat '$run/run.log'; [ -f '$run/result.json' ] && cat '$run/result.json'"
```

Look for `Rollback complete. Active build …`. Running it again reports `Already at build …; no rollback needed`.
The journal keeps the two newest outgoing good builds. To go further back, read the journal and pass a sequence:

```sh
ssh $P 'cat /useremain/home/rinkhals/.kobra-ui-backups/journal.json'
ssh $P 'cd /useremain/tmp/kobra-deploy && sh rollback.sh --to 2'
```

## Manual install

Use this only when the transaction can't be used (see the known issue above). Do it with the printer idle.

```sh
ssh $P 'cd /useremain/home/rinkhals/apps && cp -a 90-kobra-ui 90-kobra-ui.bak-$(date +%Y%m%d%H%M) && touch 90-kobra-ui.bak-*/.disabled'
ssh $P 'cd /useremain/home/rinkhals/apps/90-kobra-ui && sh app.sh stop'
scp -O -r app/. $P:/useremain/home/rinkhals/apps/90-kobra-ui/
ssh $P 'cd /useremain/home/rinkhals/apps/90-kobra-ui && chmod 755 boot-player hero_tint_worker && sh app.sh start'
```

Then confirm there's exactly one `python main.py`, Home is on screen, and both logs are free of tracebacks. To
undo, stop the app, swap the backup directory back in, remove its `.disabled` marker, and start it.

## If the screen stays blank

If SSH works, try a rollback first. If rollback can't produce a working screen, run
`sh stock-screen.sh --dry-run` on the printer for the stock-screen steps (disable the app, restart while idle).
If SSH is unreachable, wait until the printer is idle and boot with an empty `.disable-rinkhals` file at the root
of a FAT32 USB stick. Remove the stick before the next boot to return to Rinkhals.

## Interrupted deployments

A power cut right after the exchange can boot the new tree before its trial passed. The journal still records
the previous build for `rollback.sh`. A reboot clears the tmpfs panel lock. If the printer stayed up and a stale
lock blocks recovery, check that the process named in `/tmp/panel.lock/owner` has exited before removing the
lock.

## Rehearse on the host

```sh
KOBRA_PYTHON311=/path/to/python3.11 python3 -B deploy/dry-run.py
```

This builds packages and a fake printer root with a fake Moonraker on :7125 (the port must be free). It then
checks:

- package modes, exclusions and bytecode, plus rejection of an archive with a missing lazy import;
- deploy, latest and named rollback, and the stock-screen dry run;
- rejection of a corrupted archive before any backup or stop;
- a failure or SIGKILL injected after every step, which must leave a complete live tree;
- health-check rejections (traceback, not ready, no KMS), and a crash three seconds after Home triggering a
  verified rollback;
- backup retention, flash-space thresholds and clock skew;
- preflight blocks while printing, heating or drying, and preservation of a foreign lock.
