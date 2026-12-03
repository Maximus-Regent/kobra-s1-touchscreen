#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
integ=../../integ
test -f "$integ/READY"
files=(app.sh kobra-ui.sh main.py moon.py)
mkdir -p integ-base integ-candidate
for file in "${files[@]}"; do
    cp -p "$integ/app/$file" "integ-base/$file"
    candidate="integ-candidate/$file"
    if ! diff3 -m -L integ -L prototype-base -L startup -- "integ-base/$file" "proto-base/$file" "app/$file" > "$candidate"; then
        printf 'Resolve %s before exporting the integration patch.\n' "$candidate" >&2
        exit 1
    fi
done
for file in ui_motion.py perfmon.py queued_pointer.py; do
    if [[ -f $integ/app/$file ]]; then
        cp -p "$integ/app/$file" "integ-base/$file"
        cp -p "integ-base/$file" "integ-candidate/$file"
    fi
done
cp -p app/startup.raw integ-candidate/
git_diff() {
    local code=0
    git diff --no-index --binary -- "$@" || code=$?
    [[ $code -le 1 ]]
}
{
    for file in "${files[@]}"; do git_diff "integ-base/$file" "integ-candidate/$file"; done
    git_diff /dev/null integ-candidate/startup.raw
} > PATCH-INTEG.diff.tmp
sed -e 's|a/integ-base/|a/|g' -e 's|b/integ-candidate/|b/|g' \
    -e 's|a/integ-candidate/|a/|g' PATCH-INTEG.diff.tmp > PATCH-INTEG.diff
rm -f PATCH-INTEG.diff.tmp
patch_path=$PWD/PATCH-INTEG.diff
(cd "$integ/app" && git apply --check "$patch_path")
