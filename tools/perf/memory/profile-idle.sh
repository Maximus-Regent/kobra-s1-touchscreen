#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
track=$PWD
arm=${1:?on/off/on-no-preview}
address=${2:?unoccupied loopback address}
integ=$(realpath ../../integ)
sealed=$integ/evidence/panel-design-perf-l171-retry/stage.8jeg9r
prefix=$(realpath "${PROFILE_IDLE_PREFIX:-$integ/stack/L17.1-touch-grab/app}")
root=$(mktemp -d /tmp/kobra-idle.XXXXXX)
mkdir "$root/app" "$root/run"
cp "$prefix"/*.py "$root/app/"
for asset in assets hero boot-assets; do ln -s "$prefix/$asset" "$root/app/$asset"; done
ln -s /home/z/design-host/run/fonts "$root/app/fonts"
ln -s "$sealed/gcodes" "$root/run/gcodes"
ln -s "$track/../instant-nav/build/host/fx_snapshot.so" "$root/app/fx_snapshot.so"
mkfifo "$root/run/input.fifo"
printf '%s\n' '{"plain": true}' > "$root/run/capture.json"
export KOBRA_CAPTURE_DIR=$root/run KOBRA_LOG_PATH=$root/run/app.log KOBRA_APP_LOG_PATH=$root/run/app.log
export KOBRA_DRY_APP_ASSETS=$root/app KOBRA_DRY_ICONS=$root/app/assets/lucide-sub.ttf
export KOBRA_CJK_FONT=/home/z/design-host/NotoSansHans-Medium.otf KOBRA_INTEG_FIXTURE_GCODES=$root/run/gcodes
export KOBRA_MOONRAKER=http://$address:7199 KOBRA_TIMED_PANEL=1 KOBRA_DIM_AFTER=900 KOBRA_LVGL_STOCK=1
export KOBRA_CACHE=$root/run/cache KOBRA_HERO_TINT_WORKER=0 PANEL_DRY_AVAILABLE_KIB=90000
export KOBRA_ADAPTIVE_RAM=1
if [[ $arm == off ]]; then export KOBRA_ADAPTIVE_RAM=0; fi
python=/home/z/venv-design/bin/python
PYTHONPATH="$sealed/tools" "$python" -B - "$address" <<'PY' &
import sys
from http.server import ThreadingHTTPServer
from panel_design_fixture import Handler
ThreadingHTTPServer((sys.argv[1], 7199), Handler).serve_forever()
PY
proxy=$!
trap 'kill "$proxy" 2>/dev/null || true; wait "$proxy" 2>/dev/null || true' EXIT
for ((i=0; i<40; i++)); do
    kill -0 "$proxy"
    if curl -fsS "$KOBRA_MOONRAKER/bench-ready" >/dev/null 2>&1; then break; fi
    sleep .1
done
cd "$root/app"
"$python" -B "$track/profile-idle-app.py" "$integ/panel-l8-dry-app.py" "$sealed/tools" "$arm"
