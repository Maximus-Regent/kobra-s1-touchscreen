#!/bin/bash
# Session A: browse screens, start flow, toasts, filament states (baseline = deployed app)
source /home/z/kobra/scratch/design/tools/lib.sh
prep
lock || exit 75
trap restore EXIT
IDLE='{"status": {}}'
fake "$IDLE"
startapp
sleep 12
shot a01-home-idle
taphold_bg 342 344 1.0; sleep 0.45; shot a02-home-pressed-primary; sleep 1.5
shot a03-start-ok
tap 285 219 0.1 1.2; shot a04-start-slot-picker
tap 400 338 0.1 1.0
taphold_bg 371 428 0.75; sleep 0.45; shot a05-start-delete-holding; sleep 0.8
tap 621 428 0.1 0.8; shot a06-home-pending-start
sleep 2; shot a07-home-pending-start-later
TS=$(date +%s)
tap 52 206 0.1 2.0; shot a08-files-p1
tap 750 86 0.1 1.5; shot a09-files-p2
tap 750 86 0.1 1.5; shot a09b-files-p3
tap 293 86 0.1 1.5; shot a10-files-az
tap 229 207 0.1 1.5; shot a11-start-while-pending
tap 52 126 0.1 1.5; shot a12-filament
tap 703 179 0.1 1.2; shot a13-filament-empty-slot
tap 52 286 0.1 1.5; shot a14-controls-temp
tap 412 88 0.1 1.2; shot a15-controls-move
tap 451 162 0.1 0.6; shot a16-info-banner
tap 52 434 0.1 1.5; shot a17-settings
# pending start times out at 100 s -> error card
while [ $(( $(date +%s) - TS )) -lt 104 ]; do sleep 2; done
sleep 1; shot a18-error-card
tap 400 400 0.1 1.0
fake '{"status": {"mmu_machine": {"unit_0": {"dryer_status": "drying", "dryer_target_temp": 45, "dryer_temp": 0, "dryer_remaining": 0}}}}'
tap 52 126 0.1 3.0; shot a19-filament-dryer-on
fake "$IDLE"
tap 202 179 0.1 1.2
tap 229 428 0.1 1.0; shot a20-filament-loading-busy
sleep 1; shot a21-filament-loading-busy2
log done-a
