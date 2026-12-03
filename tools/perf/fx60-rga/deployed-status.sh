#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra '
    for file in /tmp/kobra-ui-app.pid /tmp/kobra-ui.pid; do printf "%s " "$file"; cat "$file" 2>&1; done
    ps | awk '\''/[p]ython main[.]py|[k]obra-ui.sh|[K]3SysUi/ {print}'\''
    cd /useremain/tmp/fx60-rga/retest-clean-boot && :; if test -f kernel-before.log; then echo "Lease was acquired earlier"; fi'
