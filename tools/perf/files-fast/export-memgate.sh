#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
base=../../integ/sprint-stack/L8-kms-idle/app
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
(
    for file in main.py thumb_cache.py; do
        status=0
        diff -u --label "a/$file" --label "b/$file" "$base/$file" "memgate/$file" || status=$?
        [[ $status == 1 ]]
    done
) > "$work/delta"
cp "$base/"{main,thumb_cache}.py "$work/"
patch --batch --forward --fuzz=0 -d "$work" -p1 < "$work/delta"
for file in main.py thumb_cache.py; do cmp "memgate/$file" "$work/$file"; done
python3 -B -m py_compile "$work/"{main,thumb_cache}.py
/home/z/venv-design/bin/python -B check-memgate.py "$work" | tee results/memgate-host.txt
mv "$work/delta" "$track/PATCH-MEMGATE-DELTA.diff"
