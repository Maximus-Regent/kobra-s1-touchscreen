#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra 'for path in /tmp/panel.lock/owner /tmp/panel.next; do if test -f "$path"; then echo "$path"; cat "$path"; fi; done; grep MemAvailable /proc/meminfo; ps | awk '\''/[K]3SysUi|[p]ython main[.]py/ {print}'\''; wget -qO- "http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state"'
