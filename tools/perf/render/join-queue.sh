#!/usr/bin/env bash
# Add this track to the shared queue if it does not already have a reservation.
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    queue=/tmp/panel.next
    if ! grep -q "^render " "$queue" 2>/dev/null; then
        printf "render %s\n" "$(date +%s)" >> "$queue"
    fi
    cat "$queue"
'
