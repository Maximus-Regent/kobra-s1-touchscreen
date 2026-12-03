#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
ssh_panel=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=10 kobra)
remote=/useremain/tmp/pipeline

queue_status() {
    "${ssh_panel[@]}" "join=${1:-0}" '
        if [ "$join" = 2 ]; then
            [ ! -f /tmp/panel.next ] || sed -i "/^pipeline /d" /tmp/panel.next
            if [ -s /tmp/panel.next ]; then
                sed -i "1i pipeline $(date +%s)" /tmp/panel.next
            else
                printf "pipeline %s\n" "$(date +%s)" > /tmp/panel.next
            fi
        elif [ "$join" = 1 ] && ! grep -q "^pipeline " /tmp/panel.next 2>/dev/null; then
            printf "pipeline %s\n" "$(date +%s)" >> /tmp/panel.next
        fi
        if [ -d /tmp/panel.lock ]; then printf "held "; else printf "free "; fi
        if [ -f /tmp/panel.next ]; then
            awk '"'"'NR==1{head=$1} $1=="pipeline"{queued=1} END{print head, queued+0}'"'"' /tmp/panel.next
        else
            printf "none 0\n"
        fi
    '
}

case ${1:-} in
    status)
        queue_status
        exit
        ;;
    dry-run)
        "${ssh_panel[@]}" '
            set -e
            sh -n -s
            printf "BusyBox parsed the remote session\n"
            timeout -t 2 sh -c :
            for command in awk sed tar grep ps seq wget ln readlink tr md5sum mv nice python; do
                command -v "$command" >/dev/null || { printf "Missing applet: %s\n" "$command"; exit 1; }
            done
            printf "BusyBox shell syntax and applets OK\n"
        ' < fix_panel_session.sh
        exit
        ;;
    clean)
        "${ssh_panel[@]}" '
            set -eu
            if grep -q "^pipeline " /tmp/panel.lock/owner /tmp/panel.next 2>/dev/null; then
                exit 75
            fi
            [ ! -L /tmp/pipeline ] && [ ! -L /useremain/tmp/pipeline ]
            rm -f /tmp/pipeline/app.log /tmp/pipeline/app.log.1 /tmp/pipeline/fbcon \
                /tmp/pipeline/proxy.log /tmp/pipeline/proxy-start.log /tmp/pipeline/print-state \
                /tmp/pipeline/holder.log /tmp/pipeline/stall-start /tmp/pipeline/count \
                /tmp/pipeline/dimmed /tmp/pipeline/pace
            exec nice -n 19 rm -rf /useremain/tmp/pipeline/fix-baseline /useremain/tmp/pipeline/fix-candidate \
                /useremain/tmp/pipeline/fix-tools /useremain/tmp/pipeline/fix-results \
                /useremain/tmp/pipeline/fix-recovery-results
        '
        exit
        ;;
    wait|wait-priority|wait-recovery|run) ;;
    *)
        echo "Usage: $0 status|dry-run|clean|wait|wait-priority|wait-recovery|run" >&2
        exit 2
        ;;
esac

# Collect the payload locally. The test shell takes the FIFO lock before it
# extracts anything to the printer.
staging=$(mktemp -d ./fix-stage.XXXXXX)
trap 'rm -rf -- "$staging"' EXIT
mkdir -p "$staging"/{fix-baseline,fix-candidate,fix-tools}
cp ../../../project/app/{main.py,moon.py} "$staging/fix-baseline/"
cp main.py moon.py queued_pointer.py fbdev_180.py kms_display.py kms_restore.py thumb_cache.py \
    "$staging/fix-candidate/"
cp fix_panel_{app,probe}.py bench_memory.py pipeline_fakemoon.py "$staging/fix-tools/"
sed 's/^main()$/if __name__ == "__main__": main()/' ../../review/pipeline/rp.py >"$staging/fix-tools/rp.py"
for variant in fix-baseline fix-candidate; do
    sed -i -e 's@/tmp/kobra-ui-app.pid@/tmp/pipeline/app.pid@g' \
        -e 's@/tmp/kobra-ui.log@/tmp/pipeline/app.log@g' "$staging/$variant/main.py"
done

if [[ $1 == wait* ]]; then
    join=1
    [[ $1 == wait ]] || join=2
    while :; do
        status=$(queue_status "$join")
        join=0
        read -r lock head queued <<<"$status"
        if [[ $lock == free && $head == pipeline ]]; then
            break
        fi
        if [[ $queued != 1 ]]; then
            echo 'pipeline is not in the FIFO' >&2
            exit 75
        fi
        sleep 45
    done
fi

result=results/fix-round
scope=matrix
remote_results=fix-results
if [[ $1 == wait-recovery ]]; then
    scope=recovery
    result+=/recovery
    remote_results=fix-recovery-results
fi
mkdir -p "$result"
rc=0
tar -cf - -C "$staging" fix-baseline fix-candidate fix-tools |
    "${ssh_panel[@]}" "SCOPE=$scope" "$(cat fix_panel_session.sh)" 2>&1 | tee "$result/panel.log" || rc=$?
if grep -q '^Acquired pipeline panel' "$result/panel.log"; then
    "${ssh_panel[@]}" "tar -cf - -C '$remote/$remote_results' ." | tar -xf - -C "$result"
fi
exit "$rc"
