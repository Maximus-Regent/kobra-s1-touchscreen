#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
run=${1:-trial}
[[ $run =~ ^[a-zA-Z0-9_-]+$ ]]
scope=${2:-}
[[ -z $scope || $scope == --app-only ]]
mkdir -p "evidence/$run"
bash stage.sh
lab=/useremain/tmp/fx60-kms
rem=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)

snapshot=$("${rem[@]}" '
    grep -qs "^fx60-kms " /tmp/panel.next || echo "fx60-kms $(date +%s)" >> /tmp/panel.next
    cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next
')
printf 'Queued fx60-kms\n' | tee -a "evidence/$run/runner.log"
while :; do
    if [[ $snapshot =~ ^fx60-kms[[:space:]][0-9]+$ ]]; then
        set +e
        "${rem[@]}" '
            head -1 /tmp/panel.next | grep -q "^fx60-kms " || exit 75
            mkdir /tmp/panel.lock 2>/dev/null || exit 75
            if ! head -1 /tmp/panel.next | grep -q "^fx60-kms "; then
                rmdir /tmp/panel.lock
                exit 75
            fi
            echo "fx60-kms $(date +%s)" > /tmp/panel.lock/owner
            sed -i 1d /tmp/panel.next
            if [ ! -s /tmp/panel.next ]; then rm -f /tmp/panel.next; fi
            cat /tmp/panel.lock/owner
        ' 2>&1 | tee -a "evidence/$run/runner.log"
        claim=${PIPESTATUS[0]}
        set -e
        if [[ $claim == 0 ]]; then break; fi
        if [[ $claim != 75 ]]; then exit "$claim"; fi
    fi
    printf 'Waiting for panel (%s)\n' "$(tail -1 <<< "$snapshot")" | tee -a "evidence/$run/runner.log"
    sleep 45
    snapshot=$("${rem[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next 2>/dev/null || :')
    if [[ -z $snapshot ]]; then
        printf 'Panel FIFO missing after reboot or maintenance.\n' >&2
        exit 75
    fi
done

release_unstarted() {
    "${rem[@]}" '
        if grep -qs "^fx60-kms " /tmp/panel.lock/owner; then
            rm -f /tmp/panel.lock/owner
            rmdir /tmp/panel.lock
        fi
    '
}
trap release_unstarted EXIT
"${rem[@]}" "grep -q '^fx60-kms ' /tmp/panel.lock/owner && mkdir -p '$lab' /tmp/fx60-kms && tar -xf - -C '$lab'" < build/panel.tar
trap - EXIT

set +e
"${rem[@]}" "cd '$lab' && python panel_runner.py '$run' $scope" 2>&1 | tee -a "evidence/$run/runner.log"
status=${PIPESTATUS[0]}
set -e
scp -q "kobra:$lab/$run/*" "evidence/$run/" || :
exit "$status"
