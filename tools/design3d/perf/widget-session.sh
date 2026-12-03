#!/bin/sh
# Sourced by panel-session.sh under the design3d lock.
ln -sfn "$deployed/fonts" fonts
rm -f fake.json fake.new "$KOBRA_RESULTS/fake-posts.log" app.log app.log.1
export KOBRA_MOONRAKER=http://127.0.0.1:7199 NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
export KOBRA_PID_PATH=/tmp/design3d/app.pid KOBRA_LOG_PATH=/tmp/design3d/app.log
export KOBRA_HERO_DIR=${KOBRA_HERO_DIR:?printer pack directory}
export KOBRA_CACHE=/useremain/tmp/design3d/results/thumb-cache
export KOBRA_HERO_TINT_WORKER=0
export TZ='EST5EDT,M3.2.0,M11.1.0' KOBRA_DIM_AFTER=90
failed=0
app_case() {
    local name mode limit status
    name=$1 mode=$2 limit=$3 status=0
    export KOBRA_TEST_METRIC_LABEL=$name
    guarded "$limit" "$name" nice -n 10 python exercise_widget.py "$mode" \
        > "$KOBRA_RESULTS/$name-stdout.log" 2>&1 || status=$?
    cat "$KOBRA_RESULTS/$name-stdout.log"
    [ ! -f app.log ] || cp app.log "$KOBRA_RESULTS/$name-app.log"
    if [ "$mode" = cache ] && [ -f "$KOBRA_RESULTS/widget-cache-frames.log" ]; then
        mv "$KOBRA_RESULTS/widget-cache-frames.log" "$KOBRA_RESULTS/$name-frames.log"
    fi
    rm -f app.log app.log.1 app.pid
    [ "$status" -ne 76 ] || exit "$status"
    if [ "$status" -ne 0 ]; then failed=$status; fi
    return "$status"
}

cache=/useremain/tmp/design3d/tint-printer-$(date +%s)
if [ "${KOBRA_TEST_TAP_ONLY:-0}" = 1 ]; then
    export KOBRA_TEST_HERO_CACHE=$cache/live KOBRA_HERO_INTRO=reveal
    memory_check before-cold-confirmation
    app_case widget-cold cold 32 || true
    cold_status=$failed
    if ! app_case widget-tap-first tap 32; then
        if [ -f "$KOBRA_RESULTS/widget-tap-frames.log" ]; then
            mv "$KOBRA_RESULTS/widget-tap-frames.log" "$KOBRA_RESULTS/widget-tap-first-frames.log"
        fi
        failed=$cold_status
        app_case widget-tap-retry tap 32 || true
    fi
    exit "$failed"
fi
export KOBRA_TEST_HERO_CACHE=$cache/live KOBRA_HERO_INTRO=spin
memory_check before-cold-attach
app_case widget-cold cold 32 || true
app_case widget-baseline baseline 28 || true
status=0
guarded 125 tint-worker-white nice -n 19 python hero_tint.py "$KOBRA_HERO_DIR" "$cache/white" ffffff \
    > "$KOBRA_RESULTS/printer-worker-white.log" 2>&1 || status=$?
cat "$KOBRA_RESULTS/printer-worker-white.log"
[ "$status" -ne 76 ] || exit "$status"
if [ "$status" -ne 0 ]; then failed=$status; fi

choice=spin
if [ "${KOBRA_TEST_SAMPLE:-0}" = 1 ]; then choice=reveal; fi
for mode in spin reveal; do
    export KOBRA_HERO_INTRO=$mode
    for path in live cached; do
        export KOBRA_TEST_FINAL_SHOTS=
        limit=32
        if [ "$path" = live ]; then
            KOBRA_TEST_HERO_CACHE=$cache/live
            if [ "$mode" = reveal ]; then
                export KOBRA_TEST_FINAL_SHOTS=1
            fi
        else
            [ "$status" -eq 0 ] || continue
            KOBRA_TEST_HERO_CACHE=$cache/white
        fi
        if app_case "printer-$mode-$path" cache "$limit" && [ "$mode-$path" = spin-cached ] &&
            [ "${KOBRA_TEST_SAMPLE:-0}" = 0 ]; then
            choice=$(python -c 'import json, sys; r = json.load(open(sys.argv[1])); print("spin" if r["intro_fps"] >= 15 else "reveal")' \
                "$KOBRA_RESULTS/printer-spin-cached-metrics.log")
            printf '%s\n' "$choice" > "$KOBRA_RESULTS/intro-choice"
        fi
    done
done
export KOBRA_HERO_INTRO=$choice KOBRA_TEST_FINAL_SHOTS=
if [ "$status" -eq 0 ]; then KOBRA_TEST_HERO_CACHE=$cache/white; fi
app_case widget-tap tap 32 || true
status=0
guarded 125 tint-worker-red nice -n 19 python hero_tint.py "$KOBRA_HERO_DIR" "$cache/red" e53935 \
    > "$KOBRA_RESULTS/printer-worker-red.log" 2>&1 || status=$?
cat "$KOBRA_RESULTS/printer-worker-red.log"
[ "$status" -ne 76 ] || exit "$status"
if [ "$status" -ne 0 ]; then failed=$status; fi
KOBRA_TEST_HERO_CACHE=$cache/red
app_case widget-evidence evidence 55 || true
if [ -s "$KOBRA_RESULTS/fake-posts.log" ]; then cat "$KOBRA_RESULTS/fake-posts.log"; fi
exit "$failed"
