#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
base=../../../project/app
tmp=$(mktemp ./PATCH.diff.XXXXXX)
trap 'rm -f -- "$tmp"' EXIT

append_diff() {
    local rc=0
    diff -u --label "$1" --label "b/$3" "$2" "$3" >>"$tmp" || rc=$?
    ((rc <= 1))
}

for file in main.py moon.py app.sh kobra-ui.sh; do
    append_diff "a/$file" "$base/$file" "$file"
done
for file in fbdev_180.py kms_display.py kms_restore.py queued_pointer.py thumb_cache.py; do
    append_diff /dev/null /dev/null "$file"
done
mv -f -- "$tmp" PATCH.diff
bash verify-local.sh
