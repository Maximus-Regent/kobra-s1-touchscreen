#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra 'set -e
    cd /useremain/tmp/fx60-rga
    if grep -q "^fx60-rga " /tmp/panel.lock/owner 2>/dev/null; then exit 75; fi
    printf "#!/bin/sh\nexit 75\n" > panel-session.hold
    mv panel-session.hold panel-session.sh
    echo "Queued RGA session held before panel acquisition"'
