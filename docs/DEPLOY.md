# Deploy and rollback

> [!IMPORTANT]
> The tooling in [`deploy/`](../deploy/) is a **release candidate**. It has passed a full host rehearsal against
> a fake printer root (`deploy/tests/dry-run.py`). Always deploy with the printer idle, and keep the verified backup
> until the new build has been through a cold boot and a print.

This procedure updates an **enabled, running** Rinkhals app at `/useremain/home/rinkhals/apps/90-kobra-ui/`.
The first install uses [Install Kobra screen](INSTALL.md). See the [owner guide](../deploy/README.md) for
the concise update, cold-boot check and emergency recovery commands.

## Prerequisites

- A printer running Anycubic firmware 2.7.2.7 with Rinkhals `20261123_01_test` (or a compatible build), reachable over
  SSH as root (`root@<printer-ip>`).
- On the build host (Linux or WSL): CPython **3.11** with SSL, plus the host build of the Rinkhals LVGL Python
  binding and its CFFI module. The packager imports every module from a fresh extraction to catch missing files.
  It also compiles bytecode that must match the printer's Python, so it checks the magic number `a70d0d0a`.
- Free flash on `/useremain`: about three times the tarball size plus the current app's backup. A 61 MiB tar
  needs ~245 MiB free after upload.
- An idle printer with an empty print queue, all heater targets at zero, and the ACE and MMU idle. The preflight
  accepts `standby`, `complete`, `cancelled` and `error` only after the other idle checks pass. Hold new print
  submissions until the transaction finishes.

## 1. Build a package

```sh
bash scripts/verify.sh                             # manifest + syntax check
export KOBRA_PYTHON311=/path/to/python3.11
sh deploy/build-package.sh app --host-path /path/to/host/lvgl-binding --output-dir dist
```

The builder copies the app tree and leaves out host tooling, caches, C sources and docs. It sets the executable
bits on `boot-player` and `hero_tint_worker`, checks the ARM ELF headers of the native files, precompiles
CPython 3.11 bytecode and import-checks the exact extracted payload. The output is
`dist/kobra-ui-<stamp>.tar` with an adjacent `.sha256`.

`fx_snapshot.so` is required at the app root and must match the pinned SHA-256 `b0cab191175b…` (see
[`native/fx_snapshot/`](../native/fx_snapshot/README.md)). Without it, stock LVGL can't take snapshots and the app
falls back to normal rail navigation, with no slides or fades. `libinstant_fx.so` is optional. When present, the
builder includes and verifies it.

The stock Rinkhals LVGL is the default and recommended choice. To opt into a tuned LVGL build, stage
`artifacts/tuned/lvgl/` in the app tree and pass `--with-tuned-lvgl --host-lvgl-so <host .so>`.

## 2. Deploy

```sh
P='root@<printer-ip>'
PKG='dist/kobra-ui-<stamp>.tar'
ssh $P 'mkdir -p /useremain/tmp/kobra-deploy'
scp -O deploy/{deploy.sh,rollback.sh,stock-screen.sh,transaction.py,tree.py,journal.py,printer_idle.py,stockload_idle.py} \
    "$PKG" "$PKG.sha256" $P:/useremain/tmp/kobra-deploy/
run=$(ssh $P "cd /useremain/tmp/kobra-deploy && sh deploy.sh '$(basename "$PKG")'" |
      sed -n 's/^Trial started in background\. Results: //p')
echo "$run"
```

The transaction runs **in the background on the printer**, so it survives an SSH disconnect. It works through
these steps:

1. **Preflight.** Moonraker must report an empty queue, an idle printer in an accepted state, zero heater targets,
   and no ACE or MMU activity. The panel lock must be free, and there must be enough flash and `MemAvailable`.
2. **Backup.** The live app is copied to a verified, journaled backup under
   `/useremain/home/rinkhals/.kobra-ui-backups/`, outside the Rinkhals app list. Thumbnail caches are excluded.
3. **Stage.** The tarball is checked against its `.sha256`, extracted, and verified file by file.
4. **Swap.** Everything is flushed to flash. One `renameat2(RENAME_EXCHANGE)` then swaps the live and staged
   trees together on ext4, so the live path always holds a complete tree.
5. **Health trial.** This is a warm start. The same deployed `main.py` PID must stay healthy for at least 20 s,
   with Home drawn, a touch-grab marker for that PID, KMS active, and median `MemAvailable` above 60 MiB. The
   trial rejects startup crashes and a fresh `Using normal rail navigation` log line, which means snapshot
   navigation is unavailable. `--health-seconds 30` extends the window. A failure restores and verifies
   the previous build automatically.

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
The journal keeps two verified backups and protects the active and default rollback references. To select an
older retained build, list the recorded sequences and pass a build number:

```sh
ssh $P 'cd /useremain/tmp/kobra-deploy && sh rollback.sh --list'
ssh $P 'cd /useremain/tmp/kobra-deploy && sh rollback.sh --to 2'
```

If the journal or backup directory was lost, run `sh rollback.sh --rebuild-journal` from the same directory.
After a healthy observation of the running app, this adopts it as build 1 and preserves surviving unindexed
copies under `orphaned-*`. The next deployment creates a new verified rollback backup.

## Manual install

Use this only when the transaction can't be used. Do it with the printer idle.

```sh
ssh $P 'cd /useremain/home/rinkhals && mkdir -p .kobra-ui-manual-backups && cp -a apps/90-kobra-ui .kobra-ui-manual-backups/90-kobra-ui-$(date +%Y%m%d%H%M%S)'
ssh $P 'cd /useremain/home/rinkhals/apps/90-kobra-ui && sh app.sh stop'
scp -O -r app/. $P:/useremain/home/rinkhals/apps/90-kobra-ui/
ssh $P 'cd /useremain/home/rinkhals/apps/90-kobra-ui && chmod 755 boot-player hero_tint_worker && sh app.sh start'
```

Then confirm there's exactly one `python main.py`, Home is on screen, and both logs are free of tracebacks. To
undo, stop the app, move the saved copy from `.kobra-ui-manual-backups/` back into place, and start it.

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
KOBRA_PYTHON311=/path/to/python3.11 python3 -B deploy/tests/dry-run.py
```

This builds packages and a fake printer root with a fake Moonraker on :7125 (the port must be free). It then
checks:

- package modes, exclusions and bytecode, plus rejection of an archive with a missing lazy import;
- deploy, latest and named rollback, and the stock-screen dry run;
- rejection of a corrupted archive before any backup or stop;
- a failure or SIGKILL injected after every step, which must leave a complete live tree;
- health-check rejections (traceback, not ready, no KMS), and a crash three seconds after Home triggering a
  verified rollback;
- backup retention, missing-journal recovery, flash-space thresholds and clock skew;
- deploy and rollback in accepted terminal states, rejection of active ACE/MMU operations, and preservation of a
  foreign lock.
