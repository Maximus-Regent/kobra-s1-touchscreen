#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
    grep -q "^fx60-kms " /tmp/panel.lock/owner || exit 1
    root=/useremain/tmp/fx60-kms
    for mode in base app; do
        cd "$root/$mode" || exit 1
        PYTHONDONTWRITEBYTECODE=1 nice -n 19 python -c "import app_lab, main; print(main.App.__name__)" || exit 1
    done
    PYTHONDONTWRITEBYTECODE=1 nice -n 19 python -c "from kms_motion import Pixels; Pixels(); print(\"ARM helper loaded\")"
' | tee evidence/staged-imports.log
