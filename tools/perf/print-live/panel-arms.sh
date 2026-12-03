# Sourced into the staged bench runner after its stop and health checks.
python_cmd=${PRINT_LIVE_PYTHON:-python}
run_arm() {
    arm=$1
    source=$2
    priority=$3
    dynamic=${4:-0}
    run="$job/$arm"
    mkdir "$run" "$run/cache"
    cp "$job/$source/source.sha256" "$run/source.sha256"
    stop_child "$host_pid"
    host_pid=
    printf '{}\n' > "$runtime/fake.json"
    KOBRA_FAKE_LIVE_PRINT=1 KOBRA_FAKE_REAL=http://127.0.0.1:1 \
        KOBRA_FAKE_CONFIG="$runtime/fake.json" KOBRA_FAKE_POST_LOG="$run/fake-posts.log" \
        nice -n 10 "$python_cmd" -I -B "$tools/panel_proxy.py" > "$run/fake.out" 2>&1 &
    host_pid=$!
    "$python_cmd" -I -B "$tools/panel_ready.py" proxy "$host_pid"
    (
        cd "$job/$source"
        unset KOBRA_DEMO KOBRA_TAB KOBRA_DEBUG
        export KOBRA_MOONRAKER=http://127.0.0.1:7199 NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
        export KOBRA_BENCH_RUN="$run" KOBRA_APP_PID_PATH="$runtime/app.pid"
        export KOBRA_DIM_AFTER=1800 KOBRA_LVGL_STOCK=1 TZ='EST5EDT,M3.2.0,M11.1.0'
        if [ "$trial" = nice ]; then
            export KOBRA_DYNAMIC_NICE="$dynamic" UI_NICE=10 KOBRA_FBCON_STATE="$runtime/fbcon"
            exec nice -n "$priority" "$python_cmd" -I -B "$tools/nice_panel_app.py"
        fi
        exec nice -n "$priority" "$python_cmd" -I -B "$tools/panel_app.py"
    ) > "$run/app.out" 2>&1 </dev/null &
    app_pid=$!
    "$python_cmd" -I -B "$tools/panel_ready.py" app "$app_pid" "$run/app.ready" "$runtime/app.pid"
    klipper=${PRINT_LIVE_GKLIPPER_PID:-$(ps | awk '/[.]\/gklib / {print $1; exit}')}
    [ -n "$klipper" ]
    printf '%s\n' "$app_pid" > "$job/app.pid"
    "$python_cmd" -I -B "$tools/panel_sample.py" "$app_pid" "$klipper" "$run" > "$run/sampler.log" 2>&1
    finish_app
    state stopped "$stock_pid"
    [ ! -s "$run/fake-posts.log" ]
    if grep -nE 'Traceback|Exception ignored from cffi callback|BENCH GUARD:' "$run/app.out" "$run/app.log" "$run/fake.out"; then
        exit 1
    fi
}

if [ "${PRINT_LIVE_HOST_CHECK:-0}" = 1 ]; then
    export PANEL_SAMPLE_SECONDS=4
    run_arm static-1 app 10 0
    run_arm dynamic-1 app 10 1
elif [ "$trial" = nice ]; then
    export PANEL_SAMPLE_SECONDS=70
    run_arm static-1 app 10 0
    run_arm dynamic-1 app 10 1
    run_arm static-2 app 10 0
    run_arm dynamic-2 app 10 1
else
    run_arm ten-1 app 10
    run_arm zero-1 app 0
    run_arm ten-2 app 10
    run_arm zero-2 app 0
fi
echo 'Print-live scheduling ABAB complete'
