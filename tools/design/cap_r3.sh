#!/usr/bin/env bash
# Stage before queuing. Each state group claims and releases a separate panel session.
set -euo pipefail
D=/home/z/kobra/scratch/design
R=/useremain/tmp/design/r3
DEPLOY=/useremain/home/rinkhals/apps/90-kobra-ui
OUT=$D/after-proto
group=${1:?browse, printing, system, finish, or outcomes}
previous=
held=0
stopped=0
token="design $(date +%s)"
ssh_upload(){ ssh -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=4 -o ServerAliveCountMax=2 kobra "$@"; }
ssh_panel(){ ssh_upload "$@" </dev/null; }
log(){ printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

restore(){
    local rc=$? verified=0
    trap - EXIT
    if [[ -n ${raw:-} ]]; then rm -f "$raw"; fi
    if (( held )); then
        if (( stopped )); then
            log 'Restoring the normal app'
            ssh_panel "for f in /tmp/design/app.pid /tmp/design/proxy.pid /tmp/design/run.pid; do
                    [ ! -s \"\$f\" ] || kill \"\$(cat \"\$f\")\" 2>/dev/null || true
                    rm -f \"\$f\"
                done
                echo 255 > /sys/class/backlight/backlight/brightness" || rc=1
            if ssh_panel 'ps | grep -q "[K]3SysUi"'; then
                ssh_panel "cd $DEPLOY && sh app.sh start" || rc=1
                for _ in {1..10}; do
                    if [[ $(ssh_panel "for p in \$(ps | grep 'python main.py' | grep -v grep | awk '{print \$1}'); do readlink /proc/\$p/cwd; done") == "$DEPLOY" ]]; then
                        log 'Verified exactly one deployed python main.py'
                        verified=1
                        break
                    fi
                    sleep 2
                done
            else
                log 'K3SysUi is missing. Stopped as required by the panel protocol.'
            fi
            if (( ! verified )); then
                log 'Deployed app verification failed'
                rc=1
            fi
        fi
        ssh_panel "[ \"\$(cat /tmp/panel.lock/owner)\" = '$token' ] && rm -rf /tmp/panel.lock" || rc=1
        log "Released panel after $((SECONDS - held)) s"
    fi
    exit "$rc"
} >&2
trap restore EXIT
trap 'exit 130' INT TERM HUP

ready=$(ssh_panel "test -c /dev/fb0 && test -c /dev/input/event0 && test -f $R/app/r3_fixture.py && ps | grep -q '[K]3SysUi' && echo READY")
[[ $ready == READY ]]
ssh_panel "grep -q '^design ' /tmp/panel.next 2>/dev/null || echo '$token' >> /tmp/panel.next"
log "Queued $group"
while :; do
    result=$(ssh_panel "f=/tmp/panel.next
        if [ \"\$(head -1 \$f 2>/dev/null | cut -d' ' -f1)\" = design ] && mkdir /tmp/panel.lock 2>/dev/null; then
            echo '$token' > /tmp/panel.lock/owner
            sed -i 1d \$f
            echo GOT
        else
            head -1 \$f 2>/dev/null; cat /tmp/panel.lock/owner 2>/dev/null || true
        fi")
    if [[ $result == GOT ]]; then
        held=$((SECONDS > 0 ? SECONDS : 1))
        break
    fi
    log "Waiting for FIFO turn. $result"
    sleep 15
done
log "Acquired panel for $group"

guard(){
    (( SECONDS - held < 475 )) || { log 'Panel budget reached'; exit 1; }
    ssh_panel 'ps | grep -q "[K]3SysUi" && awk "/^MemAvailable:/ { print; exit (\$2 < 61440) }" /proc/meminfo'
}
guard
ps_before=$(ssh_panel "for p in \$(ps | grep 'python main.py' | grep -v grep | awk '{print \$1}'); do readlink /proc/\$p/cwd; done")
[[ $ps_before == "$DEPLOY" ]]
ssh_panel 'python -c "import json,urllib.request; s=json.load(urllib.request.urlopen(\"http://127.0.0.1:7125/printer/objects/query?print_stats\",timeout=4)); assert s[\"result\"][\"status\"][\"print_stats\"][\"state\"] not in (\"printing\", \"paused\")"'
stopped=1
ssh_panel "cd $DEPLOY && sh app.sh stop"
ssh_panel "test -z \"\$(ps | grep '[p]ython main.py')\" && rm -f $R/first.raw $R/dimmed $R/woke $R/posts.log $R/frame.request"
printf '%s\n' '{"status":{"webhooks":{"state":"startup"}}}' | ssh_upload "cat > $R/capture.json"
ssh_panel "cd $R/app
    KOBRA_CAPTURE_DIR=$R nohup python r3_fixture.py proxy > /tmp/design/proxy.log 2>&1 </dev/null & echo \$! > /tmp/design/proxy.pid"
ssh_panel 'kill -0 "$(cat /tmp/design/proxy.pid)" && python -c "import urllib.request; assert urllib.request.urlopen(\"http://127.0.0.1:7199/server/files/list\",timeout=4).status == 200"'
ssh_panel "cd $R/app
    KOBRA_CAPTURE_DIR=$R KOBRA_CACHE=$R/cache KOBRA_MOONRAKER=http://127.0.0.1:7199 KOBRA_DIM_AFTER=900 TZ='EST5EDT,M3.2.0,M11.1.0' nohup nice -n 10 python r3_fixture.py panel > /tmp/design/run.log 2>&1 </dev/null & echo \$! > /tmp/design/run.pid"

encode(){
    local name=$1 raw=$2 target="$OUT/$1.png"
    python3 - "$raw" "$target" <<'PY'
import sys
from pathlib import Path
from PIL import Image

raw = Path(sys.argv[1]).read_bytes()
assert len(raw) == 800 * 480 * 4, len(raw)
image = Image.frombytes('RGB', (800, 480), raw, 'raw', 'BGRX')
image.transpose(Image.Transpose.ROTATE_180).save(sys.argv[2])
PY
    if [[ -n $previous ]] && cmp -s "$previous" "$target"; then
        log "Duplicate capture: $previous and $target"
        return 1
    fi
    previous=$target
    log "Captured $name"
}

frame_ready(){
    ssh_panel "echo '$1' > $R/frame.next && mv $R/frame.next $R/frame.request
        for i in 1 2 3; do [ ! -e $R/frame.request ] && break; sleep 1; done
        test ! -e $R/frame.request || exit 1
        if [ -s $R/frame.error ]; then cat $R/frame.error >&2; exit 1; fi
        ${2:-:}"
}

raw=$(mktemp)
for _ in {1..25}; do
    if ssh_panel "test \$(wc -c < $R/first.raw 2>/dev/null) -eq 1536000" 2>/dev/null; then
        break
    fi
    sleep 0.2
done
ssh_panel "cat $R/first.raw" > "$raw"
if [[ $group == browse ]]; then encode r3-01-first-frame "$raw"; fi

while IFS=' ' read -r command rest; do
    case "$command" in
        fake) printf '%s\n' "$rest" | ssh_upload "cat > $R/capture.next && mv $R/capture.next $R/capture.json" ;;
        tap) read -r x y <<< "$rest"; ssh_panel "python /tmp/design/ktouch.py $x $y .28" ;;
        tap_expected)
            read -r x y name <<< "$rest"
            for attempt in 1 2 3; do
                ssh_panel "python /tmp/design/ktouch.py $x $y .28"
                sleep 1.35
                if frame_ready "$name"; then break; fi
                if [[ $attempt == 3 ]]; then exit 1; fi
                log "Retrying navigation for $name"
            done
            ;;
        wait) sleep "$rest" ;;
        shot)
            guard
            frame_ready "$rest" 'dd if=/dev/fb0 bs=3840 count=400 2>/dev/null' > "$raw"
            encode "$rest" "$raw"
            ;;
        capture_hold)
            guard
            read -r x y name <<< "$rest"
            ssh_panel "python /tmp/design/ktouch.py $x $y .85 >/dev/null 2>&1 & p=\$!
                python -c 'import time; time.sleep(.52)'
                dd if=/dev/fb0 bs=3840 count=400 2>/dev/null
                wait \$p" > "$raw"
            encode "$name" "$raw"
            ;;
        wake)
            read -r x y name <<< "$rest"
            ssh_panel "test -f $R/dimmed && test \$(cat /sys/class/backlight/backlight/brightness) -eq 70
                python /tmp/design/ktouch.py $x $y .15
                test -f $R/woke && test \$(cat /sys/class/backlight/backlight/brightness) -eq 255
                dd if=/dev/fb0 bs=3840 count=400 2>/dev/null" > "$raw"
            frame_ready "$name"
            encode "$name" "$raw"
            ;;
        *) log "Unknown capture command $command"; exit 1 ;;
    esac
done < <(python3 "$D/tools/r3_scenarios.py" "$group")
rm -f "$raw"
ssh_panel "cat $R/posts.log 2>/dev/null || true; tail -30 /tmp/design/app.log"
guard
