#!/usr/bin/env bash
# Replay the panel fixture suite with its compatible runner and memory guard.
set -euo pipefail
render=/home/z/kobra/scratch/perf/render
session=${1:?session required}
shift
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]]
[[ $# = 0 || ( $# = 1 && $1 = --check ) ]]
out=$render/results/$session
remote=/useremain/tmp/render
remote_out=$remote/bench-results/$session
[[ ! -e $out ]]
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
exec 9>/tmp/kobra-bench-render.run
flock -n 9
stage=$(mktemp -d "$render/.fixture-stage.XXXXXX")
trap 'rm -r -- "$stage"' EXIT
mkdir "$stage/app" "$stage/tools"
sed -e 's|/tmp/kobra-ui-app.pid|/tmp/render/app.pid|g' \
    -e 's|/tmp/kobra-ui.log|/tmp/render/app.log|g' "$render/main.py" > "$stage/app/main.py"
cp "$render/moon.py" "$stage/app/"
cp "$render"/fixture-harness/{panel-run.sh,fakemoon.py,fbprobe.py,scenarios.py} \
    "$render"/{probe.py,exercise.py,verify-moon.py} "$stage/tools/"
sh -n "$stage/tools/panel-run.sh"

"${ssh_cmd[@]}" "set -e
    test ! -L '$remote'
    test ! -L '$remote/.bench'
    test ! -L '$remote/bench-results'
    test ! -L /tmp/render
    test ! -e '$remote_out'
    mkdir -p '$remote/.bench' '$remote/bench-results' /tmp/render
    cd '$remote'
    rm -f main.py moon.py
    ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts fonts"
tar -cf - -C "$stage/app" . | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"
tar -cf - -C "$stage/tools" . | "${ssh_cmd[@]}" "tar -xf - -C '$remote/.bench'"
if [[ $# = 1 ]]; then
    "${ssh_cmd[@]}" "cd '$remote' && sh -n .bench/panel-run.sh &&
        PYTHONPYCACHEPREFIX='$remote/.bench/pycache' python -m py_compile main.py moon.py .bench/*.py"
    exit
fi

cooldown=/tmp/kobra-bench-render.last-slot
if [[ -f $cooldown ]]; then
    remaining=$(( 180 - $(date +%s) + $(cat "$cooldown") ))
    while (( remaining > 0 )); do
        pause=$(( remaining < 15 ? remaining : 15 ))
        sleep "$pause"
        remaining=$(( 180 - $(date +%s) + $(cat "$cooldown") ))
    done
fi
while :; do
    status=0
    "${ssh_cmd[@]}" "cd '$remote' || exit 2
        nohup sh .bench/panel-run.sh '$session' >'.bench/$session.runner.log' 2>&1 </dev/null
        status=\$?; cat '.bench/$session.runner.log'; exit \$status" || status=$?
    if (( status != 75 )); then break; fi
    sleep 30
done
if "${ssh_cmd[@]}" "test -d '$remote_out'"; then
    date +%s > "$cooldown"
    mkdir -p "$out"
    "${ssh_cmd[@]}" "tar -cf - -C '$remote_out' ." | tar -xf - -C "$out"
    if [[ -e $out/app.out && -e $out/trace-input.jsonl ]]; then
        cp "$out/app.out" "$out/trace.jsonl"
        python3 "$render/summarize.py" "$out/trace" | tee "$out/SUMMARY.txt"
    fi
fi
exit "$status"
