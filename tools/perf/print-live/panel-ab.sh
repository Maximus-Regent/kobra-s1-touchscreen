#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
track=$PWD
perf=$(dirname "$track")
scratch=$(dirname "$perf")
bench=$perf/bench
exec 9>/tmp/print-live-panel-waiter.lock
flock -n 9 || { echo 'Another print-live panel waiter is active' >&2; exit 75; }
[[ -f $scratch/integ/READY && -s PATCH-INTEG.diff ]]
trial=${1:-current}
case $trial in
    current)
        cmp "$scratch/integ/app/main.py" old/main.py
        cmp "$scratch/integ/app/moon.py" old/moon.py
        suffix=
        ;;
    ordered)
        sha256sum -c --status <<'SUMS'
12b8b52602cea39c1eb0494b47e2e87b1a0ca8fc3f64e6daf13c9d00b63126de  old.ordered/main.py
22023208a7b4a127eec9c224ae95303ac8a8ad24a4625ca1c6e16cafbcd093b1  app.ordered/main.py
SUMS
        suffix=.ordered
        ;;
    nice)
        [[ -s PATCH-NICE.diff ]]
        sha256sum -c --status NICE-SHA256SUMS
        ;;
    *) exit 2 ;;
esac
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
stage=$(mktemp -d /tmp/print-live-stage.XXXXXX)
trap 'rm -r -- "$stage"' EXIT
runtime=/tmp/print-live
out=$track/evidence/panel
job=/useremain/tmp/print-live/bench-live-v4
arms=(old app)
if [[ $trial = nice ]]; then
    job=/useremain/tmp/print-live/bench-live-v5
    out=$track/evidence/nice-panel
    arms=(app)
fi
[[ ${PRINT_LIVE_DRY_ONLY:-0} = 1 || ! -e $out ]]
mkdir "$stage/tools"
cp "$bench"/{bench_app,panel_state}.py "$stage/tools/"
cp "$scratch"/{fakemoon,fakemoon_ws,moonwire}.py "$stage/tools/"
cp {panel_app,panel_sample,panel_proxy,panel_ready,live_fixture}.py "$stage/tools/"
if [[ $trial = nice ]]; then cp nice_panel_app.py nice_host_display.py "$stage/tools/"; fi
arm-linux-gnueabihf-gcc -static -O2 -Wall -Wextra -Werror wake-probe.c -o "$stage/tools/wake-probe"
python3 - "$bench/panel-run.sh" "$stage/tools/panel-run.sh" "$job" "$trial" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text().split('(cd "$job" && exec python', 1)[0]
assert source.endswith('health_pid=$!\n')
source = source.replace('runtime=$(pwd -P)\njob=$1\norder=$2\nshift 2\ntrack_dir=${runtime%/*}\ntrack=${track_dir##*/}\n'
                        'case "$runtime" in /tmp/"$track"/bench-*) ;; *) exit 2 ;; esac\n'
                        '[ "$job" = "/useremain/tmp/$track/${runtime##*/}" ] || exit 2\n'
                        'tools="$runtime/tools"',
                        'job=$(pwd -P)\ntrack=print-live\nruntime=/tmp/print-live\n'
                        f'[ "${{PRINT_LIVE_HOST_CHECK:-0}}" = 1 ] || [ "$job" = {sys.argv[3]} ] || exit 2\ntrial={sys.argv[4]}\n'
                        'tools="$job/tools"')
start = source.index('# Look before preflight')
end = source.index('trap cleanup EXIT', start)
source = source[:start] + '''if [ "${PRINT_LIVE_HOST_CHECK:-0}" = 1 ]; then
    lock=$PRINT_LIVE_HOST_LOCK
    owner=$(cat "$lock/owner")
    case "$owner" in 'print-live '*) ;; *) exit 2 ;; esac
    state() { test ! -e "$runtime/app.pid"; }
    trap cleanup EXIT
else
owner=$(cat "$lock/owner")
[ "$owner" = "$PRINT_LIVE_OWNER" ]
''' + source[end:] + 'fi\n'
source = source.replace('$(uptime_seconds) + 485', '$(uptime_seconds) + 420')
source = source.replace('$(uptime_seconds) + 90', '$(uptime_seconds) + 48')
source = source.replace('python -B - "$lock"', '"${PRINT_LIVE_PYTHON:-python}" -I -B - "$lock"')
assert 'order=' not in source and 'tools="$job/tools"' in source
Path(sys.argv[2]).write_text(source + Path('panel-arms.sh').read_text())
if sys.argv[4] == 'nice':
    guard = Path(sys.argv[2]).with_name('bench_app.py')
    original = '                writable(path, allow_devnull=True)'
    # The display backend maps two named devices. Other writes retain the bench guard.
    guard.write_text(guard.read_text().replace(original,
        '                if path not in ("/dev/dri/card0", b"/dev/dri/card0", "/dev/fb0", b"/dev/fb0"):\n    ' + original))
PY
sh -n "$stage/tools/panel-run.sh"
for arm in "${arms[@]}"; do
    mkdir "$stage/$arm"
    source=$arm${suffix:-}
    [[ $trial != nice ]] || source=nice-app
    cp "$source/"*.py "$stage/$arm/"
    cp "$bench/perfmon.py" "$stage/$arm/"
    python3 -B "$bench/stage.py" "$stage/$arm" "$runtime" wrapper
done
tar -C "$stage" -cf "$stage/payload.tar" tools "${arms[@]}"
if [[ $trial = nice ]]; then
    bash check_nice_archive.sh "$stage/payload.tar" "$scratch"
fi
[[ ${PRINT_LIVE_DRY_ONLY:-0} != 1 ]] || exit 0
# Reserve only after the complete bundle has passed local preparation.
"${ssh_cmd[@]}" 'ps | grep -q "[K]3SysUi" && { grep -q "^print-live " /tmp/panel.next 2>/dev/null || echo "print-live $(date +%s)" >> /tmp/panel.next; }'
echo 'print-live queued'
while :; do
    sleep 45
    if ! status=$("${ssh_cmd[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next'); then
        echo 'Panel queue status unavailable' >&2
        continue
    fi
    if [[ $status == 'print-live '* && $status != *$'\n'* ]]; then break; fi
    printf 'Waiting for panel (%s)\n' "${status//$'\n'/, }"
done
remote=$(cat <<'SH'
set -eu
job=$PRINT_LIVE_JOB
runtime=/tmp/print-live
lock=/tmp/panel.lock
queue=/tmp/panel.next
ps | grep -q '[K]3SysUi'
available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
[ "$available" -ge 71680 ]
test ! -e "$job"
case "$(head -1 "$queue")" in 'print-live '*) ;; *) exit 75 ;; esac
mkdir "$lock" || exit 75
owner="print-live $(date +%s)"
printf '%s\n' "$owner" > "$lock/owner"
release_staging() {
    if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        rm -f "$lock/owner"
        rmdir "$lock"
    fi
}
trap release_staging EXIT
trap 'exit 130' HUP INT TERM
case "$(head -1 "$queue")" in 'print-live '*) sed -i '1d' "$queue" ;; *) exit 75 ;; esac
mkdir -p "$job" "$runtime"
tar -C "$job" -xf -
for src in "$job/old" "$job/app"; do
    [ ! -d "$src" ] || ln -s /useremain/home/rinkhals/apps/90-kobra-ui/fonts "$src/fonts"
done
cd "$job"
export PRINT_LIVE_OWNER="$owner"
trap - EXIT
set +e
sh tools/panel-run.sh </dev/null >runner.log 2>&1
result=$?
printf '%s\n' "$result" > status
cat runner.log >&2
tar -cf - runner.log status $(find . -mindepth 1 -maxdepth 1 \( -name '*-1' -o -name '*-2' -o -name '*.tsv' -o -name '*.log' -o -name 'normal.check' -o -name 'probe-calibration.jsonl' \) ! -name runner.log)
SH
)
mkdir -p "$out"
"${ssh_cmd[@]}" "PRINT_LIVE_JOB=$job; $remote" < "$stage/payload.tar" > "$stage/results.tar"
tar -xf "$stage/results.tar" -C "$out"
[[ $(cat "$out/status") = 0 ]]
