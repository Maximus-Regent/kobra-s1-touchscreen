#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
[[ $# -eq 1 && $1 =~ ^[a-zA-Z0-9_-]+$ ]]
for stage in pull-captures.sh clean-panel-files.sh; do
    while :; do
        result=0
        bash "$stage" "$1" || result=$?
        ((result != 0)) || break
        ((result == 75)) || exit "$result"
        sleep 10
    done
done
