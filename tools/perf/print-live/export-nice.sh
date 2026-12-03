#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
out=PATCH-NICE.diff
: > "$out"
for file in main.py kobra-ui.sh; do
    diff -u --label "a/$file" "nice-base/$file" --label "b/$file" "nice-app/$file" >> "$out" || [[ $? = 1 ]]
done
diff -u --label /dev/null /dev/null --label b/ui_priority.py nice-app/ui_priority.py >> "$out" || [[ $? = 1 ]]
verify=$(mktemp -d /tmp/print-live-nice-verify.XXXXXX)
trap 'rm -r -- "$verify"' EXIT
cp nice-base/{main.py,kobra-ui.sh} "$verify/"
patch -d "$verify" -p1 --fuzz=0 < "$out"
for file in main.py kobra-ui.sh ui_priority.py; do cmp "$verify/$file" "nice-app/$file"; done
sha256sum nice-base/{main.py,kobra-ui.sh,kms_display.py} nice-app/{main.py,kobra-ui.sh,ui_priority.py} > NICE-SHA256SUMS
