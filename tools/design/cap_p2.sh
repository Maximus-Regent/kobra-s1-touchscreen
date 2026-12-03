#!/bin/bash
# Prototype session P2: start flow, print family, dialogs, errors, offline.
export OUT=/home/z/kobra/scratch/design/after-proto
source /home/z/kobra/scratch/design/tools/lib.sh
R=${ROUND:-r1}
prep
read PG POS SHAFT < <(ssh kobra "ls /userdata/app/gk/printer_data/gcodes" | python3 /home/z/kobra/scratch/design/tools/findfile.py _ABS_)
log "ABS file: page $PG pos $POS $SHAFT"
lock || exit 75
trap restore EXIT
fake '{"status": {}}'
startapp /tmp/design
sleep 16
tap 300 30 0.1 1.0
tap 300 30 0.1 1.0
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
ssh kobra 'grep -B2 -A12 Traceback /tmp/kobra-ui.log | tail -60'
log done-p2
