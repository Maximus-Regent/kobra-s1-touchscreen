#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply the queued session name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
stage=.build/stage
test -f "$stage/scene-a.raw"
bash build.sh
cp fx_transition.py fx_scanout.py fx_worker.py demo.py panel-session.sh trial_input.py moon.py kms_display.py fbdev_180.py thumb_cache.py "$stage/"
cp artifacts/fx_{rga,snapshot}.so "$stage/"
sed -e 's|/tmp/kobra-ui-app.pid|/tmp/fx60-rga/app.pid|g' -e 's|/tmp/kobra-ui.log|/tmp/fx60-rga/app.log|g' \
    -e 's|self.keep_stock_paused()$|pass  # The panel guard checks the stock process.|' \
    main.py > "$stage/main.py"
tar -cf - -C "$stage" --exclude=./panel-session.sh . | ssh -o BatchMode=yes -o ConnectTimeout=7 kobra 'set -e
    if test -f /tmp/panel.lock/owner && grep -q "^fx60-rga " /tmp/panel.lock/owner; then exit 75; fi
    cd /useremain/tmp/fx60-rga
    if ! grep -qx "exit 75" panel-session.sh; then test "$(awk "NR == 1 {print \$1}" /tmp/panel.next)" != fx60-rga; fi
    tar -xf -'
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra 'set -e; cd /useremain/tmp/fx60-rga
    cat >panel-session.next; sh -n panel-session.next; mv panel-session.next panel-session.sh' < "$stage/panel-session.sh"
sha256sum "$stage"/* > "results/$name/staged.sha256"
