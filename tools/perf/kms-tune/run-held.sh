#!/bin/bash
# Dispatch an acquired, staged hold. Never enqueue or acquire here.
set -euo pipefail
cd "$(dirname "$0")"
out=$PWD/evidence/${1:?panel evidence directory}
U=/useremain/tmp/kms-tune
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=8 kobra)
"${ssh_cmd[@]}" 'test "$(cut -d" " -f1 /tmp/panel.lock/owner 2>/dev/null)" = kms-tune'
host=$(ssh -G kobra 2>/dev/null | awk '$1=="hostname"{print $2; exit}')
python3 panel_net.py "$host" "$out" &
net_pid=$!
trap 'kill "$net_pid" 2>/dev/null || :; wait "$net_pid" 2>/dev/null || :' EXIT
for i in 1 2 3 4 5 6; do
    [[ ! -f $out/net.ready ]] || break
    sleep 1
done
net_ok=0
[[ ! -f $out/net.ready ]] || net_ok=1
echo "LAN camera and RTT preflight $net_ok"
rc=0
"${ssh_cmd[@]}" "KMS_NETWORK_OK=$net_ok sh '$U/tools/panel-session.sh'" 2>&1 |
    python3 -u -c '
import os, signal, sys, time
for line in sys.stdin:
    print(f"{time.time():.3f}", line.rstrip())
    if line.strip() == "RESTORING":
        try:
            os.kill(int(sys.argv[1]), signal.SIGTERM)
        except ProcessLookupError:
            pass
' "$net_pid" |
    tee "$out/session.log" || rc=$?
if grep -q ' RELEASED$' "$out/session.log"; then
    "${ssh_cmd[@]}" "tar -cf - -C '$U/results' ." | tar -xf - -C "$out"
    "${ssh_cmd[@]}" "rm -rf '$U' /tmp/kms-tune"
fi
exit "$rc"
