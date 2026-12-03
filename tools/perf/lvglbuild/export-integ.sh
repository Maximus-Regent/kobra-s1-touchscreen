#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

emit() {
    local old=$1 new=$2 path=$3 status=0
    diff -u --label "a/$path" "$old" --label "b/$path" "$new" || status=$?
    [ "$status" -eq 1 ]
}

{
    for path in main.py kobra-ui.sh; do
        cmp "integ-base/$path" "../../integ/app/$path"
        emit "integ-base/$path" "integ-candidate/$path" "$path"
    done
    for path in lvgl_loader.py artifacts/tuned/LICENCE.txt artifacts/tuned/THIRD_PARTY_NOTICES.txt; do
        emit /dev/null "integ-candidate/$path" "$path"
    done
} > PATCH-INTEG.diff
patch --dry-run -p1 -d integ-base < PATCH-INTEG.diff
git apply --check --directory=integ-base PATCH-INTEG.diff
emit ../../kdev.sh kdev-deploy.sh kdev.sh > PATCH-DEPLOY.diff
patch --dry-run -p1 -d ../.. < PATCH-DEPLOY.diff
