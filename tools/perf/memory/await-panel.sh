#!/usr/bin/env bash
# Poll using the lead's shell-only budget. The runner acquires the lock before upload.
set -euo pipefail
cd -- "$(dirname -- "$0")"
retries=0
while :; do
    status=$(ssh -o BatchMode=yes -o ConnectTimeout=6 kobra \
        'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next' 2>/dev/null) || status=
    if [[ $status =~ ^memory[[:space:]][0-9]+$ ]]; then
        rc=0
        bash run-panel.sh run || rc=$?
        if (( rc != 75 )) || grep -q '^Acquired memory panel' results/panel/session.log; then
            exit "$rc"
        fi
        if grep -q 'K3SysUi' results/panel/session.log; then
            exit 1
        fi
        retries=$((retries + 1))
        if (( retries >= 3 )); then
            echo 'Panel admission failed three times while at the head. Notify the lead.'
            exit 1
        fi
    fi
    sleep 45
done
