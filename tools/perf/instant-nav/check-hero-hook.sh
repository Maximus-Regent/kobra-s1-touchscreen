#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p evidence
bash build.sh
python3 export-hero-hook.py
patch --dry-run --batch --fuzz=0 -p1 -d hero-hook/base -i "$PWD/PATCH-HERO-HOOK-DELTA.diff"
export INSTANT_NAV_HERO_TEST=1 PYTHONDONTWRITEBYTECODE=1 KOBRA_INSTANT_NAV=0
venv=/home/z/venv-design/bin/python
PYTHONPATH="$PWD/hero-hook/app:/home/z/design-host/pylv" "$venv" verify_host.py |& tee evidence/hero-hook-host.log
set +e
PYTHONPATH="$PWD/hero-hook/base:/home/z/design-host/pylv" "$venv" verify_host.py >evidence/hero-hook-baseline.log 2>&1
rc=$?
set -e
test "$rc" -ne 0
grep -F 'AssertionError: Tap submitted an obsolete Hero snapshot' evidence/hero-hook-baseline.log
