#!/bin/bash
# Reviewer panel session: full-app walk on tuned vs stock LVGL, screenshots + RSS + tracebacks.
# Usage: bash walk.sh SESSION   (run in WSL). Waits for queue head + lock, restores the app on exit.
set -u
ME=review-lvglbuild
S=${1:-walk1}
R=/home/z/kobra/scratch/review/lvglbuild
OUT=$R/results/$S
SRC=/home/z/kobra/scratch/perf/lvglbuild
DISK=/useremain/tmp/$ME
RT=/tmp/$ME
DEP=/useremain/home/rinkhals/apps/90-kobra-ui
mkdir -p "$OUT"
LOG=$OUT/session.log
k() { ssh -o BatchMode=yes -o ConnectTimeout=10 kobra "$@"; }
say() { echo "$(date +%H:%M:%S) $*" | tee -a "$LOG"; }

# ---- prep (no lock needed)
say "staging"
k "mkdir -p $DISK/app/artifacts/tuned/lvgl $RT" || exit 1
sed -e "s#/tmp/kobra-ui-app.pid#$RT/app.pid#" -e "s#/tmp/kobra-ui.log#$RT/app.log#" "$SRC/main.py" > "$OUT/main.staged.py"
grep -q "$RT/app.pid" "$OUT/main.staged.py" && grep -q "$RT/app.log" "$OUT/main.staged.py" || { say "sed failed"; exit 1; }
scp -q "$OUT/main.staged.py" kobra:$DISK/app/main.py
scp -q "$SRC/moon.py" kobra:$DISK/app/moon.py
scp -q "$SRC/artifacts/tuned/lvgl/__init__.py" "$SRC/artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so" kobra:$DISK/app/artifacts/tuned/lvgl/
k "cd $DISK/app && ln -sfn $DEP/fonts fonts && sha256sum artifacts/tuned/lvgl/*" | tee -a "$LOG"
FN=$(k "wget -q -T 5 -O - http://127.0.0.1:7125/server/files/list" | python3 -c "import json,sys;d=json.load(sys.stdin)['result'];d.sort(key=lambda f:-f.get('modified',0));print(d[0]['path'])")
say "fake filename: $FN"

# ---- wait for turn
take() {
  k "python -c '
import os, fcntl, sys
fd = os.open(\"/tmp\", os.O_RDONLY); fcntl.flock(fd, fcntl.LOCK_EX)
try:
    q = open(\"/tmp/panel.next\").read().splitlines()
except OSError:
    q = []
q = [l for l in q if l.strip()]
if q and not q[0].startswith(\"$ME \"):
    print(\"WAIT head=\" + q[0]); sys.exit(1)
try:
    os.mkdir(\"/tmp/panel.lock\")
except OSError:
    print(\"WAIT lock=\" + open(\"/tmp/panel.lock/owner\").read().strip()); sys.exit(1)
import time
open(\"/tmp/panel.lock/owner\", \"w\").write(\"$ME %d\n\" % time.time())
q = q[1:] if q else q
if q:
    open(\"/tmp/panel.next\", \"w\").write(\"\n\".join(q) + \"\n\")
elif os.path.exists(\"/tmp/panel.next\"):
    os.remove(\"/tmp/panel.next\")
print(\"GOT\")
'"
}
until r=$(take); echo "$r" | grep -q GOT; do say "$r"; sleep 30; done
say "LOCK TAKEN"
T0=$(date +%s)

restore() {
  say "restoring"
  k "for f in $RT/app.pid $RT/fake.pid; do p=\$(cat \$f 2>/dev/null); [ -n \"\$p\" ] && kill -9 \$p 2>/dev/null; done; rm -f /tmp/fake.json
     cd $DEP && sh app.sh start" 2>&1 | tee -a "$LOG"
  sleep 16
  k "n=0; for p in \$(ps | grep 'python main.py' | grep -v grep | awk '{print \$1}'); do echo \"pid \$p cwd \$(readlink /proc/\$p/cwd)\"; n=\$((n+1)); done; echo count=\$n; ps | grep K3SysUi | grep -v grep | head -1" | tee -a "$LOG"
  ok=$(k "n=0; for p in \$(ps | grep 'python main.py' | grep -v grep | awk '{print \$1}'); do [ \"\$(readlink /proc/\$p/cwd)\" = $DEP ] && n=\$((n+1)); done; echo \$n")
  if [ "$ok" = 1 ]; then
    k "rm -rf /tmp/panel.lock $RT $DISK" && say "RESTORED (1 deployed main.py), lock released, files cleaned"
  else
    say "RESTORE CHECK FAILED ok=$ok - lock kept"; k "echo 'BROKEN $ME $(date +%s)' > /tmp/panel.lock/owner"
  fi
  say "hold seconds: $(( $(date +%s) - T0 ))"
}
trap restore EXIT

pre=$(k "grep MemAvailable /proc/meminfo | awk '{print \$2}'; ps | grep K3SysUi | grep -v grep | wc -l")
say "pre: $pre"
set -- $pre
[ "$1" -gt 60000 ] && [ "$2" -ge 1 ] || { say "precondition failed"; exit 1; }

k "cd $DEP && sh app.sh stop; sleep 1; ps | grep 'python main.py' | grep -v grep" | tee -a "$LOG"
k "ps | grep fakemoon | grep -v grep | awk '{print \$1}' | while read p; do echo existing-fakemoon \$p; done
   echo '{}' > /tmp/fake.json; nohup python /tmp/fakemoon.py >/tmp/fakemoon.out 2>&1 </dev/null & echo \$! > $RT/fake.pid" | tee -a "$LOG"

shot() {  # NAME
  k "dd if=/dev/fb0 bs=3200 count=480 2>/dev/null" > "$OUT/$1.raw"
  python3 -c "
import sys; from PIL import Image
d=open(sys.argv[1],'rb').read(); im=Image.frombuffer('RGBX',(800,480),d,'raw','BGRX',0,1).convert('RGB').rotate(180)
im.save(sys.argv[2])" "$OUT/$1.raw" "$OUT/$1.png" && rm -f "$OUT/$1.raw"
}
sample() {  # ARM STEP
  k "p=\$(cat $RT/app.pid 2>/dev/null); echo \"\$(grep -E 'VmRSS|VmHWM' /proc/\$p/status 2>/dev/null | awk '{print \$2}' | tr '\n' ' ')\$(grep MemAvailable /proc/meminfo | awk '{print \$2}') \$( [ -d /proc/\$p ] && echo alive || echo DEAD)\"" | sed "s/^/$1 $2 /" | tee -a "$OUT/mem.tsv"
}
fake() { k "echo '$1' > /tmp/fake.json"; }
touch_() { k "python /tmp/ktouch.py $*"; }

PRINTING='{"status":{"print_stats":{"state":"printing","filename":"'$FN'","print_duration":2400,"message":"","info":{"current_layer":48,"total_layer":119}},"virtual_sdcard":{"progress":0.38},"display_status":{"progress":0.38}}}'
PAUSED=${PRINTING/\"printing\"/\"paused\"}
DONE=${PRINTING/\"printing\"/\"complete\"}
ERROR='{"status":{"print_stats":{"state":"error","filename":"'$FN'","print_duration":2400,"message":"Review test: nozzle clog detected","info":{"current_layer":48,"total_layer":119}},"virtual_sdcard":{"progress":0.38},"display_status":{"progress":0.38}}}'

run_arm() {  # ARM
  local arm=$1 env=""
  [ "$arm" = stock ] && env="KOBRA_LVGL_STOCK=1"
  fake '{}'
  k "rm -f $RT/app.log; cd $DISK/app && $env KOBRA_MOONRAKER=http://127.0.0.1:7199 TZ='EST5EDT,M3.2.0,M11.1.0' nohup nice -n 10 python main.py >$RT/out.txt 2>&1 </dev/null &"
  sleep 12
  k "p=\$(cat $RT/app.pid); grep -o '/[^ ]*lvgl-arm-linux-uclibc.so' /proc/\$p/maps | sort -u" | sed "s/^/$arm lib: /" | tee -a "$LOG"
  sample $arm start
  step() {  # NAME ACTION...
    local name=$1; shift
    "$@"; sleep 3
    shot "${arm}_$name"; sample $arm $name
    local ma=$(tail -1 "$OUT/mem.tsv" | awk '{print $(NF-1)}')
    if [ -z "$ma" ] || [ "$ma" -lt 60000 ]; then say "MemAvailable $ma < 60000: abort"; exit 1; fi
    if [ $(( $(date +%s) - T0 )) -gt 520 ]; then say "time budget hit: abort"; exit 1; fi
  }
  step home true
  step filament touch_ 52 126
  step files1 touch_ 52 205
  step files2 touch_ 748 86
  step files1b touch_ 680 86
  step start touch_ 226 207
  step slotpick touch_ 272 219
  step slotclose touch_ 400 338
  step startcancel touch_ 200 428
  step controls touch_ 52 286
  step settings touch_ 52 442
  step home2 touch_ 52 48
  step printing fake "$PRINTING"
  step tune touch_ 520 426
  step tuneclose touch_ 400 309
  step paused fake "$PAUSED"
  step done fake "$DONE"
  step error fake "$ERROR"
  step idle fake '{}'
  k "cat $RT/out.txt; grep -E 'ERROR|Traceback|WARNING' $RT/app.log | head -20; grep 'LVGL library' $RT/app.log" > "$OUT/${arm}_log.txt" 2>&1
  k "kill -9 \$(cat $RT/app.pid)"; sleep 2
}
run_arm tuned
run_arm stock
say "arms done"
k "cat /tmp/fake-posts.log 2>/dev/null | tail -5" | sed 's/^/posts: /' | tee -a "$LOG"
