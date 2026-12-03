#!/bin/sh
# Run from the flash-staged app directory while panel-session.sh owns the lock.
set -eu
ln -sfn "$1" fonts
export KOBRA_MOONRAKER=http://127.0.0.1:7199 NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
export KOBRA_PID_PATH="$KOBRA_RUNTIME_DIR/app.pid" KOBRA_LOG_PATH="$KOBRA_RUNTIME_DIR/app.log"
export KOBRA_CACHE="$KOBRA_RESULTS/../thumb-cache" KOBRA_TEST_HERO_CACHE="$KOBRA_RESULTS/../live"
export KOBRA_HERO_TINT_WORKER=0 KOBRA_HERO_INTRO=reveal KOBRA_DIM_AFTER=90 TZ='EST5EDT,M3.2.0,M11.1.0'
runner=${KOBRA_TEST_RUNNER:-exercise_widget.py}
child=

stop_runner() {
    trap - HUP INT TERM
    if [ -n "$child" ]; then kill "$child" 2>/dev/null || true; wait "$child" 2>/dev/null || true; fi
    exit 130
}
trap stop_runner HUP INT TERM

run_case() {
    local mode label rc
    mode=$1 label=$2 rc=0
    rm -f "$KOBRA_PID_PATH" "$KOBRA_LOG_PATH" "$KOBRA_LOG_PATH.1" fake.json fake.new
    export KOBRA_TEST_METRIC_LABEL=$label
    nice -n 10 python -I -c 'import os, runpy, sys; sys.path.insert(0, os.getcwd()); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")' \
        "$runner" "$mode" > "$KOBRA_RESULTS/$label-stdout.log" 2>&1 &
    child=$!
    wait "$child" || rc=$?
    child=
    cat "$KOBRA_RESULTS/$label-stdout.log"
    if [ -f "$KOBRA_LOG_PATH" ]; then cp "$KOBRA_LOG_PATH" "$KOBRA_RESULTS/$label-app.log"; fi
    rm -f "$KOBRA_PID_PATH"
    return "$rc"
}

export KOBRA_TEST_COLD_ARM=design
run_case cold widget-cold-design
export KOBRA_TEST_COLD_ARM=integ
run_case cold widget-cold-integ
unset KOBRA_TEST_COLD_ARM
run_case tap widget-tap
