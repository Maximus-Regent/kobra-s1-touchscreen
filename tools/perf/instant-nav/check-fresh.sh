#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p evidence
python3 export-fresh.py
patch --dry-run --batch --fuzz=0 -p1 -d ../../integ/stack/L8-pre-kms/app -i "$PWD/PATCH-FRESH-DELTA.diff"
bash verify-host.sh fresh/app | tee evidence/fresh-host.log
set +e
INSTANT_NAV_REQUIRE_FRESH=1 PYTHONDONTWRITEBYTECODE=1 KOBRA_INSTANT_NAV=0 \
    PYTHONPATH="$PWD/../../integ/stack/L8-pre-kms/app:/home/z/design-host/pylv" \
    /home/z/venv-design/bin/python verify_host.py >evidence/fresh-baseline.log 2>&1
rc=$?
set -e
test "$rc" -ne 0
grep -F 'AssertionError: Tap submitted an obsolete Filament snapshot' evidence/fresh-baseline.log
