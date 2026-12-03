#!/bin/bash
# Prototype session P1: browse screens, thumbnails, press states, banner + error card, icon format A/B.
export OUT=/home/z/kobra/scratch/design/after-proto
source /home/z/kobra/scratch/design/tools/lib.sh
R=${ROUND:-r1}
prep
lock || exit 75
trap restore EXIT
fake '{"status": {}}'
startapp /tmp/design
sleep 16
ssh kobra 'grep -c Traceback /tmp/kobra-ui.log; tail -5 /tmp/design.out'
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
ssh kobra 'grep -B2 -A12 Traceback /tmp/kobra-ui.log | tail -60; ls /tmp/design/cache/thumbs | wc -l'
# icon format A/B: same screens with ARGB8888 icons
startapp /tmp/design KOBRA_ICON_FMT=ARGB
sleep 16
tap 300 30 0.1 1.0
tap 52 284 0.1 1.5; shot $R-p19-controls-argb-icons
tap 52 44 0.1 2.0; shot $R-p20-home-argb-icons
log done-p1
