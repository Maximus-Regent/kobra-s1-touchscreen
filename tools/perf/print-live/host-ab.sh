#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
py=/home/z/venv-design/bin/python
mkdir -p evidence/host
for cadence in 1.0 0.25; do
    for run in old:1 app:1 app:2 old:2; do
        arm=${run%:*}
        round=${run#*:}
        out=evidence/host/$cadence-$arm
        "$py" -B measure_host.py "$arm" --cadence "$cadence" > "$out-$round.json"
        if [[ $round = 1 ]]; then
            "$py" -B measure_host.py "$arm" --cadence "$cadence" --mutations > "$out-mutations.json"
        fi
    done
done
for arm in old app; do
    "$py" -B measure_host.py "$arm" --seconds 1 --shot "evidence/host/$arm.png" >/dev/null
done
