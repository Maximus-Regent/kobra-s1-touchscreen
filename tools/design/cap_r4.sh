#!/usr/bin/env bash
# Prepare locally, then acquire the FIFO lock before staging to the printer.
set -euo pipefail
D=/home/z/kobra/scratch/design
round=${KOBRA_CAPTURE_ROUND:-r4}
R=/useremain/tmp/design/$round
DEPLOY=/useremain/home/rinkhals/apps/90-kobra-ui
OUT=$D/after-proto
group=${1:-all}
first=0
if [[ $round == r4 && ( $group == browse || $group == all ) ]]; then first=1; fi
previous=
if [[ $group == resume ]]; then previous=$OUT/r4-15-start-anyway-hold.png; fi
if [[ $group == resume-controls ]]; then previous=$OUT/r4-64-dryer-three-materials.png; fi
held=0
stopped=0
token="design ${2:-$(date +%s)}"
[[ $token =~ ^design\ [0-9]+$ ]]
resume_stamp=${KOBRA_QUEUE_RESUME_FROM:-0}
[[ $resume_stamp =~ ^[0-9]+$ ]]
control_dir=$(mktemp -d)
ssh_options=(-o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=4 -o ServerAliveCountMax=2
    -o ControlMaster=auto -o ControlPersist=30 -o "ControlPath=$control_dir/ssh")
ssh_wait(){ ssh -o BatchMode=yes -o ConnectTimeout=6 kobra "$@" </dev/null; }
ssh_upload(){ ssh "${ssh_options[@]}" kobra "$@"; }
ssh_panel(){ ssh_upload "$@" </dev/null; }
log(){ printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

restore(){
    local rc=$? verified=0
    trap - EXIT
    if [[ -n ${raw:-} ]]; then rm -f "$raw"; fi
    if [[ -n ${spec:-} ]]; then rm -f "$spec"; fi
    if (( held )); then
        ssh_panel "for f in /tmp/design/proxy.pid /tmp/design/run.pid; do
            if [ -s \"\$f\" ]; then
                pid=\$(cat \"\$f\")
                if [ \"\$(readlink /proc/\$pid/cwd)\" = '$R/app' ]; then
                    kill \"\$pid\" 2>/dev/null || true
                    for attempt in 1 2 3; do
                        [ \"\$(readlink /proc/\$pid/cwd)\" = '$R/app' ] || break
                        sleep 1
                    done
                    if [ \"\$(readlink /proc/\$pid/cwd)\" = '$R/app' ]; then kill -KILL \"\$pid\"; fi
                fi
            fi
        done" || rc=1
        if (( stopped )); then
            log 'Restoring the normal app'
            if ssh_panel 'ps | grep -q "[K]3SysUi"'; then
                if [[ -z $(deployed_cwds) ]]; then
                    ssh_panel "[ \"\$(cat /tmp/panel.lock/owner)\" = '$token' ] && cd $DEPLOY && sh app.sh start" || rc=1
                fi
                for _ in {1..10}; do
                    if [[ $(deployed_cwds) == "$DEPLOY" ]]; then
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
        if ssh_panel "[ \"\$(cat /tmp/panel.lock/owner)\" = '$token' ] || exit 1
            if [ '$R' = '/useremain/tmp/design/r5' ]; then rm -rf '$R'; fi
            rm -f /tmp/design/app.pid /tmp/design/app.log /tmp/design/app.log.1 /tmp/design/proxy.pid \
                /tmp/design/proxy.log /tmp/design/run.pid /tmp/design/run.log /tmp/design/ktouch.py
            rm -rf /tmp/panel.lock"; then
            log "Released panel after $((SECONDS - held)) s"
        else
            log 'Panel release could not be verified'
            rc=1
        fi
    fi
    ssh "${ssh_options[@]}" -O exit kobra 2>/dev/null || true
    rm -f "$control_dir/preflight-error"
    rmdir "$control_dir" 2>/dev/null || true
    exit "$rc"
} >&2
deployed_cwds(){
    ssh_panel 'for p in $(ps | grep "python main.py" | grep -v grep | awk "{print \$1}"); do readlink /proc/$p/cwd; done'
}
trap restore EXIT
trap 'exit 130' INT TERM HUP

bash "$D/tools/prepare-r4.sh"
spec=$(mktemp)
python3 "$D/tools/${round}_scenarios.py" "$group" > "$spec"
log "Ready for $group panel slot"
while :; do
    result=$(ssh_wait "f=/tmp/panel.next
        ticket='$token'
        existing=\$(grep '^design ' \$f 2>/dev/null | head -1)
        if [ -z \"\$existing\" ]; then
            printf '%s\n' \"\$ticket\" >> \$f
        elif [ '$resume_stamp' != 0 ]; then
            case \"\$existing\" in
                'design $resume_stamp'|'design $((resume_stamp + 1))') ticket=\$existing ;;
            esac
        fi
        owner=\$(cat /tmp/panel.lock/owner 2>/dev/null)
        next=\$(head -1 \$f 2>/dev/null)
        if [ -z \"\$owner\" ] && [ \"\$next\" = \"\$ticket\" ]; then
            ps | grep -q '[K]3SysUi' || { echo MISSING_STOCK; exit; }
            if awk '/^MemAvailable:/ { exit (\$2 < 61440) }' /proc/meminfo && mkdir /tmp/panel.lock 2>/dev/null; then
                lock_owner=\"design \$(date +%s)\"
                printf '%s\n' \"\$lock_owner\" > /tmp/panel.lock/owner
                if [ \"\$(head -1 \$f 2>/dev/null)\" != \"\$ticket\" ]; then
                    [ \"\$(cat /tmp/panel.lock/owner)\" = \"\$lock_owner\" ] && rm -rf /tmp/panel.lock
                    echo HEAD_CHANGED; exit
                fi
                sed -i 1d \$f
                if [ ! -s \$f ]; then rm -f \$f; fi
                printf 'GOT %s\n' \"\$lock_owner\"; exit
            fi
        fi
        printf 'owner=%s next=%s ticket=%s\n' \"\$owner\" \"\$next\" \"\${existing:-\$ticket}\"") || result='SSH unavailable'
    if [[ $result =~ ^GOT\ design\ [0-9]+$ ]]; then
        token=${result#GOT }
        held=$((SECONDS > 0 ? SECONDS : 1))
        break
    fi
    if [[ $result == MISSING_STOCK ]]; then
        log 'K3SysUi is missing'
        exit 1
    fi
    log "Waiting for FIFO turn. $result"
    sleep 45
done
log "Acquired panel for $group"

guard(){
    (( SECONDS - held < 410 )) || { log 'Panel capture budget reached'; exit 1; }
    ssh_panel 'ps | grep -q "[K]3SysUi" || { echo "K3SysUi is missing" >&2; exit 1; }
        awk "/^MemAvailable:/ { print; exit (\$2 < 61440) }" /proc/meminfo'
}
guard
ssh_panel 'test -c /dev/fb0 && test -c /dev/input/event0'
ps_before=$(deployed_cwds)
[[ $ps_before == "$DEPLOY" ]]
KOBRA_R4_LOCK="$token" KOBRA_R4_CONTROL="$control_dir/ssh" bash "$D/tools/prepare-r4.sh" panel
ssh_panel "rm -f $R/first.raw $R/panel.ready $R/dimmed $R/woke $R/posts.log $R/frame.request $R/backlight.requested"
printf '%s\n' '{"status":{"webhooks":{"state":"startup"}}}' | ssh_upload "cat > $R/capture.json"
ssh_panel "cd $R/app
    KOBRA_CAPTURE_DIR=$R nohup python r4_fixture.py proxy > /tmp/design/proxy.log 2>&1 </dev/null & echo \$! > /tmp/design/proxy.pid"
for attempt in {1..8}; do
    if ssh_panel 'kill -0 "$(cat /tmp/design/proxy.pid)" && python -c "import json,urllib.request; r=urllib.request.urlopen(\"http://127.0.0.1:7199/__capture/preflight\",timeout=5); assert json.load(r)[\"result\"][\"idle\"]"' 2>"$control_dir/preflight-error"; then
        break
    fi
    if [[ $attempt == 8 ]]; then
        cat "$control_dir/preflight-error" >&2
        ssh_panel 'tail -25 /tmp/design/proxy.log' >&2
        exit 1
    fi
    sleep 0.5
done
stopped=1
ssh_panel "cd $DEPLOY && sh app.sh stop"
ssh_panel 'test -z "$(ps | grep "[p]ython main.py")"'
ssh_panel "cd $R/app
    KOBRA_CAPTURE_FIRST=$first KOBRA_CAPTURE_DIR=$R KOBRA_CACHE=$R/cache KOBRA_MOONRAKER=http://127.0.0.1:7199 TZ='EST5EDT,M3.2.0,M11.1.0' nohup nice -n 10 python r4_fixture.py panel > /tmp/design/run.log 2>&1 </dev/null & echo \$! > /tmp/design/run.pid"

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
for attempt in {1..60}; do
    if ssh_panel "test -f $R/panel.ready"; then
        break
    fi
    if [[ $attempt == 60 ]] || ! ssh_panel 'kill -0 "$(cat /tmp/design/run.pid)"'; then
        log 'The test app did not finish starting'
        ssh_panel 'tail -30 /tmp/design/run.log /tmp/design/app.log' >&2
        exit 1
    fi
    sleep 0.75
done
if (( first )); then
    ssh_panel "cat $R/first.raw" > "$raw"
    encode "$round-01-first-frame" "$raw"
fi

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
            for attempt in 1 2 3; do
                if frame_ready "$rest" 'dd if=/dev/fb0 bs=3840 count=400 2>/dev/null' > "$raw"; then break; fi
                if [[ $attempt == 3 ]]; then exit 1; fi
                sleep 0.8
            done
            encode "$rest" "$raw"
            ;;
        capture_hold)
            guard
            read -r x y name <<< "$rest"
            frame_ready "$name"
            ssh_panel "python /tmp/design/ktouch.py $x $y .55 >/dev/null 2>&1 & p=\$!
                python -c 'import time; time.sleep(.33)'
                dd if=/dev/fb0 bs=3840 count=400 2>/dev/null
                wait \$p" > "$raw"
            encode "$name" "$raw"
            ;;
        wake)
            read -r x y name <<< "$rest"
            ssh_panel "test -f $R/dimmed && test \$(cat $R/backlight.requested) -eq 70
                python /tmp/design/ktouch.py $x $y .15
                test -f $R/woke && test \$(cat $R/backlight.requested) -eq 255
                dd if=/dev/fb0 bs=3840 count=400 2>/dev/null" > "$raw"
            frame_ready "$name"
            encode "$name" "$raw"
            ;;
        *) log "Unknown capture command $command"; exit 1 ;;
    esac
done < "$spec"
rm -f "$raw"
ssh_panel "cat $R/posts.log 2>/dev/null || true; tail -30 /tmp/design/app.log"
guard
