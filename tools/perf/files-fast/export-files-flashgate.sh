#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
base=$track/../../integ/sprint-stack/L8-scaler2-final-k3pid-nice-viewdeadline-mmu-instant/app
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
status=0
diff -u --label a/thumb_cache.py --label b/thumb_cache.py "$base/thumb_cache.py" flashgate/thumb_cache.py > "$work/delta" || status=$?
[[ $status == 1 ]]
mkdir "$work/patched" "$work/extracted"
cp -a "$base/." "$work/patched/"
patch --batch --forward --fuzz=0 -d "$work/patched" -p1 < "$work/delta"
cmp "$work/patched/thumb_cache.py" flashgate/thumb_cache.py
tar -cf "$work/app.tar" -C "$work/patched" .
tar -xf "$work/app.tar" -C "$work/extracted"
python=$HOME/venv-design/bin/python
{
    "$python" -I -B check-files-flashgate.py "$base" --before
    "$python" -I -B check-files-flashgate.py "$work/extracted"
    "$python" -I -B check-scaler2-policy.py "$work/extracted"
} | tee results/files-flashgate-policy.txt
mv "$work/delta" "$track/PATCH-FLASHGATE-DELTA.diff"
if [[ ${1:-} == --check-only ]]; then
    exit 0
fi
cd "$HOME/design-host/run"
export FILES_HOST_FFMPEG=$HOME/files-fast-host-ffmpeg/usr/lib/x86_64-linux-gnu
export LD_LIBRARY_PATH=$FILES_HOST_FFMPEG
if [[ ${1:-} == --pair-only ]]; then
    FILES_FLOW_REPEATS=16 "$python" -I -B "$track/check-scaler2-idle.py" "$base" candidate --flow --tap > "$track/results/files-flashgate-pair-before.json" &
    before=$!
    FILES_FLOW_REPEATS=16 "$python" -I -B "$track/check-scaler2-idle.py" "$work/extracted" candidate --flow --tap > "$track/results/files-flashgate-pair-after.json" &
    after=$!
    status=0
    wait "$before" || status=$?
    wait "$after" || status=$?
    exit "$status"
fi
FILES_FLOW_REPEATS=12 "$python" -I -B "$track/check-scaler2-idle.py" "$work/extracted" candidate --flow --tap > "$track/results/files-flashgate-flow.json" &
flow=$!
"$python" -I -B "$track/check-scaler2-idle.py" "$work/extracted" candidate > "$track/results/files-flashgate-idle.jsonl" &
idle=$!
status=0
wait "$flow" || status=$?
wait "$idle" || status=$?
exit "$status"
