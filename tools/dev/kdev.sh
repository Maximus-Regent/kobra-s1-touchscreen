#!/bin/bash
# kdev.sh deploy [DEMO]  -> copy app, (re)start supervisor
# kdev.sh shot NAME      -> screenshot panel to scratchpad/shots-app/NAME.png
SP=/home/z/kobra/scratch
APP="/home/z/kobra/project/app"
case "$1" in
deploy)
  scp -q "$APP"/main.py "$APP"/moon.py "$APP"/kobra-ui.sh "$APP"/app.sh kobra:/useremain/home/rinkhals/apps/90-kobra-ui/
  ssh kobra "for p in \$(ps | grep -E 'kobra-ui.sh|python main.py' | grep -v grep | awk '{print \$1}'); do kill \$p; done; sleep 1; cd /useremain/home/rinkhals/apps/90-kobra-ui; rm -f /tmp/kobra-ui.log; KOBRA_DEMO=$2 KOBRA_TAB=${4:-home} KOBRA_FILE=${5:-0} nohup ./kobra-ui.sh >/dev/null 2>&1 </dev/null & sleep ${3:-12}; tail -5 /tmp/kobra-ui.out 2>/dev/null; grep -i error /tmp/kobra-ui.log | tail -5"
  ;;
shot)
  mkdir -p $SP/shots-app
  ssh kobra 'LD_LIBRARY_PATH=/ac_lib/lib/third_lib /ac_lib/lib/third_bin/ffmpeg -loglevel error -y -f fbdev -i /dev/fb0 -frames:v 1 -vf vflip,hflip /tmp/shot.bmp' && scp -q kobra:/tmp/shot.bmp $SP/shots-app/$2.bmp && python3 -c "import sys;from PIL import Image;Image.open(sys.argv[1]).save(sys.argv[2])" $SP/shots-app/$2.bmp $SP/shots-app/$2.png && rm -f $SP/shots-app/$2.bmp && echo $SP/shots-app/$2.png
  ;;
esac
