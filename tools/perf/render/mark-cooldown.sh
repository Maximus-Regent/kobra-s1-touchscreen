#!/usr/bin/env bash
# Conservatively start the local cooldown after a manually verified release.
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    owner=$(cat /tmp/panel.lock/owner 2>/dev/null || true)
    case "$owner" in "render "*|"BROKEN render "*) exit 1 ;; esac
'
date +%s > /tmp/kobra-bench-render.last-slot
