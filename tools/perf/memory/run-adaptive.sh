#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
track=$PWD
app=$(realpath "${1:?App prefix with adaptive budget}")
archive=$(realpath "${2:?Printmode archive with host tools}")
run=$(mktemp -d /tmp/kobra-adaptive.XXXXXX)
echo "Fixture: $run"
tar -xf "$archive" -C "$run" ./tools ./check_printmode.py
address=127.0.0.$((95 + $$ % 40))
sed -i "s/127\.0\.0\.23/$address/" "$run/check_printmode.py"
cp check-adaptive.py "$run/"
mkdir -p "$run/app" "$run/tools/artifacts"
cp "$app"/*.py "$run/app/"
for asset in assets fonts hero boot-assets stopped.bmp startup.raw; do
    ln -s "$app/$asset" "$run/app/$asset"
done
cc -O3 -fPIC -shared "$app/ui_transition_rows.c" -o "$run/tools/artifacts/ui_transition.so"
icons=$(realpath ../../design/assets/src-fonts/MaterialIcons-Regular.ttf)
export KOBRA_FAKE_REAL=http://127.0.0.1:1 KOBRA_FAKE_CONFIG=$run/fixture.json
export KOBRA_MOONRAKER=http://$address:7199 KOBRA_LVGL_STOCK=1 KOBRA_PRINTMODE=1
export KOBRA_HERO_TINT_WORKER=0 KOBRA_CACHE=$run/cache KOBRA_APP_LOG_PATH=$run/app.log
export KOBRA_LOG_PATH=$run/app.log PRINT_LIVE_HOST_ICONS=$icons MALLOC_ARENA_MAX=1
printf '%s\n' '{"status":{"print_stats":{"state":"standby"},"idle_timeout":{"state":"Idle"},"extruder":{"target":0},"heater_bed":{"target":0},"mmu":{"action":"Idle"}}}' > "$KOBRA_FAKE_CONFIG"
python=/home/z/venv-design/bin/python
"$python" -B "$run/check_printmode.py" serve &
proxy=$!
trap 'kill "$proxy" 2>/dev/null || true; wait "$proxy" 2>/dev/null || true' EXIT
for ((attempt=0; attempt<80; attempt++)); do
    kill -0 "$proxy"
    if curl -fsS "$KOBRA_MOONRAKER/moonclient-ready" >/dev/null 2>&1; then break; fi
    sleep .05
done
"$python" -B "$run/check-adaptive.py"
