#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'flock -x /tmp sh -s' <<'SH'
[ ! -d /tmp/panel.lock ] || exit 75
case "$(head -1 /tmp/panel.next 2>/dev/null)" in
    stockload\ *) ;;
    *) exit 75 ;;
esac
awk '/^MemAvailable:/ { exit ($2 < 71680) }' /proc/meminfo || exit 75
mkdir /tmp/panel.lock || exit 75
now=$(date +%s)
printf 'stockload %s\n' "$now" > /tmp/panel.lock/owner
sed -i '1d' /tmp/panel.next
[ -s /tmp/panel.next ] || rm -f /tmp/panel.next
printf '%s\n' "$now"
SH
