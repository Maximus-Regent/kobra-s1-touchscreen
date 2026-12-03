#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
here=$PWD
snapshot=$(mktemp -d)
trap 'rm -rf -- "$snapshot"' EXIT
mkdir -p "$snapshot/perf/perf-lab"
cp ../../perf-lab/{cli.py,worker.py,fixture.py,counter.c,compare.sh} "$snapshot/perf/perf-lab/"
# Preserve the synchronous Moon replay while providing Files' real lock primitive.
sed -i 's/Event=threading.Event)/Event=threading.Event, Lock=threading.Lock)/' "$snapshot/perf/perf-lab/worker.py"
ln -s "$(realpath ../../../design)" "$snapshot/design"
ln -s "$(realpath ../../bench)" "$snapshot/perf/bench"
render=()
if grep -q -- '--render-mode' "$snapshot/perf/perf-lab/cli.py"; then
    render=(--render-mode full)
    if [[ ${HOTPATH_PARTIAL:-} ]]; then
        render=(--render-mode partial)
    fi
fi
if [[ ${HOTPATH_PARTIAL:-} || ${HOTPATH_HOLD_GESTURE:-} ]]; then
    python3 trace_hold.py "$snapshot/perf/perf-lab/worker.py"
fi
bash "$snapshot/perf/perf-lab/compare.sh" "$(realpath "${HOTPATH_LAB_BASE:-../ab-base}")" \
    "$(realpath "${HOTPATH_LAB_CANDIDATE:-../ab-candidate}")" \
    "$@" "${render[@]}" --json "$here/results/${HOTPATH_LAB_OUTPUT:-perf-lab.json}"
