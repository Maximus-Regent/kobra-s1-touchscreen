#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
    cd /useremain/tmp/moonclient/paired
    set --
    for file in base.sha256 panel.jsonl panel.err *.log *.out; do
        if [ -f "$file" ]; then set -- "$@" "$file"; fi
    done
    tar -cf - "$@"
' | tar -xf - -C results
