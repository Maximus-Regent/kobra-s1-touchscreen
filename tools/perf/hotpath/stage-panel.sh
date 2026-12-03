#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
mode=${1:-stage}
remote=/useremain/tmp/hotpath
connection=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=10 -o ServerAliveCountMax=2 kobra)
remote_run='set -eu
    head=$(head -1 /tmp/panel.next 2>/dev/null || true)
    case "$head" in hotpath\ *) ;; *) exit 75;; esac
    mem=$(awk '\''/^MemAvailable:/ {print $2}'\'' /proc/meminfo)
    test "$mem" -gt 73728 || { echo "Panel preflight memory: $mem KiB"; exit 75; }
    ps | awk '\''$5 == "./K3SysUi" {found=1} END{exit !found}'\'' || { echo "K3SysUi missing"; exit 75; }
    mkdir /tmp/panel.lock 2>/dev/null || exit 75
    trap '\''rm -rf /tmp/panel.lock'\'' EXIT
    trap '\''exit 1'\'' HUP INT TERM
    printf "hotpath %s\n" "$(date +%s)" >/tmp/panel.lock/owner
    echo "Acquired hotpath panel hold at $(date +%s)"
    mkdir -p /useremain/tmp/hotpath
    cd /useremain/tmp/hotpath
    tar -xf -
    head=$(head -1 /tmp/panel.next 2>/dev/null || true)
    case "$head" in hotpath\ *) sed -i 1d /tmp/panel.next;; *) exit 75;; esac
    trap - EXIT
    trap - HUP INT TERM
    exec sh panel_session.sh'

case "$mode" in
    run) exec "${connection[@]}" "$remote_run" < panel-stage.tar ;;
    wait)
        while :; do
            queue=$("${connection[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next' || true)
            printf '%s %s\n' "$(date -Iseconds)" "$queue"
            if [[ "$queue" == 'hotpath '* && "$queue" != *$'\n'* ]]; then
                status=0
                "${connection[@]}" "$remote_run" < panel-stage.tar || status=$?
                if (( status != 75 )); then
                    exit "$status"
                fi
            fi
            sleep 45
        done
        ;;
    fetch) exec scp 'kobra:/useremain/tmp/hotpath/*-taps.json' 'kobra:/useremain/tmp/hotpath/*-trace.json' 'kobra:/useremain/tmp/hotpath/*-gil.json' . ;;
    stage) ;;
    *) exit 2 ;;
esac

test -f ../../integ/READY
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
for arm in base candidate; do
    mkdir "$stage/$arm"
    tar -C ../../integ/app --exclude=./fonts --exclude=./__pycache__ -cf - . | tar -C "$stage/$arm" -xf -
done
sha256sum "$stage/base/main.py" | cut -d' ' -f1 > panel-base.sha256
python3 apply_candidate.py "$stage/candidate"
python3 apply_hold.py "$stage/candidate"
mkdir "$stage/kms"
cp ../pipeline/{main,moon,fbdev_180,kms_display,kms_restore,queued_pointer,thumb_cache,thumb_pixels}.py "$stage/kms/"
for arm in base candidate kms; do
    sed -i 's|/tmp/kobra-ui-app.pid|/tmp/hotpath/app.pid|g; s|/tmp/kobra-ui.log|/tmp/hotpath/app.log|g' "$stage/$arm/main.py"
    ln -s /useremain/home/rinkhals/apps/90-kobra-ui/fonts "$stage/$arm/fonts"
done
cp panel_session.sh panel_app.py panel_latency.py "$stage/"
arm-linux-gnueabihf-gcc -DHOTPATH_ARM -O2 -shared -fPIC -nostdlib -mcpu=cortex-a7 \
    -mfpu=neon-vfpv4 -mfloat-abi=hard -Wl,--hash-style=both host/gil_probe.c -o "$stage/gil_probe.so"
sed '/^main()$/c\if __name__ == "__main__":\n    main()' ../../review/pipeline/rp.py > "$stage/rp.py"
sed 's|/tmp/pipeline/|/tmp/hotpath/|g' ../pipeline/pipeline_fakemoon.py > "$stage/fakemoon.py"
tar -C "$stage" -cf panel-stage.tar.new .
mv -f panel-stage.tar.new panel-stage.tar
