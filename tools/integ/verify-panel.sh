#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
render=../perf/render
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
remote=/useremain/tmp/integ
app=${INTEG_CANDIDATE:-$PWD/app}
session=validation
out=$PWD/evidence/panel
if [[ -f $app/kms_display.py ]]; then
    session=validation-kms
    out=$PWD/evidence/panel-kms
elif [[ ${1:-} = --retry ]]; then
    session=validation-retry
    out=$PWD/evidence/panel-retry
fi
if [[ ${1:-} != --check ]]; then [[ ! -e $out ]]; fi
stage=$(mktemp -d /tmp/kobra-integ-panel.XXXXXX)
trap 'rm -r -- "$stage"' EXIT
mkdir "$stage/.bench"
cp "$app/"*.py "$stage/"
sed -e 's|/tmp/kobra-ui-app.pid|/tmp/integ/app.pid|g' -e 's|/tmp/kobra-ui.log|/tmp/integ/app.log|g' \
    "$app/main.py" > "$stage/main.py"
cp "$render"/fixture-harness/{fakemoon,fbprobe,scenarios}.py "$render"/{probe,verify-moon}.py "$stage/.bench/"
sed -e "/^    Path('break-settings').touch()/,/^    expect('fallback navigation'/d" \
    -e "s/'Tune stays open', 'print', 'Speed 125%'/'Tune stays open', 'print', 'Print speed', 'Speed 100%'/" \
    -e "/^    overlay('new file/i\    time.sleep(10.5)  # Respect the Files refresh window." \
    "$render/exercise.py" > "$stage/.bench/exercise.py"
# Reuse Render's staged, write-blocking proxy and touch, health and restore checks.
python3 - "$render/fixture-harness/panel-run.sh" "$stage/.bench/panel-run.sh" <<'PY'
import pathlib
import sys

source = pathlib.Path(sys.argv[1]).read_text()
source = source.replace('health_pid=\n', 'health_pid=\nwatchdog_pid=\n', 1)
source = source.replace('    stop_child "$health_pid"',
                        '    stop_child "$watchdog_pid"\n    stop_child "$health_pid"')
source = source.replace('    if [ "$session_created" -eq 1 ]; then rm -f',
                        '    if [ "$session_created" -eq 1 ] && [ -f /tmp/integ/app.log ]; then\n'
                        '        cp /tmp/integ/app.log "$session/app.log"\n'
                        '    fi\n'
                        '    if [ "$session_created" -eq 1 ]; then rm -f')
start = source.index('last_release=$(cat ')
end = source.index('mkdir "$session"', start)
source = source[:start] + '''owner=${INTEG_RESERVED:?reservation required}
[ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
remaining=$((390 - $(date +%s) + ${owner##* }))
[ "$remaining" -gt 0 ]
(sleep "$remaining"; kill -TERM "$$" 2>/dev/null || true) &
watchdog_pid=$!
find_stock
check_memory
python -B "$tools/exercise.py" --validate "$@"
''' + source[end:]
source = source.replace('        status=1\n    fi\n    if [ -n "$owner" ]',
                        '        printf "BROKEN %s\\n" "$owner" > "$lock/owner"\n'
                        '        status=1\n    fi\n    if [ -n "$owner" ]', 1)
source = source.replace('export KOBRA_PERF=${KOBRA_PERF:-1}', 'export KOBRA_LVGL_STOCK=1 KOBRA_PERF=0')
source = source.replace('export KOBRA_APP_PID_PATH="$session/app.pid"',
                        'export KOBRA_APP_PID_PATH=/tmp/integ/app.pid')
source = source.replace('    stop_child "$fake_pid"',
                        '    stop_child "$fake_pid"\n'
                        '    if [ -n "$app_pid" ] && [ -f "$track_dir/kms_restore.py" ]; then\n'
                        '        KOBRA_FBCON_STATE=/tmp/integ/fbcon python -B "$track_dir/kms_restore.py" '
                        '>>"$session/restore.log" 2>&1 || status=1\n'
                        '    fi')
source = source.replace('    exec nice -n 10 python',
                        '    export KOBRA_FBCON_STATE=/tmp/integ/fbcon\n'
                        '    exec nice -n "${INTEG_UI_NICE:-10}" python')
start = source.index('(\n    cd "$session"\n    exec python -B "$tools/verify-moon.py"')
stop = source.index('restore=1\n', start)
start_app = source.index('(\n    unset KOBRA_DEMO', stop)
# Stop the deployed UI before launching the fake proxy to avoid overlapping RSS.
proxy = source[start:stop].replace(
    'sleep 1\nkill -0 "$fake_pid"\n(cd "$session" && python -B "$tools/exercise.py" --preflight)',
    '''ready_tries=0
until (cd "$session" && python -B "$tools/exercise.py" --preflight) >"$session/proxy-ready.log" 2>&1; do
    kill -0 "$fake_pid"
    ready_tries=$((ready_tries + 1))
    [ "$ready_tries" -lt 10 ] || exit 1
    sleep 1
done''')
source = source[:start] + source[stop:start_app] + proxy + source[start_app:]
source = source.replace('echo "Traces in $session"',
                        '''cp /tmp/integ/app.log "$session/app.log"
if grep -nE 'Traceback|Exception ignored from cffi callback' "$session/app.log" "$session/app.out"; then
    exit 1
fi
echo "Traces in $session"''')
pathlib.Path(sys.argv[2]).write_text(source)
PY
sed -i \
    -e "s|Path(os.environ\['KOBRA_APP_PID_PATH'\]).parent|Path(os.environ['KOBRA_LOG_PATH']).parent|" \
    -e "s|RotatingFileHandler(SESSION / 'app.log',|RotatingFileHandler(Path('/tmp/integ/app.log'),|" \
    "$stage/.bench/probe.py"
sed -i \
    -e 's|Path("app.pid")|Path("/tmp/integ/app.pid")|' \
    -e 's|cwd / "app.pid"|"/tmp/integ/app.pid"|' \
    "$stage/.bench/fbprobe.py"
if [[ -f $app/kms_display.py ]]; then
    python3 - "$stage/.bench" <<'PY'
from pathlib import Path
import sys

stage = Path(sys.argv[1])
probe = stage / 'probe.py'
src = probe.read_text()
src = src.replace('import os\n', 'import os\nimport signal\n', 1)
src = src.replace('import moon\n', '''import moon

signal.signal(signal.SIGTERM, main.stop_requested)
Path('/proc/self/oom_score_adj').write_text('250')
''', 1)
src = src.replace("        if token.startswith('capture:'):\n            lv.refr_now(self.disp)",
                  """        pipeline = self.display_pipeline
        if token.startswith('capture:'):
            lv.refr_now(self.disp)
        pipeline.present()
        scanout = pipeline.scanout
        device = scanout._device
        fb_id = device.read_crtc(device.original.crtc_id).buffer_id
        if fb_id not in {page.fb_id for page, _ in scanout._pages}:
            raise AssertionError(f'CRTC is not scanning a candidate KMS page: {fb_id}')""")
src = src.replace('result = dict(token=token,', 'result = dict(kms_framebuffer=fb_id, token=token,')
probe.write_text(src)
PY
fi
sh -n "$stage/.bench/panel-run.sh"
python3 -B - "$stage" <<'PY'
import pathlib
import sys

for path in pathlib.Path(sys.argv[1]).rglob('*.py'):
    compile(path.read_bytes(), str(path), 'exec')
PY

if [[ ${1:-} = --check ]]; then exit; fi
exec 9>/tmp/kobra-integ-panel.run
flock -n 9
if [[ ${1:-} = --continue ]]; then
    owner=$("${ssh_cmd[@]}" "set -e
        test ! -e '$remote/bench-results/$session'
        grep -q 'mkdir: can.t create directory' '$remote/.bench/runner.log'
        cat /tmp/panel.lock/owner")
else
    "${ssh_cmd[@]}" "if grep -Eq '^(BROKEN )?integ ' /tmp/panel.lock/owner 2>/dev/null; then exit 1; fi
        grep -q '^integ ' /tmp/panel.next 2>/dev/null || printf 'integ %s\n' \"\$(date +%s)\" >> /tmp/panel.next"
    echo 'integ has a FIFO entry'
    while :; do
    panel=$("${ssh_cmd[@]}" \
        "printf 'owner='; cat /tmp/panel.lock/owner 2>/dev/null || printf '\\n'; printf 'head='; head -1 /tmp/panel.next 2>/dev/null || true")
    printf '%s\n' "$panel"
    if [[ $panel == $'owner=\nhead=integ '* ]]; then
        status=0
        owner=$("${ssh_cmd[@]}" 'sh -s' <<'SH'
set -eu
read -r head stamp < /tmp/panel.next
[ "$head" = integ ] || exit 75
if ! ps | grep '[K]3SysUi' | grep -vq grep; then
    echo 'K3SysUi is missing; leave the panel untouched and tell the lead.' >&2
    exit 1
fi
[ "$(awk '$1 == "MemAvailable:" { print $2; exit }' /proc/meminfo)" -ge 71680 ] || exit 75
mkdir /tmp/panel.lock 2>/dev/null || exit 75
owner="integ $(date +%s)"
printf '%s\n' "$owner" > /tmp/panel.lock/owner
if ! read -r head stamp < /tmp/panel.next || [ "$head" != integ ]; then
    rm /tmp/panel.lock/owner
    rm -rf /tmp/panel.lock
    exit 75
fi
sed -i '1d' /tmp/panel.next
if [ ! -s /tmp/panel.next ]; then rm -f /tmp/panel.next; fi
printf '%s\n' "$owner"
SH
) || status=$?
        if (( status == 0 )); then break; fi
        if (( status != 75 )); then exit "$status"; fi
    fi
        sleep 45
    done
fi
[[ $owner =~ ^integ\ [0-9]+$ ]]
stage_status=0
tar -cf - -C "$stage" . | "${ssh_cmd[@]}" "set -e
    [ \"\$(cat /tmp/panel.lock/owner)\" = '$owner' ]
    test ! -L '$remote'; test ! -L /tmp/integ
    test ! -e '$remote/bench-results/$session'
    mkdir -p '$remote/bench-results' /tmp/integ
    cd '$remote'
    tar -xf -
    test -L fonts || ln -s /useremain/home/rinkhals/apps/90-kobra-ui/fonts fonts" || stage_status=$?
if (( stage_status != 0 )); then
    "${ssh_cmd[@]}" "if [ \"\$(cat /tmp/panel.lock/owner)\" = '$owner' ]; then rm -rf /tmp/panel.lock; fi"
    exit "$stage_status"
fi
status=0
ui_nice=$(sed -n 's/^UI_NICE=\([0-9][0-9]*\)$/\1/p' "$app/kobra-ui.sh")
"${ssh_cmd[@]}" "cd '$remote' && INTEG_RESERVED='$owner' INTEG_UI_NICE='${ui_nice:-10}' nohup sh .bench/panel-run.sh '$session' > .bench/runner.log 2>&1 </dev/null;
    status=\$?; cat '$remote/.bench/runner.log'; exit \$status" || status=$?
if "${ssh_cmd[@]}" "test -d '$remote/bench-results/$session'"; then
    mkdir -p "$out"
    "${ssh_cmd[@]}" "tar -cf - -C '$remote/bench-results/$session' ." | tar -xf - -C "$out"
    "${ssh_cmd[@]}" "cat '$remote/.bench/runner.log'" > "$out/runner.log"
fi
if (( status != 255 )) && "${ssh_cmd[@]}" "! grep -Eq '^(BROKEN )?integ ' /tmp/panel.lock/owner 2>/dev/null"; then
    "${ssh_cmd[@]}" "rm -rf -- '$remote' /tmp/integ"
fi
exit "$status"
