#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
old=${1:?Supply the prior exact archive}
name=${2:?Supply the new session name}
[[ $old =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ && $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
stage=$(mktemp -d .build/fade-reseal.XXXXXX)
trap 'rm -rf -- "$stage"' EXIT
sha256sum --check --status "results/$old/staged.sha256"
tar -xf ".build/joint-$old.tar" -C "$stage"
test -f "$stage/fade-only"
mkdir "results/$name"
diff -u "$stage/tools/joint-session.py" joint-session.py >"results/$name/preflight-change.diff" || [[ $? == 1 ]]
cp joint-session.py "$stage/tools/"
tar -cf ".build/joint-$name.tar" -C "$stage" .
sed '$d' "results/$old/staged.sha256" >"results/$name/staged.sha256"
sha256sum ".build/joint-$name.tar" >>"results/$name/staged.sha256"
sha256sum --check --status "results/$name/staged.sha256"
