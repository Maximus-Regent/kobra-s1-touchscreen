#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
app=$(realpath "${1:-../../integ/stack/L8-pre-kms/app}")
mkdir -p results/host-l8-player
python=/home/z/venv-design/bin/python
for run in 1 2 3; do
    env -u KOBRA_BOOT_STAGE -u KOBRA_BOOT_HANDOFF -u KOBRA_BOOT_PID -u KOBRA_SPLASH_SHOWN \
        "$python" host-cold.py "$app" --emulated-kms > "results/host-l8-player/no-player-$run.log"
    "$python" host-cold.py "$app" --emulated-kms --boot-player > "results/host-l8-player/player-$run.log"
done
grep -hE '^(Boot player claim|App to first flush|Probe entry)' results/host-l8-player/*.log
