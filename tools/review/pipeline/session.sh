#!/bin/sh
# review-pipeline panel session (runs ON the printer). Robustness first, then interleaved A/B.
set -u
R=/tmp/review-pipeline; U=/useremain/tmp/review-pipeline; mkdir -p $U
DEP=/useremain/home/rinkhals/apps/90-kobra-ui
T0=$(date +%s); FM=; LOCKED=0
el() { echo $(( $(date +%s) - T0 )); }
say() { echo "[$(el)s] $*"; }
MA() { awk '/MemAvailable/{print $2}' /proc/meminfo; }
CMA() { awk '/CmaAllocated/{print $2}' /proc/meminfo; }
FB() { python $R/rp.py fb; }
nfb() { grep -c '^framebuffer\[' /sys/kernel/debug/dri/0/framebuffer; }
clients() { sed 1d /sys/kernel/debug/dri/0/clients | tr '\n' ';'; }
dep_pids() { for p in /proc/[0-9]*; do [ "$(readlink $p/cwd 2>/dev/null)" = "$DEP" ] || continue; tr '\000' ' ' < $p/cmdline 2>/dev/null | grep -q 'python main.py' && echo ${p##*/}; done; }
ours() { for p in $(ps | grep -E 'python (main|rp)\.py|ktouch' | grep -v grep | awk '{print $1}'); do c=$(readlink /proc/$p/cwd 2>/dev/null); case "$c" in $R|$R/*) echo $p;; esac; done; }
kill_ours() { for p in $(ours); do kill -9 $p 2>/dev/null; done; sleep 1; }
cleanup() {
  trap - EXIT INT TERM HUP
  kill_ours
  [ -n "$FM" ] && kill -9 $FM 2>/dev/null
  if [ $LOCKED -eq 1 ]; then
    if ! grep -q '^K3SysUi$' /proc/[0-9]*/comm 2>/dev/null; then echo 'K3SysUi MISSING - lock kept for lead'; exit 1; fi
    f=$(FB)
    if [ "$f" != "73 [fbcon] active=1" ]; then say "fb not restored ($f) - forcing lastclose restore"; (cd $R; python rp.py hold 0.2); say "now $(FB)"; fi
    (cd $DEP && sh app.sh start)
    i=0; while [ $i -lt 40 ]; do n=$(dep_pids | wc -l); [ "$n" -ge 1 ] && break; sleep 1; i=$((i+1)); done
    sleep 2
    say "restored deployed pids: $(dep_pids | tr '\n' ' ') (count $(dep_pids | wc -l)) fb: $(FB)"
    [ "$(dep_pids | wc -l)" -eq 1 ] && rm -rf /tmp/panel.lock && say released || say 'RESTORE PROBLEM - lock kept'
  fi
}
head=$(head -n1 /tmp/panel.next 2>/dev/null | cut -d' ' -f1)
if [ -n "$head" ] && [ "$head" != review-pipeline ]; then echo "NOTMYTURN $head"; exit 75; fi
mkdir /tmp/panel.lock 2>/dev/null || { echo "LOCKED $(cat /tmp/panel.lock/owner)"; exit 75; }
echo "review-pipeline $T0" > /tmp/panel.lock/owner; LOCKED=1
trap cleanup EXIT INT TERM HUP
[ -n "$head" ] && sed -i 1d /tmp/panel.next; [ -s /tmp/panel.next ] || rm -f /tmp/panel.next
say "acquired; MA=$(MA)"
grep -q '^K3SysUi$' /proc/[0-9]*/comm || { echo 'K3SysUi missing at start'; exit 1; }
[ "$(MA)" -gt 62000 ] || { echo "MemAvailable too low: $(MA)"; exit 1; }
(cd $DEP && sh app.sh stop)
i=0; while [ -n "$(dep_pids)" ] && [ $i -lt 8 ]; do sleep 1; i=$((i+1)); done
[ -n "$(dep_pids)" ] && { say "deployed app lingering after stop: $(dep_pids | tr '
' ' ') - kill -9"; for p in $(dep_pids); do kill -9 $p; done; sleep 2; }
[ -z "$(dep_pids)" ] || { echo "deployed app still running"; exit 1; }
for p in $(ps | grep fakemoon | grep -v grep | awk '{print $1}'); do echo "foreign fakemoon $p"; done
rm -f /tmp/fake.json
python /tmp/fakemoon.py > $R/fakemoon.out 2>&1 </dev/null & FM=$!
sleep 2
say "no app: fb=[$(FB)] MA=$(MA) CMA=$(CMA) nfb=$(nfb) clients=[$(clients)] stopped.raw-on-fb0=$( [ "$(head -c 1536000 /dev/fb0 | md5sum | cut -c1-32)" = "$(md5sum < $DEP/stopped.raw | cut -c1-32)" ] && echo yes || echo no)"
start() { cd $R/$1; KOBRA_MOONRAKER=http://127.0.0.1:7199 TZ='EST5EDT,M3.2.0,M11.1.0' nohup nice -n 10 python main.py > $R/$1/out.txt 2>&1 </dev/null & P=$!; cd $R; }
state() { say "$1: fb=[$(FB)] nfb=$(nfb) MA=$(MA) CMA=$(CMA) clients=[$(clients)] fallback=[$(grep -h -E 'fbdev|DRM|Traceback|Error' $R/*/app.log $R/*/out.txt 2>/dev/null | tail -3 | tr '\n' '|')]"; }
watchfb() { i=0; s=""; while [ $i -lt $1 ]; do s="$s $(awk '/^plane/{p=1} p&&/fb=/{print $1; exit}' /sys/kernel/debug/dri/0/state)/$(awk '/^crtc/{c=1} c&&/active=/{print $1; exit}' /sys/kernel/debug/dri/0/state | cut -c8-)"; usleep 100000 2>/dev/null || sleep 1; i=$((i+1)); done; say "fb trace(100ms):$s"; }
rm -f $R/*/app.log $R/*/out.txt

# ---- R0: candidate boot
start cand; C=$P; sleep 12
state "R0 cand up pid=$C rss=$(awk '/VmRSS/{print $2}' /proc/$C/status)"
python $R/rp.py shot $U/cand-boot.raw
# ---- R1: second instance while first holds master
start cand2; C2=$P; sleep 10
say "R1 cand2 alive=$( [ -d /proc/$C2 ] && echo y || echo n) cand alive=$( [ -d /proc/$C ] && echo y || echo n) cand2log=[$(grep -h -E 'fbdev|DRM|master|memory|Error' $R/cand2/app.log $R/cand2/out.txt 2>/dev/null | tail -3 | tr '\n' '|')]"
state "R1"
kill -9 $C2; sleep 1
# ---- R2: kill -9 during redraw (nav taps), x2
for i in 1 2; do
  (cd $R; python /tmp/ktouch.py 52 205 0.05; python /tmp/ktouch.py 52 45 0.05; python /tmp/ktouch.py 52 205 0.05) & KT=$!
  sleep $i; kill -9 $C; say "R2.$i killed cand mid-redraw"; watchfb 8
  state "R2.$i after"; python $R/rp.py shot $U/afterkill$i.raw
  wait $KT; start cand; C=$P; sleep 11
done
# ---- R3: another card0 opener alive while the app dies
(cd $R; python rp.py hold 4 > $R/hold3.txt 2>&1) & H3=$!; sleep 2
say "R3 holder: $(cat $R/hold3.txt)"; kill -9 $C; watchfb 6; wait $H3; watchfb 2; state "R3 after holder exit"
# ---- R5: app.sh stop emulation (kill -9 + stopped.raw to fb0)
start cand; C=$P; sleep 11
kill -9 $C; cat $DEP/stopped.raw > /dev/fb0; sleep 1
say "R5 fb=[$(FB)] stopped.raw-on-fb0=$( [ "$(head -c 1536000 /dev/fb0 | md5sum | cut -c1-32)" = "$(md5sum < $DEP/stopped.raw | cut -c1-32)" ] && echo yes || echo no)"
python $R/rp.py shot $U/stopped.raw.shot
# ---- R4: external DRM master present before the app starts
(cd $R; python rp.py hold 16 > $R/hold4.txt 2>&1) & H=$!; sleep 2
say "R4 holder: $(cat $R/hold4.txt)"
start cand; C=$P; sleep 11
state "R4 cand with foreign master"; python $R/rp.py shot $U/foreign-master.raw
wait $H; sleep 1; state "R4 after holder exit (cand still fbdev?)"
kill -9 $C; sleep 1
# ---- A/B: base, cand, base, cand
for arm in base cand base cand; do
  [ $(el) -gt 440 ] && { say "time guard: skip $arm"; continue; }
  start $arm; A=$P; sleep 12
  c0=$(awk '{print $14+$15}' /proc/$A/stat); sleep 10; c1=$(awk '{print $14+$15}' /proc/$A/stat)
  p0=$(wc -l < /tmp/fake-posts.log 2>/dev/null || echo 0)
  say "AB $arm idle_cpu_10s_ticks=$((c1-c0)) rss=$(awk '/VmRSS/{print $2}' /proc/$A/status) MA=$(MA) CMA=$(CMA) fb=[$(FB)]"
  c0=$(awk '{print $14+$15}' /proc/$A/stat); t0=$(date +%s)
  (cd $R; python rp.py lat 12 722 30 700 48 0.12) | sed "s/^/AB $arm press /"
  c1=$(awk '{print $14+$15}' /proc/$A/stat); t1=$(date +%s)
  sleep 1; p1=$(wc -l < /tmp/fake-posts.log 2>/dev/null || echo 0)
  say "AB $arm light_posts=$((p1-p0)) (12 taps) cpu_ticks_during_taps=$((c1-c0)) over $((t1-t0))s"
  for j in 1 2 3 4; do
    (cd $R; python rp.py lat 1 52 205 450 95 0.06 | grep '^rep' | sed "s/^/AB $arm navFiles /")
    sleep 1
    (cd $R; python rp.py lat 1 52 45 450 95 0.06 | grep '^rep' | sed "s/^/AB $arm navHome /")
    sleep 1
  done
  kill -9 $A; sleep 1
done
say "done"
