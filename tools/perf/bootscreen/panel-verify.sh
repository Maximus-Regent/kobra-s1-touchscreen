#!/bin/sh
# Run on the printer via run-panel.sh. Takes one FIFO slot and restores the deployed app.
set -eu
run=/useremain/tmp/bootscreen
live=/tmp/bootscreen
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
lock=/tmp/panel.lock
queue=/tmp/panel.next
player=
sampler=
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
    if [ -n "$sampler" ]; then
        kill -TERM "$sampler" 2>/dev/null || :
        wait "$sampler" 2>/dev/null || :
    fi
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

wait_ready() {
    python - "$@" <<'PY_READY'
import argparse
import mmap
from pathlib import Path
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('kind', choices=('marker', 'plate'))
parser.add_argument('target')
parser.add_argument('--fb', type=Path, default=Path('/dev/fb0'))
parser.add_argument('--assets', type=Path, default=Path('boot-assets'))
args = parser.parse_args()
deadline = time.monotonic() + 20


def wait_for(predicate):
    while not predicate():
        if time.monotonic() >= deadline:
            raise SystemExit(f'{args.kind} {args.target} was not ready')
        time.sleep(.05)


if args.kind == 'marker':
    wait_for(Path(args.target).is_file)
else:
    stage = ('starting', 'connecting', 'connected', 'offline', 'loading').index(args.target)
    width, height, stride = 344, 128, 3200
    data = (args.assets / 'status.raw').read_bytes()
    offset = stage * width * height * 4
    # In scanout coordinates the status-only title spans physical x=16..311,
    # y=251..282. The pulsing Wi-Fi tile starts farther right.
    title_rows = tuple(
        data[offset + (y - 176) * width * 4:
             offset + (y - 176) * width * 4 + 292 * 4]
        for y in range(251, 283))
    with args.fb.open('rb') as fb_file:
        with mmap.mmap(fb_file.fileno(), 800 * 480 * 4, prot=mmap.PROT_READ) as frame:
            wait_for(lambda: all(frame[y * stride + 16 * 4:y * stride + (16 + 292) * 4] == row
                                 for y, row in zip(range(251, 283), title_rows)))
PY_READY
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
rm -f player-trace.log player-trace.ready
python check-scanout.py --trace player-trace.log --output scanout.json > sampler.log 2>&1 &
sampler=$!
wait_ready marker player-trace.ready
stage connecting 'Workshop Network'
KOBRA_BOOT_PARENT=$$ KOBRA_BOOT_TRACE="$run/player-trace.log" nice -n 19 ./boot-player \
    --stage "$live/stage" --handoff "$live/handoff" > player.log 2>&1 &
player=$!
getconf CLK_TCK > hz
printf 'uptime_s\tcpu_ticks\trss_kib\thwm_kib\tanon_kib\tfile_kib\tavailable_kib\n' > measure.tsv
sample
capture_result=0
wait "$sampler" || capture_result=$?
sampler=
sample
cat sampler.log
stage starting
wait_ready plate starting
stage connecting 'Workshop Network'
wait_ready plate connecting
stage handoff
wait "$player"
player=
cat "$live/handoff"
cp "$live/handoff" handoff.txt
cp "$live/handoff.status" handoff.status
python rp.py shot handoff.raw
exit "$capture_result"
