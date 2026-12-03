#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
run=${1:-app-clean}
[[ $run =~ ^[a-zA-Z0-9_-]+$ ]]
[[ -s evidence/$run/runner.log ]]
grep -q 'Panel released' "evidence/$run/runner.log"
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
    if grep -qs "^fx60-kms " /tmp/panel.lock/owner /tmp/panel.next; then
        exit 1
    fi
    rm -rf /useremain/tmp/fx60-kms /tmp/fx60-kms
'
