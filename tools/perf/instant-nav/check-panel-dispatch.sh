#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build evidence
work=$(mktemp -d "$PWD/build/panel-dry.XXXXXX")
trap 'rm -r -- "$work"' EXIT
dispatch=$PWD/panel-dispatch.sh
log=panel-dry-run.log
if [[ ${1:-} == staged ]]; then
    mkdir "$work/staged"
    tar -cf - -C build/stage . | tar -xf - -C "$work/staged"
    dispatch=$work/staged/tools/panel-dispatch.sh
    log=panel-staged-dry-run.log
fi
mkdir "$work/panel.lock"
printf 'different-track 1\n' >"$work/panel.lock/owner"
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
if sh "$dispatch" --dry-run "$work" "$port"; then
    echo 'Dry run accepted another track lock' >&2
    exit 1
fi
printf 'instant-nav 1\n' >"$work/panel.lock/owner"
PATH="$(dirname "$(command -v python3)"):$HOME/venv-design/bin:$PATH" \
    sh "$dispatch" --dry-run "$work" "$port" | tee "evidence/$log"
test ! -d "$work/panel.lock"
