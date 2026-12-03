#!/bin/bash
set -euo pipefail
session=${1:-synthetic1}
[[ $session =~ ^synthetic[a-zA-Z0-9_-]*$ ]] || exit 2
ssh -o BatchMode=yes -o ConnectTimeout=5 "${PRINTER_SSH:-kobra}" "
    cat /tmp/panel.lock/owner 2>/dev/null || true
    if [ -f '/useremain/tmp/lvglbuild/$session.log' ]; then tail -n 10 '/useremain/tmp/lvglbuild/$session.log'; fi
    if [ -f '/useremain/tmp/lvglbuild/$session/panel.jsonl' ]; then wc -l '/useremain/tmp/lvglbuild/$session/panel.jsonl'; fi
"
