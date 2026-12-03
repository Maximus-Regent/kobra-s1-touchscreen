#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes kobra 'sh -s' <<'SH'
base=/useremain/rinkhals/.current
echo MDNS_SOCKET_AND_HANDLERS
grep -nE 'socket|[Ss]endto|[Rr]ecvfrom|multicast|5353|local|bind' "$base/home/rinkhals/apps/10-hostname-dns/mdns_responder.py"
echo MISC_APP_COMMANDS
for f in /proc/[0-9]*/comm; do
    read -r name < "$f" || continue
    d=${f%/comm}
    case "$name" in
        mjpg_streamer) echo "camera ${d##*/}"; readlink "$d/fd/1" ;;
        K3SysUi|gklib|gkapi|rinkhals-web|lighttpd|udhcpc|wpa_supplicant)
            echo "${d##*/} $name"
            grep -E '^(State|PPid|VmRSS):' "$d/status" || :
            grep -E '^(Pss|Rss|Private_Clean|Private_Dirty):' "$d/smaps_rollup" || :
        ;;
    esac
done 2>/dev/null
for p in /tmp/rinkhals/mjpg-monitor.pid /tmp/rinkhals/fluidd.pid /tmp/rinkhals/mainsail.pid /tmp/rinkhals/web.pid; do
    printf '%s ' "$p"; cat "$p" 2>/dev/null || :
done
echo LEASE_METADATA
find /run /var/run /tmp -maxdepth 2 \( -iname '*lease*' -o -name '*udhcpc*.pid' \) -print 2>/dev/null || :
SH
