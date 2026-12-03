#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${1:?Supply the private rebased workspace}
[[ $work == .build/* ]]
baseline=.build/final-boot-work/new3
reviewed=.build/design-r5-rw/new3
patch_file=$(mktemp .build/first-submit.XXXXXX)
trap 'rm -f -- "$patch_file"' EXIT
for file in kms_display.py ui_transition.py instant_nav.py; do
    diff -u --label "a/$file" --label "b/$file" "$baseline/$file" "$reviewed/$file" || [[ $? == 1 ]]
done >"$patch_file"
patch --batch --fuzz=0 -p1 -d "$work/new3" <"$patch_file"
