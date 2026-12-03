#!/bin/bash
set -eu
cd "$(dirname "$0")"
ls ../../integ | grep -E 'panel|stage' || :
grep -n -E 'python|nice|env|mjpg|camera|ffmpeg|action=stream|Popen|exec' ../../integ/{panel-l8.py,run-panel-l8.sh,stage-panel-l8.py} | cut -c1-240
sed -n '25,92p' ../../integ/stage-panel-l8.py
sed -n '108,188p;454,486p' ../../integ/panel-l8.py
grep -n -E 'exec nice|export KOBRA|cd "\$U|panel_net.py|2>&1' panel-session.sh run-held.sh panel_app.py
