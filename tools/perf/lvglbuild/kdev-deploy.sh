#!/bin/bash
# kdev.sh deploy [DEMO]  -> copy app, (re)start supervisor
# kdev.sh shot NAME      -> screenshot panel to scratchpad/shots-app/NAME.png
SP=/home/z/kobra/scratch
APP="/home/z/kobra/project/app"
case "$1" in
deploy)
  destination=/useremain/home/rinkhals/apps/90-kobra-ui
  tuned=0
  if [ "${KOBRA_LVGL_TUNED:-}" = 1 ]; then
    tuned=1
    package="$APP/artifacts/tuned"
    lib=lvgl-arm-linux-uclibc.so
    digest=$(sed -n "s/^_TUNED_SHA256 = '\([0-9a-f]*\)'$/\1/p" "$APP/lvgl_loader.py")
    printf '%s  %s\n' "$digest" "$package/$lib" | sha256sum -c - || exit 1
    ssh kobra "mkdir -p '$destination/artifacts/tuned'" || exit 1
    scp -q "$package/$lib" "kobra:$destination/artifacts/tuned/$lib.next" || exit 1
    scp -q "$package/LICENCE.txt" "$package/THIRD_PARTY_NOTICES.txt" "kobra:$destination/artifacts/tuned/" || exit 1
    ssh kobra "cd '$destination/artifacts/tuned' && mv '$lib.next' '$lib'" || exit 1
  fi
  scp -q "$APP"/*.py "$APP"/kobra-ui.sh "$APP"/app.sh "kobra:$destination/" || exit 1
  ssh kobra "cd '$destination' || exit 1; sh app.sh stop; test ! -e /tmp/kobra-ui.pid &&
    test ! -e /tmp/kobra-ui-app.pid && rm -f .lvgl-stock /tmp/kobra-ui.log || exit 1;
    KOBRA_LVGL_TUNED=$tuned KOBRA_DEMO=$2 KOBRA_TAB=${4:-home} KOBRA_FILE=${5:-0} nohup ./kobra-ui.sh >/dev/null 2>&1 </dev/null &
    sleep ${3:-12}; tail -5 /tmp/kobra-ui.out 2>/dev/null; grep -i error /tmp/kobra-ui.log | tail -5"
  ;;
shot)
  mkdir -p $SP/shots-app
  ssh kobra 'LD_LIBRARY_PATH=/ac_lib/lib/third_lib /ac_lib/lib/third_bin/ffmpeg -loglevel error -y -f fbdev -i /dev/fb0 -frames:v 1 -vf vflip,hflip /tmp/shot.bmp' && scp -q kobra:/tmp/shot.bmp $SP/shots-app/$2.bmp && python3 -c "import sys;from PIL import Image;Image.open(sys.argv[1]).save(sys.argv[2])" $SP/shots-app/$2.bmp $SP/shots-app/$2.png && rm -f $SP/shots-app/$2.bmp && echo $SP/shots-app/$2.png
  ;;
esac
