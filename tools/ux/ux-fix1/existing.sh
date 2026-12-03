#!/usr/bin/env bash
set -uo pipefail
cd /home/z/kobra
ux=$PWD/scratch/ux-fix1
phase=$1
shift
export KOBRA_MOONRAKER=http://127.0.0.1:9 PYTHONDONTWRITEBYTECODE=1 KOBRA_LVGL_STOCK=1
if [[ $phase == before ]]; then
    export INTEG_CANDIDATE=$PWD/scratch/integ/stack/L17.1-touch-grab/app
else
    export INTEG_CANDIDATE=$ux/work/app
fi
export INTEG_HOST_OUT=$ux/work/suites-$phase PYTHONPATH=$INTEG_CANDIDATE:/home/z/design-host/pylv
mkdir -p "$INTEG_HOST_OUT"
venv=/home/z/venv-design/bin/python
pids=()
checks=("$@")
for check in "$@"; do
    case $check in
        review-motion|review-retry)
            cmd=("$venv" -B "scratch/integ/check-$check.py" "$INTEG_CANDIDATE");;
        printmode)
            cmd=("$venv" -B scratch/perf/print-live/check_printmode.py "$INTEG_CANDIDATE");;
        *) cmd=(bash scratch/integ/verify-host.sh "$check");;
    esac
    timeout 180 "${cmd[@]}" > "$INTEG_HOST_OUT/runner-$check.log" 2>&1 &
    pids+=("$!")
done
for i in "${!pids[@]}"; do
    wait "${pids[$i]}"
    printf '%s %s\n' "$?" "${checks[$i]}"
done > "$INTEG_HOST_OUT/status.txt"
cat "$INTEG_HOST_OUT/status.txt"
