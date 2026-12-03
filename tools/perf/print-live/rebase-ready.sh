#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
base=../../integ
previous=${1:-prototype}
[[ $previous =~ ^[a-zA-Z0-9_-]+$ && -f $base/READY && ! -e old.$previous && ! -e app.$previous ]]
temp=$(mktemp -d /tmp/print-live-rebase.XXXXXX)
trap 'rm -r -- "$temp"' EXIT
diff -u --label a/main.py old/main.py --label b/main.py app/main.py > "$temp/prototype.diff" || [[ $? = 1 ]]
mkdir "$temp/old" "$temp/app" "$temp/verify"
cp -a "$base/app/." "$temp/old"
cp -a "$temp/old/." "$temp/app"
patch -d "$temp/app" -p1 --fuzz=0 < "$temp/prototype.diff"
diff -u --label a/main.py "$temp/old/main.py" --label b/main.py "$temp/app/main.py" > PATCH-INTEG.diff || [[ $? = 1 ]]
cp "$temp/old/main.py" "$temp/verify/"
patch -d "$temp/verify" -p1 --fuzz=0 < PATCH-INTEG.diff
cmp "$temp/verify/main.py" "$temp/app/main.py"
mv old "old.$previous"
mv app "app.$previous"
mv "$temp/old" "$temp/app" .
sha256sum old/main.py app/main.py old/moon.py > BASE-SHA256SUMS
if [[ -d evidence/host ]]; then mv evidence/host "evidence/host-$previous"; fi
