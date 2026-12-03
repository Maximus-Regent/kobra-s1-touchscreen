#!/usr/bin/env bash
# A private host job with durable output survives the interactive launcher.
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ${1:-} != child ]]; then
    setsid -f bash "$PWD/launch-soak.sh" child "$@" </dev/null >/dev/null 2>&1
    exit
fi
output=$PWD/results/${2:-ordered-durable}
app=$PWD/${3:-integ-ordered-candidate}
endpoint=${4:-127.0.0.101}
runner=$(mktemp "$PWD/run-host.XXXXXX.sh")
cp "$PWD/run-host.sh" "$runner"
trap 'rm -f -- "$runner"' EXIT
printf '%s\n' "$$" > "$output.pid"
date -Is > "$output.started"
rc=0
KOBRA_MEMORY_HOST="$endpoint" KOBRA_MEMORY_OUTPUT="$output.jsonl" \
    bash "$runner" "$app" --seconds 3625 --verify-recovery || rc=$?
printf '%s\n' "$rc" > "$output.exit"
exit "$rc"
