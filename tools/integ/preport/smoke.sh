#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base=$PWD
render=$base/../../perf/render
runner=$(mktemp /tmp/kobra-preport.XXXXXX)
trap 'rm -f "$runner"' EXIT
sed -e 's|127.0.0.23|127.0.0.38|' \
    -e 's|out=$track/results/fix-round-1-host/$1|out=$PREPORT/evidence|' \
    -e 's|"$track/main.py"|"$PREPORT/app/main.py"|' \
    -e 's|cp "$track/moon.py"|cp "$PREPORT/app/"{moon,ui_motion,perfmon,queued_pointer,thumbs,thumbs_lv}.py|' \
    -e 's|script=$track/review-fix-checks.txt|script=$PREPORT/smoke.txt|' \
    -e '/^script=\$review/i\python3 -B "$PREPORT/../replay-pointer.py" "$state/sim2.py"\nln -s "$PREPORT/app/assets" "$state/run/assets"\nln -s "$PREPORT/app/assets" "$state/app/assets"\nln -s "$PREPORT/app/thumbs.py" "$state/run/thumbs.py"\nexport KOBRA_CACHE="$state/cache" KOBRA_CJK_FONT=/home/z/design-host/NotoSansHans-Medium.otf' \
    "$render/run-review-host.sh" > "$runner"
export PREPORT=$base
bash "$runner" fix-checks
