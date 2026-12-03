#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
integ=../../integ
test -f "$integ/READY"
base=${1:-$integ/stack/L4-files/app}
stage=$(mktemp -d)
trap 'rm -r -- "$stage"' EXIT
mkdir -p "$stage/base" "$stage/check" results
cp "$base/"{main,moon}.py "$stage/base/"
(cd "$stage/base" && sha256sum main.py moon.py) > results/patch-base.sha256
python3 -B prepare.py "$stage/base" app
{
    for file in main.py moon.py; do
        diff -u --label "a/$file" --label "b/$file" "$stage/base/$file" "app/$file" || [[ $? == 1 ]]
    done
    diff -u --label /dev/null --label b/moonwire.py /dev/null app/moonwire.py || [[ $? == 1 ]]
} > PATCH-INTEG.diff
cp "$stage/base/"{main,moon}.py "$stage/check/"
git -C "$stage/check" apply --check "$PWD/PATCH-INTEG.diff"
git -C "$stage/check" apply "$PWD/PATCH-INTEG.diff"
for file in main.py moon.py moonwire.py; do
    cmp "$stage/check/$file" "app/$file"
done
git -C "$base" apply --check "$PWD/PATCH-INTEG.diff"
