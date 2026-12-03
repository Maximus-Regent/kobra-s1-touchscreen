#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
(( $# >= 2 ))
session=$1
shift
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]]
for variant in "$@"; do
    [[ $variant =~ ^[a-zA-Z0-9_-]+$ ]]
done
mkdir -p "results/$session"
last_release_file=results/last-panel-release
if [[ -f $last_release_file ]]; then
    remaining=$((180 + $(cat "$last_release_file") - $(date +%s)))
    while ((remaining > 0)); do
        printf 'Pipeline panel cooldown has %d seconds remaining\n' "$remaining"
        sleep "$((remaining < 30 ? remaining : 30))"
        remaining=$((180 + $(cat "$last_release_file") - $(date +%s)))
    done
fi
inputs=(main.py moon.py panel_bench.py pipeline_fakemoon.py fb_experiment.py run_panel.sh probe-vsync.py bench_memory.py fbdev_180.py kms_display.py)
for optional in fb_probe fb_rotate.so turntable.py turntable_bench.py thumb_cache.py png_neighborhood.py drm_flip.py thumb_pixels.py; do
    [[ ! -f $optional ]] || inputs+=("$optional")
done
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'mkdir -p /tmp/pipeline'
tar -cf - "${inputs[@]}" | ssh kobra 'tar -xf - -C /tmp/pipeline'
ssh kobra 'cat > /tmp/pipeline/baseline.py' < ../baseline/main.py
while :; do
    rc=0
    ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=10 kobra \
        "cd /tmp/pipeline && MOON_TRACE=1 sh run_panel.sh $*" \
        | tee -a "results/$session/panel.log" || rc=$?
    if ((rc == 255)) && ! grep -q '^acquired pipeline ' "results/$session/panel.log"; then
        # A peer can close an SSH connection while the queue is busy. Resume
        # only after a read-only check reaches the same running printer.
        if ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
            grep -q "^K3SysUi$" /proc/[0-9]*/comm 2>/dev/null &&
                [ "$(cut -d " " -f 1 /tmp/panel.lock/owner 2>/dev/null || true)" != pipeline ]
        '; then
            rc=75
        fi
    fi
    ((rc == 75)) || break
    sleep 30
done
if grep -q '^acquired pipeline ' "results/$session/panel.log"; then
    date +%s > "$last_release_file"
    for variant in "$@"; do
        ssh -o BatchMode=yes -o ConnectTimeout=8 kobra "test ! -f /tmp/pipeline/$variant.log || cat /tmp/pipeline/$variant.log" \
            > "results/$session/$variant.log" || true
    done
fi
exit "$rc"
