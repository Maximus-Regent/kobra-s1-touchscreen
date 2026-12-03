#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' <<'SH'
target=/useremain/tmp/stockload/cache
if grep -q '^stockload ' /tmp/panel.lock/owner 2>/dev/null; then
    echo 'Stockload lock is still active; keeping its files' >&2
    exit 1
fi
if [ -d "$target" ] && [ "$(realpath "$target")" = "$target" ]; then
    rm -r -- "$target"
fi
python -c 'from pathlib import Path; root = Path("/useremain/tmp/stockload"); root.rmdir() if root.is_dir() and root.resolve() == root else None'
SH
