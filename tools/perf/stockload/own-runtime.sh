#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' <<'SH'
printf 'Current timestamp '; date +%s
cat /tmp/panel.lock/owner 2>/dev/null || :
grep MemAvailable /proc/meminfo
ls -l /tmp/stockload/app.pid /tmp/stockload/app.out /tmp/stockload/app.log /tmp/stockload/touch.out 2>/dev/null || :
test ! -f /tmp/stockload/touch.out || wc -l /tmp/stockload/touch.out
ps | awk '/[p]ython main.py|[p]ython runner.py|[p]ython touch.py|[k]obra-ui.sh/'
grep -E 'Traceback|RuntimeError|PermissionError|OSError|SyntaxError' /tmp/stockload/app.out /tmp/stockload/app.log 2>/dev/null || :
SH
