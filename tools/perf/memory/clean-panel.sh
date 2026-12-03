#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
panel=(ssh -o BatchMode=yes -o ConnectTimeout=6 kobra)
"${panel[@]}" 'cat /tmp/memory/app.log' > results/panel/app.log
"${panel[@]}" 'sh -s' <<'SH'
set -eu
[ ! -L /useremain/tmp/memory ] && [ ! -L /tmp/memory ]
rm -rf /useremain/tmp/memory /tmp/memory
SH
