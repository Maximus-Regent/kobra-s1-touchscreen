#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
case "${1:-}" in
    '') mode=panel-check ;;
    --standby) mode=panel-standby ;;
    *) printf 'Usage: %s [--standby]\n' "$0" >&2; exit 2 ;;
esac
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra "python - $mode" < retirement/app/reboot_guard.py
