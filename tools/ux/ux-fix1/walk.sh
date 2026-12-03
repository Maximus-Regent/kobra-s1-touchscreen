#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra
ux=/home/z/kobra/scratch/ux-fix1
phase=$1
shift
if [[ $phase == before ]]; then
    app=$PWD/scratch/integ/stack/L17.1-touch-grab/app
else
    app=$ux/work/app
    export UX_EXPECT_AFTER=1
fi
if [[ $1 == ux_* ]]; then export WALK_DRIVER=$ux/work/ux_walk.py; fi
export WALK_WORK=$ux/work/walk-$phase PYTHONDONTWRITEBYTECODE=1
mkdir -p "$WALK_WORK/gcodes" "$ux/shots/$phase"
cp --update=none /home/z/design-host/r5/gcodes/*.png "$WALK_WORK/gcodes/"
pids=()
for journey in "$@"; do
    /home/z/venv-design/bin/python -B "${WALK_DRIVER:-scratch/review/fable-walk1/harness/walk.py}" \
        "$journey" "$ux/shots/$phase" "$app" > "$WALK_WORK/$journey.stdout" 2>&1 &
    pids+=("$!")
done
result=0
for pid in "${pids[@]}"; do wait "$pid" || result=1; done
tail -n 2 "$WALK_WORK"/*.stdout
exit "$result"
