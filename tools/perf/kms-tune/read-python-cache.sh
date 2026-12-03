#!/bin/bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra 'sh -s' <<'REMOTE'
python3 -V 2>&1
app=/useremain/home/rinkhals/apps/90-kobra-ui
for cache in "$app/__pycache__" /useremain/rinkhals/.current/opt/rinkhals/ui/lvgl/__pycache__; do
    if [ -d "$cache" ]; then
        printf 'Cache present %s\n' "$cache"
        ls -1 "$cache" | head -25
    else
        printf 'Cache absent %s\n' "$cache"
    fi
done
REMOTE
