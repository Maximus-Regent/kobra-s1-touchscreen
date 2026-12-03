#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
stack=/home/z/kobra/scratch/integ/stack
original="$stack/L14-fx60-release/app"
final="$stack/L17.1-touch-grab/app"
grep -q "touch grabbed pid=%d" "$final/queued_pointer.py"
(
    cd "$final"
    sha256sum --quiet -c ../SHA256SUMS
)
mkdir -p retirement/app-l17
for ours in retirement/app/*; do
    name=${ours##*/}
    if [ -f "$original/$name" ]; then
        git merge-file -p -L "$name (L17.1)" -L "$name (L14)" -L "$name (retirement)" "$final/$name" "$original/$name" "$ours" > "retirement/app-l17/$name"
    else
        cp "$ours" "retirement/app-l17/$name"
    fi
done
