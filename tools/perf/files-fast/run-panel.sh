#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
base=${1:-$track/base}
app=${2:-$track/app}
stage=$(mktemp -d)
trap 'rm -r -- "$stage"' EXIT
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
remote=/useremain/tmp/files-fast
cp ../bench/{panel_queue,panel_state,bench_app}.py ../perf-lab/fixture.py panel-{measure.py,remote.sh} "$stage/"
sed '/^main()$/d' ../../review/pipeline/rp.py > "$stage/rp.py"
python3 -B - "$stage" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import fixture
fixture.prepare(sys.argv[1])
PY
for arm in A1 B1 B2 A2; do
    tree=$base
    if [[ $arm == B* ]]; then tree=$app; fi
    mkdir "$stage/$arm"
    cp "$tree/"*.py "$stage/$arm/"
    sed -i 's|/tmp/kobra-ui.log|/tmp/files-fast/app.log|g; s|/tmp/kobra-ui-app.pid|/tmp/files-fast/app.pid|g' "$stage/$arm/main.py"
    sed -i "s|^GCODES = .*|GCODES = '$remote/gcodes'|" "$stage/$arm/moon.py"
    ln -s /useremain/home/rinkhals/apps/90-kobra-ui/fonts "$stage/$arm/fonts"
done
python3 -m compileall -q "$stage"
if [[ ${FILES_FAST_CHECK_ONLY:-0} == 1 ]]; then exit; fi
test -e ../../integ/READY
if [[ ${FILES_FAST_ALREADY_QUEUED:-0} != 1 ]]; then
    "${ssh_cmd[@]}" "python -B - enqueue files-fast" < ../bench/panel_queue.py
fi
out=$track/results/panel-pair
mkdir -p "$out"
owner=
if [[ ${FILES_FAST_RESUME_DELAY:-0} == 1 ]]; then sleep 46; fi
while :; do
    panel=$("${ssh_cmd[@]}" 'if [ -d /tmp/panel.lock ]; then cat /tmp/panel.lock/owner 2>/dev/null || printf "LOCKED\n"; fi; head -1 /tmp/panel.next 2>/dev/null' || true)
    if [[ $panel == "files-fast "* && $panel != *$'\n'* ]]; then
        owner=$("${ssh_cmd[@]}" "ps | grep '[K]3SysUi' >&2 && python -B - acquire files-fast" < ../bench/panel_queue.py) || true
        [[ $owner == "files-fast "* ]] && break
    fi
    sleep 46
done
printf '%s\n' "$owner" | tee "$out/owner.txt"
if ! tar -cf - -C "$stage" --exclude=__pycache__ . | "${ssh_cmd[@]}" "set -e
    test \"\$(cat /tmp/panel.lock/owner)\" = '$owner'
    test ! -L '$remote'; test ! -L /tmp/files-fast
    if test -d '$remote'; then rm -r -- '$remote'; fi
    mkdir -p '$remote' /tmp/files-fast
    tar -xf - -C '$remote'"; then
    # The run never started, so the deployed app still owns the panel.
    "${ssh_cmd[@]}" "test \"\$(cat /tmp/panel.lock/owner)\" = '$owner' &&
        python -B -c 'from pathlib import Path; p=Path(\"/tmp/panel.lock\"); (p/\"owner\").unlink(); p.rmdir()'"
    exit 1
fi
status=0
"${ssh_cmd[@]}" "cd '$remote' && nohup sh panel-remote.sh '$owner' </dev/null >runner.log 2>&1" || status=$?
"${ssh_cmd[@]}" "cd '$remote' && tar -cf - panel.jsonl panel.err runner.log A1/app.out B1/app.out B2/app.out A2/app.out A1/*.raw B1/*.raw" |
    tar -xf - -C "$out" || true
"${ssh_cmd[@]}" "cat /tmp/files-fast/app.log 2>/dev/null" > "$out/app.log" || true
if (( status != 255 )) && "${ssh_cmd[@]}" "! grep -Eq '^(BROKEN )?files-fast ' /tmp/panel.lock/owner 2>/dev/null"; then
    "${ssh_cmd[@]}" "rm -r -- '$remote'; rm -f /tmp/files-fast/app.pid /tmp/files-fast/app.log /tmp/files-fast/app.log.1"
fi
exit "$status"
