#!/usr/bin/env bash
set -euo pipefail
root=/home/z/kobra
prototype=$root/scratch/design/app
target=$(mktemp -d)
trap 'rm -rf -- "$target"' EXIT
mkdir "$target/a" "$target/b"
cp -a "$root/project/app/." "$target/a/"
cp -a "$target/a/." "$target/b/"
cp -a "$prototype"/{app.json,app.sh,kobra-ui.sh,main.py,moon.py,thumbs.py,thumbs_lv.py,assets} "$target/b/"
git -C "$target" diff --no-index --binary --no-prefix a b > "$target/PATCH.diff" || [[ $? == 1 ]]
test -s "$target/PATCH.diff"
cp "$target/PATCH.diff" "$prototype/PATCH.diff"
wc -l "$prototype/PATCH.diff"
