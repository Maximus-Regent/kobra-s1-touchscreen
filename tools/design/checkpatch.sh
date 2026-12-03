#!/usr/bin/env bash
set -euo pipefail
root=/home/z/kobra
prototype=$root/scratch/design/app
target=$(mktemp -d)
trap 'rm -rf -- "$target"' EXIT
mkdir "$target/applied" "$target/expected"
cp -a "$root/project/app/." "$target/applied/"
cp -a "$target/applied/." "$target/expected/"
cp -a "$prototype"/{app.json,app.sh,kobra-ui.sh,main.py,moon.py,thumbs.py,thumbs_lv.py,assets} "$target/expected/"
cd "$target/applied"
git apply --check --binary "$prototype/PATCH.diff"
git apply --binary "$prototype/PATCH.diff"
diff -r "$target/expected" "$target/applied"
printf '%s\n' 'Project baseline + patch is byte-identical to the prototype overlay, including binary assets.'
