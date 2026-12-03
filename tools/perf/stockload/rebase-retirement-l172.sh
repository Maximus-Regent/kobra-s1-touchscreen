#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
stack=/home/z/kobra/scratch/integ/stack
original="$stack/L14-fx60-release/app"
final="$stack/L17.2/app"
printf '%s  %s\n' \
    d9aff6e368b07103dec0d237bf509e5f7919db0808a7a41fc613145f3de155ce "$final/../SHA256SUMS" \
    fa349e4c4c5315b38a5f595cae55e8e62e2705d03a05aee53c9b4a272e98c4f1 "$final/main.py" |
    sha256sum --quiet -c -
(
    cd "$final"
    sha256sum --quiet -c ../SHA256SUMS
)
mkdir -p retirement/app-l172
for ours in retirement/app/*; do
    name=${ours##*/}
    if [ -f "$original/$name" ]; then
        git merge-file -p -L "$name (L17.2)" -L "$name (L14)" -L "$name (retirement)" "$final/$name" "$original/$name" "$ours" > "retirement/app-l172/$name"
    else
        cp "$ours" "retirement/app-l172/$name"
    fi
done
