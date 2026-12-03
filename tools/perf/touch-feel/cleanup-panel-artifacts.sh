#!/bin/bash
set -eu
cd "$(dirname "$0")"
for arm in base1 candidate1 base2 candidate2; do
    test -s "evidence/$arm.lat" && test -s "evidence/$arm.csv"
done
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' >evidence/panel-app.log <<'SH'
set -eu
owner=$(awk 'NR==1{print $1}' /tmp/panel.lock/owner 2>/dev/null || true)
[ "$owner" != touch-feel ]
if [ -f /tmp/touch-feel/app.log ]; then cat /tmp/touch-feel/app.log; fi
rm -rf /tmp/touch-feel /useremain/tmp/touch-feel
SH
