#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
layer=${1:-l1}
case "$layer" in
    l1) base=../../integ/stack/L1-touchfeel/app ;;
    l4) base=../../integ/stack/L4-files/app ;;
    websocket) base=websocket-base ;;
    *) exit 2 ;;
esac
files=(app.sh kobra-ui.sh main.py moon.py kms_display.py)
git_diff() {
    local code=0
    git diff --no-index --binary -- "$@" || code=$?
    [[ $code -le 1 ]]
}
for file in "${files[@]}"; do cmp -s "$base/$file" "$layer-base/$file"; done
{
    for file in "${files[@]}"; do git_diff "$layer-base/$file" "$layer-candidate/$file"; done
    git_diff /dev/null "$layer-candidate/startup.raw"
} | sed -e "s|a/$layer-base/|a/|g" -e "s|b/$layer-candidate/|b/|g" -e "s|a/$layer-candidate/|a/|g" > PATCH-INTEG.diff.tmp
patch_path=$PWD/PATCH-INTEG.diff.tmp
(cd "$base" && git apply --check "$patch_path")
mv -f PATCH-INTEG.diff.tmp PATCH-INTEG.diff
