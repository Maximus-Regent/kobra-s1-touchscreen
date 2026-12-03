#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
build=$(mktemp -d /tmp/print-live-wake.XXXXXX)
trap 'rm -r -- "$build"' EXIT
arm-linux-gnueabihf-gcc -static -O2 -Wall -Wextra -Werror wake-probe.c -o "$build/arm-probe"
file "$build/arm-probe"
gcc -O2 -Wall -Wextra -Werror wake-probe.c -o "$build/host-probe"
"$build/host-probe" 0 3000 > "$build/host.json" &
pid=$!
sleep 3
kill -TERM "$pid"
wait "$pid"
cat "$build/host.json"
