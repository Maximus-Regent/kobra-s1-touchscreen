#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
variant=${1:-baseline}
case "$variant" in
    baseline) source=../baseline; candidate=main.py ;;
    render) source=../render; candidate=render_main.py ;;
    *) exit 2 ;;
esac
mkdir -p build/staging/{tools,base,candidate}
for case in base candidate; do
    entry=$source/main.py
    if [ "$case" = candidate ]; then entry=$candidate; fi
    sed -e 's#/tmp/kobra-ui-app.pid#/tmp/fx60-neon/app.pid#g' \
        -e 's#/tmp/kobra-ui.log#/tmp/fx60-neon/app.log#g' "$entry" > "build/staging/$case/main.py"
    cp "$source/moon.py" fx60.py fx_event_loop.py fbdev_180.py kms_display.py panel_app.py "build/staging/$case/"
    cp -a ../lvglbuild/artifacts/tuned/lvgl "build/staging/$case/"
done
cp build/libfx60.so build/staging/candidate/
cp ../bench/{panel_state.py,panel_queue.py,fakemoon.py} exercise.py panel_host.py panel-session.sh build/staging/tools/
ssh -T kobra 'mkdir -p /useremain/tmp/fx60-neon/app /tmp/fx60-neon'
scp -qr build/staging/{tools,base,candidate} kobra:/useremain/tmp/fx60-neon/app/
