#!/bin/bash
# Session B: start flow (redo), print family, dialogs, errors, offline (baseline = deployed app)
source /home/z/kobra/scratch/design/tools/lib.sh
prep
lock || exit 75
trap restore EXIT
fake '{"status": {}}'
startapp
sleep 14
tap 300 30 0.1 1.0            # warm-up touch on inert top-bar text (first touch after start can be lost)
tap 300 30 0.1 1.0
taphold_bg 342 344 1.0; sleep 0.45; shot b01-home-pressed-primary; sleep 1.6
shot b02-start
tap 285 219 0.1 1.2; shot b03-start-slot-picker
tap 400 338 0.1 1.0
taphold_bg 371 428 0.75; sleep 0.45; shot b04-start-delete-holding; sleep 0.8
tap 621 428 0.1 0.7; shot b05-home-pending-start
sleep 2; shot b06-home-pending-start-2
F=$(ssh kobra "ls /userdata/app/gk/printer_data/gcodes | grep 'Base plinth' | head -1")
log "file: $F"
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 30, \"message\": \"\", \"info\": {\"current_layer\": 0, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.0}, \"display_status\": {\"progress\": 0.0}, \"heater_bed\": {\"temperature\": 41.0, \"target\": 60.0}, \"extruder\": {\"temperature\": 140.0, \"target\": 220.0}}}"
sleep 4; shot b07-print-starting
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 2400, \"message\": \"\", \"info\": {\"current_layer\": 48, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.38}, \"display_status\": {\"progress\": 0.38}, \"heater_bed\": {\"temperature\": 60.0, \"target\": 60.0}, \"extruder\": {\"temperature\": 220.0, \"target\": 220.0}}}"
sleep 3; shot b08-print
tap 530 426 0.1 1.0; shot b09-tune
tap 400 309 0.1 1.0
taphold_bg 703 426 0.7; sleep 0.4; shot b10-print-stop-holding; sleep 0.8
tap 80 34 0.1 1.5; shot b11-home-printing
tap 52 126 0.1 1.5; shot b12-filament-printing
tap 52 286 0.1 1.5; shot b13-controls-printing
tap 412 88 0.1 1.2; shot b14-move-printing
tap 52 46 0.1 1.2
tap 342 344 0.1 1.5; shot b15-print-again
fake "{\"status\": {\"print_stats\": {\"state\": \"paused\", \"filename\": \"$F\", \"print_duration\": 2460, \"message\": \"Filament runout on slot 2: load a new spool into the ACE and press Resume to continue printing\", \"info\": {\"current_layer\": 49, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.39}, \"display_status\": {\"progress\": 0.39}, \"heater_bed\": {\"temperature\": 60.0, \"target\": 60.0}, \"extruder\": {\"temperature\": 220.0, \"target\": 220.0}}}"
sleep 3; shot b16-paused
fake "{\"status\": {\"print_stats\": {\"state\": \"complete\", \"filename\": \"$F\", \"print_duration\": 3923, \"message\": \"\", \"info\": {\"current_layer\": 119, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 1.0}, \"display_status\": {\"progress\": 1.0}, \"heater_bed\": {\"temperature\": 48.0, \"target\": 0.0}, \"extruder\": {\"temperature\": 90.0, \"target\": 0.0}}}"
sleep 3; shot b17-done
tap 676 426 0.1 1.5; shot b18-home-after-done
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 1800, \"message\": \"\", \"info\": {\"current_layer\": 60, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.52}, \"display_status\": {\"progress\": 0.52}}}"
sleep 3
fake "{\"status\": {\"print_stats\": {\"state\": \"cancelled\", \"filename\": \"$F\", \"print_duration\": 1830, \"message\": \"\", \"info\": {\"current_layer\": 60, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.52}, \"display_status\": {\"progress\": 0.52}}}"
sleep 3; shot b19-stopped
tap 676 426 0.1 1.0
fake "{\"status\": {\"print_stats\": {\"state\": \"printing\", \"filename\": \"$F\", \"print_duration\": 600, \"message\": \"\", \"info\": {\"current_layer\": 12, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.1}, \"display_status\": {\"progress\": 0.1}}}"
sleep 3
fake "{\"status\": {\"print_stats\": {\"state\": \"error\", \"filename\": \"$F\", \"print_duration\": 610, \"message\": \"Heater extruder not heating at expected rate. See the 'verify_heater' section in docs/Config_Reference.md for the parameters that control this check.\", \"info\": {\"current_layer\": 12, \"total_layer\": 119}}, \"virtual_sdcard\": {\"progress\": 0.1}, \"display_status\": {\"progress\": 0.1}}}"
sleep 3; shot b20-print-failed
fake '{"status": {"webhooks": {"state": "shutdown", "state_message": "MCU mcu shutdown: Timer too close\nThis often indicates the host computer is overloaded. Check for other processes consuming excessive CPU time, high swap usage, disk errors, overheating, unstable voltage, or similar system problems on the host computer.\nOnce the underlying issue is corrected, use the FIRMWARE_RESTART command to reset the firmware, reload the config, and restart the host software."}}}'
sleep 3; shot b21-printer-stopped
fake '{"status": {"webhooks": {"state": "startup", "state_message": "Printer is starting"}}}'
sleep 3; shot b22-startup
fake '{"status": {}}'
sleep 3
tap 400 400 0.1 0.5
tap 52 286 0.1 1.5
tap 412 88 0.1 1.2
fake '{"status": {}, "post_error": "Must home axis first: 0.000 0.000 0.000 [0.000]"}'
tap 451 162 0.1 1.5; shot b23-error-card
tap 400 400 0.1 1.0
fake '{"down": true}'
sleep 14; shot b24-offline
sleep 40; shot b25-offline-long
log done-b
