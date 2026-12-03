#!/usr/bin/env bash
set -euo pipefail
D=/home/z/kobra/scratch/design
check=$(mktemp -d)
trap 'rm -rf -- "$check"' EXIT
patchfile=$check/delta.diff
for name in main.py moon.py; do
    diff -u --label "a/$name" --label "b/$name" "$D/app/$name" "$D/r5.1/app/$name" >> "$patchfile" || [[ $? == 1 ]]
    cp "$D/app/$name" "$check/$name"
done
test -s "$patchfile"
git -C "$check" apply --check "$patchfile"
git -C "$check" apply "$patchfile"
for name in main.py moon.py; do
    cmp "$check/$name" "$D/r5.1/app/$name"
done
cp "$patchfile" "$D/PATCH-R5.1-DELTA.diff"
printf '%s\n' 'Design r5 + r5.1 delta reproduced both updated source files byte for byte.'
