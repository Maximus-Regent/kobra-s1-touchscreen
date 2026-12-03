#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes kobra 'flock -x /tmp sh -s' <<'SH'
if [ -f /tmp/panel.lock/owner ]; then
    printf 'owner: '; cat /tmp/panel.lock/owner
fi
if ! grep -q '^stockload ' /tmp/panel.next 2>/dev/null; then
    printf 'stockload %s\n' "$(date +%s)" >> /tmp/panel.next
fi
grep '^stockload ' /tmp/panel.next
SH
