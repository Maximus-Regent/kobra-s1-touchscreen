#!/bin/bash
# Shared panel helpers for the design track. Source me.
OUT=${OUT:-/home/z/kobra/scratch/design/before}
DEPLOY=/useremain/home/rinkhals/apps/90-kobra-ui
mkdir -p "$OUT"
log(){ echo "[$(date +%H:%M:%S)] $*"; }
lock(){
  # lead's FIFO queue (/tmp/panel.next, "<track> <ts>" per line): join it, take the lock only when first
  ssh kobra 'grep -q "^design " /tmp/panel.next 2>/dev/null || echo "design $(date +%s)" >> /tmp/panel.next'
  for i in $(seq 1 ${LOCK_TRIES:-220}); do
    r=$(ssh kobra 'f=/tmp/panel.next; first=$(head -1 $f 2>/dev/null | cut -d" " -f1); if [ -s $f ] && [ "$first" != design ]; then echo "queue: $(tr "
" " " < $f)"; elif mkdir /tmp/panel.lock 2>/dev/null; then echo "design $(date +%s)" > /tmp/panel.lock/owner; if [ "$first" = design ]; then sed -i 1d $f; [ -s $f ] || rm -f $f; fi; echo GOT; else echo "held by $(cat /tmp/panel.lock/owner)"; fi')
    if [ "$r" = GOT ]; then log "lock acquired"; T0=$(date +%s); return 0; fi
    [ $((i % 10)) = 1 ] && log "waiting: $r"
    sleep 30
  done
  return 1
}
# hard stop: never hold the panel more than ~9.5 min including the ~2.5 min restore
budget(){ if [ $(( $(date +%s) - ${T0:-$(date +%s)} )) -gt ${HOLD_MAX:-420} ]; then log "time budget hit, stopping"; exit 0; fi; }
fake(){ ssh kobra "cat > /tmp/fake.json" <<<"$1"; }
# start fake moonraker + an app (dir $1, default deployed) with extra env $2
startapp(){
  ssh kobra 'mkdir -p /useremain/tmp/design'
  local dir=${1:-$DEPLOY} env=${2:-}
  ssh kobra "cd $DEPLOY && sh app.sh stop >/dev/null 2>&1; for p in \$(ps | grep -E 'kobra-ui.sh|python main.py|python wrap|fakemoon' | grep -v grep | awk '{print \$1}'); do kill -9 \$p; done; rm -f /tmp/fake-posts.log; nohup python /tmp/fakemoon.py >/tmp/fakemoon.out 2>&1 </dev/null & cd $dir; $env KOBRA_CACHE=/useremain/tmp/design KOBRA_MOONRAKER=http://127.0.0.1:7199 KOBRA_DIM_AFTER=900 TZ='EST5EDT,M3.2.0,M11.1.0' nohup nice -n 10 python ${3:-main.py} >/tmp/design.out 2>&1 </dev/null &"
}
killapp(){ ssh kobra "for p in \$(ps | grep -E 'python main.py|python wrap' | grep -v grep | awk '{print \$1}'); do kill -9 \$p; done"; }
restore(){
  log "restoring normal app"
  ssh kobra "for p in \$(ps | grep -E 'python main.py|python wrap|fakemoon|ktouch' | grep -v grep | awk '{print \$1}'); do kill -9 \$p; done; rm -f /tmp/fake.json; cd $DEPLOY && sh app.sh start"
  for i in $(seq 1 30); do
    sleep 5
    if ssh kobra "ps | grep -E 'python main.py' | grep -v grep" >/dev/null; then log "normal app running"; break; fi
  done
  # lead rule: exactly one python main.py, and its cwd is the deployed dir
  sleep 2
  cw=$(ssh kobra "for p in \$(ps | grep 'python main.py' | grep -v grep | awk '{print \$1}'); do readlink /proc/\$p/cwd; done")
  if [ "$cw" = "$DEPLOY" ]; then log "verified: one python main.py in $DEPLOY"; else log "WARNING: python main.py cwd list: [$cw]"; fi
  ssh kobra 'cat /tmp/panel.lock/owner 2>/dev/null | grep -q "^design " && rm -rf /tmp/panel.lock && echo released'
  log "held $(( $(date +%s) - ${T0:-$(date +%s)} )) s"
}
shot(){
  budget
  ssh kobra 'LD_LIBRARY_PATH=/ac_lib/lib/third_lib /ac_lib/lib/third_bin/ffmpeg -loglevel error -y -f fbdev -i /dev/fb0 -frames:v 1 -vf vflip,hflip /useremain/tmp/design/dshot.bmp' && scp -q kobra:/useremain/tmp/design/dshot.bmp /tmp/dshot.bmp && ssh kobra 'rm -f /useremain/tmp/design/dshot.bmp' && python3 -c "import sys;from PIL import Image;Image.open(sys.argv[1]).save(sys.argv[2])" /tmp/dshot.bmp "$OUT/$1.png" && log "shot $1"
}
tap(){ ssh kobra "python /tmp/ktouch.py $1 $2 ${3:-0.1}"; sleep ${4:-1.2}; }
taphold_bg(){ ssh kobra "nohup python /tmp/ktouch.py $1 $2 $3 >/dev/null 2>&1 </dev/null &"; }
prep(){ scp -q /home/z/kobra/scratch/ktouch.py /home/z/kobra/scratch/fakemoon.py kobra:/tmp/; bash /home/z/kobra/scratch/design/tools/stage.sh >/dev/null; }
memcheck(){ ssh kobra "grep MemAvailable /proc/meminfo"; }
