#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra 'cd /useremain/tmp/fx60-rga 2>/dev/null || exit 0
    for path in session.log app-*-*.log input-*-*.log memory.log; do
        if test -f "$path"; then echo "$path"; tail -n 5 "$path" | cut -c1-400; fi
    done'
