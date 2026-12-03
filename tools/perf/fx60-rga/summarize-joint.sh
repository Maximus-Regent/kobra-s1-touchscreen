#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Provide the panel result name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
result=results/$name
log=$result/printer/session.log
if [[ ! -s $log ]]; then log=$result/session.log; fi
python3 -B summarize-joint.py "$log" "$result/missed-vblanks.csv" | tee "$result/timings.md"
