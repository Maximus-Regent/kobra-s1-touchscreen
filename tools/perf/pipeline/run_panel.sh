#!/bin/sh
# Run on the printer. Upload the harness, app copies and proxy before taking the lock.
set -eu
cd /tmp/pipeline
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
lock_started=$(date +%s)
owner="pipeline $lock_started"
[ "$#" -gt 0 ]
reserved=
if [ -f /tmp/panel.next ]; then
    read -r reserved reserved_at < /tmp/panel.next || true
    if [ -n "$reserved" ] && [ "$reserved" != pipeline ]; then
        echo "Panel reserved for $reserved"
        exit 75
    fi
fi
last_release=$(cat last-release 2>/dev/null || echo 0)
if [ "$((lock_started - last_release))" -lt 180 ]; then
    echo 'Pipeline panel cooldown'
    exit 75
fi
if ! mkdir /tmp/panel.lock 2>/dev/null; then
    cat /tmp/panel.lock/owner 2>/dev/null || echo 'Panel lock ownership is changing'
    exit 75
fi
printf '%s\n' "$owner" > /tmp/panel.lock/owner
echo "acquired $owner"
proxy=
bench=
restore=0
stock_ui_exists() {
    grep -q '^K3SysUi$' /proc/[0-9]*/comm 2>/dev/null
}
deployed_python_pids() {
    for process in /proc/[0-9]*; do
        [ "$(readlink "$process/cwd" 2>/dev/null)" = "$deployed" ] || continue
        if tr '\000' ' ' < "$process/cmdline" 2>/dev/null |
                grep -qE '^(/[^ ]*/)?python([0-9.]*)? main[.]py( |$)'; then
            printf '%s\n' "${process##*/}"
        fi
    done
}
cleanup() {
    rc=$?
    trap - EXIT HUP INT TERM
    if [ -n "$bench" ]; then kill "$bench" 2>/dev/null || true; wait "$bench" 2>/dev/null || true; fi
    if [ -n "$proxy" ]; then kill "$proxy" 2>/dev/null || true; wait "$proxy" 2>/dev/null || true; fi
    if [ "$restore" -eq 1 ]; then
        if ! stock_ui_exists; then
            echo 'K3SysUi is missing. Pipeline lock retained for the lead.' >&2
            exit 1
        fi
        (cd "$deployed" && sh app.sh start) || rc=1
        tries=0
        while [ "$tries" -lt 25 ]; do
            pid=$(cat /tmp/kobra-ui-app.pid 2>/dev/null || true)
            if [ -n "$pid" ] && [ "$(readlink "/proc/$pid/cwd" 2>/dev/null || true)" = "$deployed" ] &&
               tr '\000' ' ' < "/proc/$pid/cmdline" | grep -q 'python main.py'; then
                if [ "$(deployed_python_pids)" != "$pid" ]; then
                    echo 'Expected exactly one deployed python main.py. Pipeline lock retained.' >&2
                    exit 1
                fi
                echo "restored $pid"
                break
            fi
            sleep 1
            tries=$((tries + 1))
        done
        if [ "$tries" -ge 25 ]; then
            echo "deployed app did not restart; pipeline lock retained" >&2
            exit 1
        fi
    fi
    if [ "$(cat /tmp/panel.lock/owner)" = "$owner" ]; then
        date +%s > last-release
        rm -rf /tmp/panel.lock
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
if [ "$reserved" = pipeline ]; then
    sed -i 1d /tmp/panel.next
    [ -s /tmp/panel.next ] || rm -f /tmp/panel.next
fi

# A four-minute slot leaves 30 seconds to stop the test and restore the app.
deadline=$((lock_started + 210))
if ! stock_ui_exists; then
    echo 'K3SysUi is missing. Stopping before any panel or app changes.' >&2
    exit 1
fi
trial_limit() {
    left=$((deadline - $(date +%s)))
    if [ "$left" -le 0 ]; then
        echo 'Pipeline slot reached its restoration deadline' >&2
        return 1
    fi
    if [ "$left" -lt "$1" ]; then printf '%s\n' "$left"; else printf '%s\n' "$1"; fi
}

normal_app_pid() {
    pid=$(cat /tmp/kobra-ui-app.pid 2>/dev/null) || return 1
    [ "$(readlink "/proc/$pid/cwd" 2>/dev/null)" = "$deployed" ] &&
        tr '\000' ' ' < "/proc/$pid/cmdline" | grep -q 'python main.py' || return 1
    printf '%s\n' "$pid"
}

ln -sfn "$deployed/fonts" fonts
sed -i -e 's#/tmp/kobra-ui-app[.]pid#/tmp/pipeline/app.pid#g' \
       -e 's#/tmp/kobra-ui[.]log#/tmp/pipeline/app.log#g' main.py baseline.py
KOBRA_MOONRAKER=http://127.0.0.1:7199
TZ='EST5EDT,M3.2.0,M11.1.0'
export KOBRA_MOONRAKER TZ
export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
rm -f fake.json fake-posts.log
available=$(awk '$1 == "MemAvailable:" { print $2 }' /proc/meminfo)
[ "${available:-0}" -gt 61440 ] || {
    echo "Panel host has insufficient memory headroom: ${available:-unknown} KiB available"
    exit 1
}
python pipeline_fakemoon.py >proxy.log 2>&1 </dev/null &
proxy=$!
sleep 1
kill -0 "$proxy"
tries=0
until deployed_pid=$(normal_app_pid); do
    tries=$((tries + 1))
    [ "$tries" -lt 20 ] || { echo 'Expected the deployed app to be running' >&2; exit 1; }
    sleep 1
done
if [ "$(deployed_python_pids)" != "$deployed_pid" ]; then
    echo 'Expected exactly one deployed python main.py before the test' >&2
    exit 1
fi
python - <<'PY'
import json, urllib.request
from bench_memory import require_headroom

require_headroom()
with urllib.request.urlopen('http://127.0.0.1:7199/printer/objects/query?print_stats=state', timeout=8) as reply:
    state = json.load(reply)['result']['status']['print_stats']['state']
if state not in ('standby', 'complete', 'cancelled', 'error'):
    raise SystemExit(f'Panel test requires an idle printer, got {state!r}')
PY
restore=1
(cd "$deployed" && sh app.sh stop)
sleep 1
if [ -e "/proc/$deployed_pid/cmdline" ] &&
    tr '\000' ' ' < "/proc/$deployed_pid/cmdline" | grep -q 'python main.py'; then
    echo 'Deployed app did not stop' >&2
    restore=0
    exit 1
fi
if normal_app_pid >/dev/null; then
    echo 'Deployed app restarted during stop' >&2
    restore=0
    exit 1
fi
if [ -n "$(deployed_python_pids)" ]; then
    echo 'A deployed python main.py survived app.sh stop' >&2
    restore=0
    exit 1
fi
timeout -t 5 python probe-vsync.py || echo "vsync probe failed or timed out" >&2
failed=0
drm_probe_ok=1
for variant in "$@"; do
    case "$variant" in
        drm-probe|thumb-pixels)
            if [ "$variant" = drm-probe ]; then module=drm_flip.py; else module=thumb_pixels.py; fi
            echo "running $variant"
            limit=$(trial_limit 12)
            timeout -t "$limit" python "$module" >"$variant.log" 2>&1 &
            bench=$!
            if ! wait "$bench"; then
                echo "$variant failed" >&2
                failed=1
                if grep -q 'MemAvailable' "$variant.log"; then
                    cat "$variant.log"
                    exit 1
                fi
                if [ "$variant" = drm-probe ]; then
                    drm_probe_ok=0
                    if ! grep -qE '^DRM rollback verified|^DRM unavailable before changing scanout' "$variant.log"; then
                        cat "$variant.log"
                        exit 1
                    fi
                fi
            fi
            bench=
            cat "$variant.log"
            continue
            ;;
        turntable-extra)
            for run in png-async argb8888-window; do
                echo "turntable $run at 60 Hz, skipping alternate angles"
                limit=$(trial_limit 20)
                timeout -t "$limit" nice -n 10 python turntable_bench.py "$run" --hz 60 --step 2 >"$run-step2.log" 2>&1 &
                bench=$!
                wait "$bench" || echo "turntable $run failed"
                bench=
                cat "$run-step2.log"
            done
            for run in png-async argb8888-window; do
                echo "turntable $run at 60 Hz, all angles"
                limit=$(trial_limit 20)
                timeout -t "$limit" nice -n 10 python turntable_bench.py "$run" --hz 60 >"$run-paced.log" 2>&1 &
                bench=$!
                wait "$bench" || echo "turntable $run at 60 Hz failed"
                bench=
                cat "$run-paced.log"
            done
            cat png-async-step2.log argb8888-window-step2.log png-async-paced.log argb8888-window-paced.log > "$variant.log"
            continue
            ;;
        hero-drm|hero-drm-direct|hero-drm-copy)
            echo "running $variant"
            limit=$(trial_limit 18)
            timeout -t "$limit" nice -n 10 python turntable_bench.py argb8888-window \
                --hz 60 --flush "${variant#hero-}" >"$variant.log" 2>&1 &
            bench=$!
            wait "$bench" || failed=1
            bench=
            cat "$variant.log"
            if grep -q 'MemAvailable' "$variant.log"; then exit 1; fi
            continue
            ;;
        turntable)
            for method in png-cold png-cache png-preload argb8888-window rgb888-window rgb565-window; do
                echo "turntable $method"
                limit=$(trial_limit 20)
                timeout -t "$limit" nice -n 10 python turntable_bench.py "$method"  >"$method.log" 2>&1 &
                bench=$!
                wait "$bench" || echo "turntable $method failed"
                bench=
                cat "$method.log"
            done
            echo 'turntable argb8888-window at 60 Hz'
            limit=$(trial_limit 20)
            timeout -t "$limit" nice -n 10 python turntable_bench.py argb8888-window --hz 60 --flush neon >turntable-60.log 2>&1 &
            bench=$!
            wait "$bench" || echo '60 Hz turntable run failed'
            bench=
            cat turntable-60.log
            continue
            ;;
    esac
    REFR= INPUT= IMAGE_CACHE= GLYPHS= DEADLINE= DRAW_ROWS= DRAW_COUNT= GIL= MODE= FLUSH= FONT_MAP= UI_PRIORITY= DISPLAY_THUMBS= BOOT_CHECK= QUICK=
    KMS_REQUIRED= KMS_TRANSFER= FBDEV_ONLY= SNAPSHOT= KOBRA_TAB=home
    configuration=$variant
    case "$variant" in quick-*) QUICK=1; configuration=${variant#quick-} ;; esac
    case "$configuration" in *-r[1-9]) configuration=${configuration%-r?} ;; esac
    priority=10
    module=baseline.py
    case "$configuration" in
        baseline) ;;
        deadline) DEADLINE=1 ;;
        timing) DEADLINE=1 REFR=16 INPUT=16 ;;
        timing-input8) DEADLINE=1 REFR=16 INPUT=8 ;;
        image) DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152 ;;
        image16) DEADLINE=1 REFR=16 INPUT=16 IMAGE_CACHE=2097152 ;;
        fontmap) DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152 FONT_MAP=1 ;;
        glyph|glyph64|glyph1024)
            DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152
            GLYPHS=${configuration#glyph}
            GLYPHS=${GLYPHS:-256}
            ;;
        display-thumbs) DEADLINE=1 REFR=16 INPUT=8 DISPLAY_THUMBS=1 ;;
        strip32|strip128|strip480|double60)
            DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152 QUICK=1
            case "$configuration" in
                strip*) DRAW_ROWS=${configuration#strip} ;;
                double60) DRAW_ROWS=60 DRAW_COUNT=2 ;;
            esac
            ;;
        lv-copy|neon-partial|neon-direct|neon-full|neon-vsync|neon-drm)
            DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152 DRAW_ROWS=480
            case "$configuration" in
                lv-copy) FLUSH=lv ;;
                neon-vsync) FLUSH=neon-vsync ;;
                neon-drm) FLUSH=drm ;;
                neon-*) FLUSH=neon MODE=${configuration#neon-} ;;
            esac
            case "$configuration" in neon-direct|neon-full) QUICK=1 ;; esac
            ;;
        gil) DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152 GIL=.001 ;;
        ui-nice0) DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152 UI_PRIORITY=0 ;;
        nice0) DEADLINE=1 REFR=16 INPUT=8 IMAGE_CACHE=2097152 priority=0 ;;
        candidate) module=main.py ;;
        candidate-drm) module=main.py KMS_REQUIRED=1 ;;
        atomic-direct) module=main.py KMS_REQUIRED=1 KMS_TRANSFER=direct ;;
        atomic-copy) module=main.py KMS_REQUIRED=1 KMS_TRANSFER=copy ;;
        candidate-fbdev) module=main.py FBDEV_ONLY=1 ;;
        candidate-nice0) module=main.py priority=0 ;;
        boot-check) module=main.py BOOT_CHECK=1 ;;
        boot-drm) module=main.py BOOT_CHECK=1 KMS_REQUIRED=1 ;;
        boot-direct) module=main.py BOOT_CHECK=1 KMS_REQUIRED=1 KMS_TRANSFER=direct ;;
        thumb-shot) module=main.py KMS_REQUIRED=1 SNAPSHOT=files.fb KOBRA_TAB=files QUICK=1 ;;
        *) echo "Unknown variant $variant"; exit 2 ;;
    esac
    if [ "$FLUSH" = drm ] && [ "$drm_probe_ok" -eq 0 ]; then
        echo "Skipping $variant after DRM probe failure"
        continue
    fi
    echo "running $variant"
    case "$QUICK:$BOOT_CHECK" in
        1:*|*:1) limit=$(trial_limit 18) ;;
        *) limit=$(trial_limit 72) ;;
    esac
    REFR=$REFR INPUT=$INPUT IMAGE_CACHE=$IMAGE_CACHE GLYPHS=$GLYPHS DEADLINE=$DEADLINE \
        DRAW_ROWS=$DRAW_ROWS DRAW_COUNT=$DRAW_COUNT GIL=$GIL MODE=$MODE FLUSH=$FLUSH FONT_MAP=$FONT_MAP UI_PRIORITY=$UI_PRIORITY DISPLAY_THUMBS=$DISPLAY_THUMBS BOOT_CHECK=$BOOT_CHECK QUICK=$QUICK \
        KMS_REQUIRED=$KMS_REQUIRED KMS_TRANSFER=$KMS_TRANSFER FBDEV_ONLY=$FBDEV_ONLY SNAPSHOT=$SNAPSHOT KOBRA_TAB=$KOBRA_TAB \
        timeout -t "$limit" nice -n "$priority" python panel_bench.py "$module" >"$variant.log" 2>&1 &
    bench=$!
    if wait "$bench"; then
        bench=
        cat "$variant.log"
    else
        bench=
        cat "$variant.log"
        failed=1
        if grep -qE 'MemAvailable|Device or resource busy|exclusive access' "$variant.log"; then
            exit 1
        fi
        if [ "$FLUSH" = drm ] && ! grep -q '^DRM rollback verified' "$variant.log"; then
            exit 1
        fi
    fi
done
if [ -s fake-posts.log ]; then
    echo 'Benchmark sent a command that the fake proxy swallowed' >&2
    exit 1
fi
exit "$failed"
