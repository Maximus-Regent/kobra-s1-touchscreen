#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' <<'SH'
set -e
case "$(cat /tmp/panel.lock/owner 2>/dev/null || true)" in
  *files-fast*) exit 1 ;;
esac
test ! -L /useremain/tmp/files-fast
test ! -L /tmp/files-fast
if test -d /useremain/tmp/files-fast; then
    nice -n 19 rm -r -- /useremain/tmp/files-fast
fi
rm -f /tmp/files-fast/app.pid /tmp/files-fast/app.log /tmp/files-fast/app.log.1
SH
