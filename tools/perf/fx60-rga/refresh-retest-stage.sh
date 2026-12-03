#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply the queued retest name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
stage=.build/retest-$name
exec 9>.build/panel.lock
flock -n 9
test -f "$stage/retest-session.sh"
cp demo.py fx_transition.py retest-session.sh "$stage/"
sha256sum "$stage"/* >"results/$name/staged.sha256"
