#!/bin/sh
# Run on the printer via run-panel.sh. Takes one FIFO slot and restores the deployed app.
set -eu
run=/useremain/tmp/bootscreen
live=/tmp/bootscreen
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
lock=/tmp/panel.lock
queue=/tmp/panel.next
player=
stopped=0
have_lock=0

stock_paused() {
    ps | awk '$5 ~ /(^|\/)K3SysUi$/ && $4 ~ /^T/ {found=1} END {exit !found}'
}

apps() {
    ps | awk '$5 ~ /(^|\/)python[0-9.]*$/ {print $1}' | while read -r pid; do
        [ "$(readlink "/proc/$pid/cwd" 2>/dev/null)" = "$deployed" ] || continue
        case "$(tr '\000' ' ' < "/proc/$pid/cmdline" 2>/dev/null)" in
            *" main.py "*) printf '%s\n' "$pid" ;;
        esac
    done
}

cleanup() {
    rc=$?
    trap - EXIT HUP INT TERM
    if [ -n "$player" ]; then
        kill -TERM "$player" 2>/dev/null || :
        n=0
        while kill -0 "$player" 2>/dev/null && [ "$n" -lt 3 ]; do
            sleep 1
            n=$((n + 1))
        done
        if kill -0 "$player" 2>/dev/null; then
            kill -KILL "$player" 2>/dev/null || :
        fi
        wait "$player" 2>/dev/null || :
    fi
    if [ "$stopped" -eq 1 ]; then
        if stock_paused && (cd "$deployed" && sh app.sh start); then
            n=0
            while [ "$n" -lt 40 ]; do
                deployed_pids=$(apps)
                if [ "$(printf '%s\n' "$deployed_pids" | awk 'NF {n++} END {print n+0}')" = 1 ]; then
                    echo "Restored deployed app pid $deployed_pids"
                    break
                fi
                sleep 1
                n=$((n + 1))
            done
            if [ "$n" -eq 40 ]; then
                echo 'Restore verification failed'
                rc=1
            fi
        else
            echo 'Restore blocked: K3SysUi is no longer paused or app.sh start failed'
            rc=1
        fi
    fi
    if [ "$have_lock" -eq 1 ] && [ "$(awk 'NR == 1 {print $1}' "$lock/owner")" = bootscreen ]; then
        rm -rf "$lock"
    fi
    printf '%s\n' "$rc" > "$run/result"
    exit "$rc"
}

stage() {
    printf '%s\n' "$@" > "$live/stage.next"
    mv "$live/stage.next" "$live/stage"
}

sample() {
    read -r elapsed _ < /proc/uptime
    ticks=$(awk '{print $14+$15}' "/proc/$player/stat")
    mem=$(awk '$1 == "MemAvailable:" {print $2}' /proc/meminfo)
    memory=$(awk '
        $1=="VmRSS:" {rss=$2} $1=="VmHWM:" {hwm=$2}
        $1=="RssAnon:" {anon=$2} $1=="RssFile:" {file=$2}
        END {printf "%d\t%d\t%d\t%d", rss, hwm, anon, file}' "/proc/$player/status")
    printf '%s\t%s\t%s\t%s\n' "$elapsed" "$ticks" "$memory" "$mem" >> "$run/measure.tsv"
    [ "$mem" -gt 61440 ] && stock_paused
}

[ "$(awk 'NR == 1 {print $1}' "$lock/owner")" = bootscreen ] || exit 75
have_lock=1
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
stock_paused || exit 1
[ "$(awk '$1 == "MemAvailable:" {print $2}' /proc/meminfo)" -gt 65536 ] || exit 1
printf 'Lock acquired at %s\n' "$(date +%s)"
mkdir -p "$live"
stopped=1
(cd "$deployed" && sh app.sh stop)
[ -z "$(apps)" ] || { echo 'Deployed Python still running'; exit 1; }
stock_paused || exit 1
[ "$(awk '$1 == "MemAvailable:" {print $2}' /proc/meminfo)" -gt 65536 ] || exit 1

cd "$run"
getconf CLK_TCK > hz
printf 'uptime_s\tcpu_ticks\trss_kib\thwm_kib\tanon_kib\tfile_kib\tavailable_kib\n' > measure.tsv
stage starting
KOBRA_BOOT_PARENT=$$ nice -n 19 ./boot-player --stage "$live/stage" --handoff "$live/handoff" > player.log 2>&1 &
player=$!
i=0
while [ "$i" -le 60 ]; do
    kill -0 "$player"
    sample || { echo 'RAM floor or stock-process safety check failed'; exit 1; }
    case "$i" in
        1) python rp.py shot starting.raw ;;
        2) stage connecting 'Workshop Network' ;;
        4) python rp.py shot connecting.raw ;;
        12) python rp.py shot rotation.raw ;;
        20) cat "/proc/$player/smaps" > player-steady.smaps ;;
        25) python rp.py shot offline.raw ;;
        34) stage connected
            python -c 'import time, sys; time.sleep(.15); sys.argv = ["rp.py", "shot", "connected.raw"]; import rp' ;;
        36) python rp.py shot auto-loading.raw ;;
        39) stage loading ;;
        41) python rp.py shot loading.raw ;;
    esac
    i=$((i + 1))
    [ "$i" -gt 60 ] || sleep 1
done
stage handoff
wait "$player"
player=
cat "$live/handoff"
cp "$live/handoff" handoff.txt
python rp.py shot handoff.raw
