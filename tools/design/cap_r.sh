#!/bin/bash
if [[ ${ROUND:-r3} == r3 ]]; then
  exec bash /home/z/kobra/scratch/design/tools/cap_r3.sh "${1:-browse}"
fi
# Prototype round: browse screens + thumbnails (p*), then start flow, print family, errors, offline (q*). One lock hold.
export OUT=/home/z/kobra/scratch/design/after-proto
source /home/z/kobra/scratch/design/tools/lib.sh
R=${ROUND:-r1}
prep
read PG POS SHAFT < <(ssh kobra "ls /userdata/app/gk/printer_data/gcodes" | python3 /home/z/kobra/scratch/design/tools/findfile.py _ABS_)
log "ABS file: page $PG pos $POS $SHAFT"
lock || exit 75
trap restore EXIT
bash /home/z/kobra/scratch/design/tools/stage.sh | tail -2   # stage the latest prototype now that the panel is ours
ssh kobra 'cd /useremain/home/rinkhals/apps/90-kobra-ui && sh app.sh stop >/dev/null 2>&1; cd /useremain/tmp/design/app && KOBRA_CACHE=/useremain/tmp/design nice -n 19 python prewarm.py'
fake '{"status": {}}'
startapp /useremain/tmp/design/app ${APPENV:-}
sleep 16
ssh kobra 'grep -c Traceback /tmp/design/app.log; tail -3 /tmp/design.out'; memcheck
tap 300 30 0.1 1.0
tap 300 30 0.1 1.0
shot $R-p01-home-first
tap 52 204 0.1 0.3; shot $R-p02-files-loading
sleep 14; shot $R-p03-files
tap 756 96 0.1 10; shot $R-p04-files-p2
tap 194 96 0.1 8; shot $R-p05-files-az
tap 194 96 0.1 2
tap 228 210 0.1 5; shot $R-p06-start
tap 284 238 0.1 1.2; shot $R-p07-start-slot-picker
tap 400 340 0.1 1.0
taphold_bg 228 428 0.75; sleep 0.45; shot $R-p08-start-delete-holding; sleep 0.8
tap 52 124 0.1 1.5; shot $R-p09-filament
tap 704 186 0.1 1.2; shot $R-p10-filament-slot4
tap 52 284 0.1 1.5; shot $R-p11-controls-temp
tap 392 96 0.1 1.2; shot $R-p12-controls-move
tap 464 172 0.1 0.8; shot $R-p13-info-banner
fake '{"status": {}, "post_error": "Must home axis first: 0.000 0.000 0.000 [0.000]"}'
tap 232 172 0.1 1.5; shot $R-p14-error-card
tap 400 440 0.1 1.0
fake '{"status": {}}'
tap 52 436 0.1 1.5; shot $R-p15-settings
tap 52 44 0.1 2.5; shot $R-p16-home
taphold_bg 604 276 1.0; sleep 0.45; shot $R-p17-home-pressed-primary; sleep 1.8
shot $R-p18-start-from-home
ssh kobra 'grep -B2 -A12 Traceback /tmp/design/app.log | tail -40; ls /useremain/tmp/design/thumbs | wc -l'; memcheck
# a file whose material isn't loaded: the problem state on Start
tap 52 204 0.1 1.5
tap 194 96 0.1 2.0
for i in $(seq 1 ${PG:-0}); do tap 756 96 0.1 1.2; done
sleep 4
tap $((228 + (${POS:-0} % 3) * 224)) $((210 + (${POS:-0} / 3) * 172)) 0.1 5; shot $R-q01-start-problem
tap 52 44 0.1 2.0
tap 604 276 0.1 3.0; shot $R-q02-start
tap 564 428 0.1 0.8; shot $R-q03-home-pending-start
sleep 2.5; shot $R-q04-home-pending-start-2
F=$(ssh kobra "ls /userdata/app/gk/printer_data/gcodes | grep 'Base plinth' | head -1")
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 30, \"message\": \"\", \"info\": {\"current_layer\": 0, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.0}, \"display_status\": {\"progress\": 0.0}, \"heater_bed\": {\"temperature\": 41.0, \"target\": 60.0}, \"extruder\": {\"temperature\": 140.0, \"target\": 220.0}}}"
sleep 4; shot $R-q05-print-starting
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 2400, \"message\": \"\", \"info\": {\"current_layer\": 48, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.38}, \"display_status\": {\"progress\": 0.38}, \"heater_bed\": {\"temperature\": 60.0, \"target\": 60.0}, \"extruder\": {\"temperature\": 220.0, \"target\": 220.0}}}"
sleep 3; shot $R-q06-print
tap 528 428 0.1 1.0; shot $R-q07-tune
tap 400 312 0.1 1.0
taphold_bg 704 428 0.7; sleep 0.45; shot $R-q08-print-stop-holding; sleep 0.8
tap 76 32 0.1 2.0; shot $R-q09-home-printing
tap 52 124 0.1 1.5; shot $R-q10-filament-printing
tap 52 284 0.1 1.5; shot $R-q11-controls-printing
tap 392 96 0.1 1.2; shot $R-q12-move-printing
tap 52 44 0.1 1.5
tap 604 276 0.1 1.5
fake "{\"status\": {\"print_stats\": {\"state\": \"paused\", \"filename\": \"$F\", \"print_duration\": 2460, \"message\": \"Filament runout on slot 2: load a new spool into the ACE and press Resume to continue printing\", \"info\": {\"current_layer\": 49, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.39}, \"display_status\": {\"progress\": 0.39}, \"heater_bed\": {\"temperature\": 60.0, \"target\": 60.0}, \"extruder\": {\"temperature\": 220.0, \"target\": 220.0}}}"
sleep 3; shot $R-q13-paused
fake "{\"status\": {\"print_stats\": {\"state\": \"complete\", \"filename\": \"$F\", \"print_duration\": 3923, \"message\": \"\", \"info\": {\"current_layer\": 119, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 1.0}, \"display_status\": {\"progress\": 1.0}, \"heater_bed\": {\"temperature\": 48.0, \"target\": 0.0}, \"extruder\": {\"temperature\": 90.0, \"target\": 0.0}}}"
sleep 6; shot $R-q14-done
tap 690 428 0.1 1.5; shot $R-q15-home-after-done
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 1800, \"message\": \"\", \"info\": {\"current_layer\": 60, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.52}, \"display_status\": {\"progress\": 0.52}}}"
sleep 3
fake "{\"status\": {\"print_stats\": {\"state\": \"cancelled\", \"filename\": \"$F\", \"print_duration\": 1830, \"message\": \"\", \"info\": {\"current_layer\": 60, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.52}, \"display_status\": {\"progress\": 0.52}}}"
sleep 3; shot $R-q16-stopped
tap 690 428 0.1 1.0
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 600, \"message\": \"\", \"info\": {\"current_layer\": 12, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.1}, \"display_status\": {\"progress\": 0.1}}}"
sleep 3
fake "{\"status\": {\"print_stats\": {\"state\": \"error\", \"filename\": \"$F\", \"print_duration\": 610, \"message\": \"Heater extruder not heating at expected rate. See the 'verify_heater' section in docs/Config_Reference.md for the parameters that control this check.\", \"info\": {\"current_layer\": 12, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.1}, \"display_status\": {\"progress\": 0.1}}}"
sleep 3; shot $R-q17-print-failed
fake '{"status": {"webhooks": {"state": "shutdown", "state_message": "MCU mcu shutdown: Timer too close\nThis often indicates the host computer is overloaded. Check for other processes consuming excessive CPU time, high swap usage, disk errors, overheating, unstable voltage, or similar system problems on the host computer.\nOnce the underlying issue is corrected, use the FIRMWARE_RESTART command to reset the firmware, reload the config, and restart the host software."}}}'
sleep 3; shot $R-q18-printer-stopped
fake '{"status": {"webhooks": {"state": "startup", "state_message": "Printer is starting"}}}'
sleep 3; shot $R-q19-startup
fake '{"status": {}}'
sleep 3
tap 400 400 0.1 0.5
fake '{"down": true}'
sleep 14; shot $R-q20-offline
sleep 40; shot $R-q21-offline-long
ssh kobra 'grep -B2 -A12 Traceback /tmp/design/app.log | tail -60'
log done-round
