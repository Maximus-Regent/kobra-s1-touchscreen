#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p evidence build
# Reuse the Files-fast runner's L4-compatible warm fixture and change its
# application paths and measured interaction.
runner=$(mktemp "$PWD/build/perf-lab.XXXXXX")
trap 'rm -f -- "$runner"' EXIT
sed -e 's@cd "$(dirname "$0")"@cd "$(dirname "$0")/.."@' \
    -e 's@Lock=threading.Lock)@Lock=threading.Lock, Condition=threading.Condition)@' \
    -e '/source = path.read_text()/a\source = source.replace("client._poll_light()", "client._read_light()")' \
    -e 's@mkdir -p "$track/results"@mkdir -p "$track/evidence"@' \
    -e 's@compare "$track/base" "$track/app" files@compare "$track/build/ordered-base" "$track/app" tabs.controls@' \
    -e 's@"$track/results/perf-lab-partial-l3.json"@"$track/evidence/perf-lab-ordered.json"@' \
    ../files-fast/run-perf-lab.sh >"$runner"
bash "$runner" |& tee evidence/perf-lab-ordered.log
