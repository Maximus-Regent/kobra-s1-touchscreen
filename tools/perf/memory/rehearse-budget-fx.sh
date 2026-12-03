#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
fx=../fx60-rga
stage=${1:?Fresh private stage}
delta=${2:?Budget delta on design prefix}
archive=${3:-$fx/.build/joint-l9-design-cut-host.tar}
digest=${4:-654b5bba47f0ce58a036baae81497ba71fa99fc7918c90fa510fc8573825dbf2}
printf '%s  %s\n' "$digest" "$archive" |
    sha256sum --check --status
mkdir "$stage"
tar -xf "$archive" -C "$stage" ./candidate
mv "$stage/candidate" "$stage/base"
cp -a "$stage/base" "$stage/candidate"
patch --batch --fuzz=0 -p1 -d "$stage/candidate" < "$delta"
cc -O3 -shared -fPIC -Wall -Wextra -Werror "$stage/candidate/ui_transition_rows.c" \
    -o "$stage/ui_transition.so"
cp "$stage/ui_transition.so" "$stage/candidate/artifacts/ui_transition.so"
export PYTHONDONTWRITEBYTECODE=1
python=/home/z/venv-design/bin/python
variant=fixes
if grep -q first_submit_timeout "$stage/candidate/ui_transition.py"; then variant=shipping; fi
"$python" -I "$fx/check-integ-transition.py" "$stage/candidate" "$fx/.build/retest-latency-profile" \
    ../kms-tune "$variant"
"$python" -I ../kms-tune/test_ownership.py "$stage/candidate" -v
bash verify-budget.sh "$stage/base" "$stage/candidate" "results/$stage-abba.jsonl"
