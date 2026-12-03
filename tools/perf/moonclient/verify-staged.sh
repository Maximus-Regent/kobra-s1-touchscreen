#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
staged=$1
temp=$(mktemp -d)
trap 'rm -r -- "$temp"' EXIT
cp app/{main,moon,moonwire}.py "$temp/"
git -C "$temp" apply -R "$PWD/PATCH-INTEG.diff"
cmp "$temp/moon.py" "$staged/old/moon.py"
cmp app/moon.py "$staged/new/moon.py"
(cd "$temp" && sha256sum main.py moon.py) > results/panel-base.sha256
diff -u "$temp/main.py" "$staged/old/main.py" || [[ $? == 1 ]]
