#!/usr/bin/env bash
# Collect a finished bench job after its local SSH collector disconnects.
set -euo pipefail
track=/home/z/kobra/scratch/perf/render
session=${1:?session required}
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]]
job=/useremain/tmp/render/bench-$session
runtime=/tmp/render/bench-$session
out=$track/results/$session
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
if [[ ${2:-} == --clean ]]; then
    [[ -f $out/runner.log && -f $out/status ]]
    "${ssh_cmd[@]}" "set -e
        test \"\$(readlink -f '$job')\" = '$job'
        test -f '$job/owned-by-bench'
        test -f '$job/status'
        if grep -Eq '^(BROKEN )?render ' /tmp/panel.lock/owner 2>/dev/null; then exit 1; fi
        if [ -e '$runtime' ]; then
            test \"\$(readlink -f '$runtime')\" = '$runtime'
            rm -rf -- '$runtime'
        fi
        rm -rf -- '$job'
        test ! -e '$job' && test ! -e '$runtime'"
    exit
fi
[[ $# == 1 && ! -e $out ]]
stage=$(mktemp -d "$track/.recover-bench.XXXXXX")
trap 'rm -r -- "$stage"' EXIT
"${ssh_cmd[@]}" "set -e
    test \"\$(readlink -f '$job')\" = '$job'
    cd '$job'
    test -f owned-by-bench
    test -f status
    set -- runner.log status owner health.tsv restore.log stop.log normal.check fake.out
    for file in A B fake-posts.log; do
        if [ -e \"\$file\" ]; then set -- \"\$@\" \"\$file\"; fi
    done
    tar -cf - \"\$@\"" | tar -xf - -C "$stage"
mv "$stage" "$out"
trap - EXIT
for arm in A B; do
    if [[ -f $out/$arm/external.json ]]; then
        python3 -B "$track/../bench/summarize.py" "$out/$arm" > "$out/$arm/SUMMARY.md"
    fi
done
cat "$out/runner.log" "$out/restore.log"
