#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
stacks=$track/../../integ/sprint-stack
base=$stacks/L8-kms-idle-noflash-memgate-scaler/app
prefix=$stacks/L8-kms-idle-noflash-memgate-scaler-k3pid/app
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
files=(kobra-ui.sh main.py files_thumb_pixels.py thumb_cache.py)
(
    for file in "${files[@]}"; do
        status=0
        diff -u --label "a/$file" --label "b/$file" "$base/$file" "scaler2/$file" || status=$?
        [[ $status == 1 ]]
    done
) > "$work/delta"
mkdir "$work/patched" "$work/archive"
cp -a "$prefix/." "$work/patched/"
patch --batch --forward --fuzz=0 -d "$work/patched" -p1 < "$work/delta"
sh -n "$work/patched/kobra-ui.sh"
tar -cf "$work/app.tar" -C "$work/patched" .
tar -xf "$work/app.tar" -C "$work/archive"
mv "$work/delta" "$track/PATCH-SCALER2-DELTA.diff"
python=$HOME/venv-design/bin/python
"$python" -I -B "$track/check-scaler2-policy.py" "$work/archive" | tee results/scaler2-policy.txt
bash "$track/check-scaler2-maps.sh" "$work/archive" 2>&1 | tee results/scaler2-qemu-maps.txt
if [[ ${1:-} == --check-only ]]; then
    exit 0
fi
run_idle() {
    cd "$HOME/design-host/run"
    "$python" -I -B "$track/check-scaler2-idle.py" "$1" "$2" "${3:-60}"
}
run_idle "$stacks/L8-kms-idle-noflash/app" baseline "${1:-60}" > "$track/results/scaler2-idle-baseline.jsonl" &
baseline=$!
run_idle "$work/archive" candidate "${1:-60}" > "$track/results/scaler2-idle-candidate.jsonl" &
candidate=$!
status=0
wait "$baseline" || status=$?
wait "$candidate" || status=$?
exit "$status"
