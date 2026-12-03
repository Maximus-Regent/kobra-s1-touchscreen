#!/usr/bin/env bash
set -euo pipefail
D=/home/z/kobra/scratch/design
H=/home/z/design-host
mkdir -p "$H/run"
ln -sfn "$D/assets/src-fonts" "$H/run/fonts"
ln -sfn "$D/app/assets" "$H/run/assets"
ln -sfn "$D/app/thumbs.py" "$H/run/thumbs.py"
export KOBRA_CAPTURE_DIR="$H/r4" KOBRA_CACHE="$H/r4/cache" KOBRA_R4_HOST=1
export KOBRA_CAPTURE_ROUND=r4 KOBRA_DIM_AFTER=180
export KOBRA_CJK_FONT="$H/NotoSansHans-Medium.otf"
if [[ ! -s "$KOBRA_CJK_FONT" ]]; then
    scp -q kobra:/ac_lib/lib/qt/fonts/NotoSansHans-Medium.otf "$KOBRA_CJK_FONT"
fi
export KOBRA_MOONRAKER=http://127.0.0.1:7199
printf '%s\n' '{"status":{"webhooks":{"state":"startup"}}}' > "$KOBRA_CAPTURE_DIR/capture.json"
python3 "$D/tools/r4_fixture.py" proxy &
proxy=$!
trap 'kill "$proxy" 2>/dev/null || true' EXIT
sleep 0.4
kill -0 "$proxy"
spec=$(mktemp)
trap 'kill "$proxy" 2>/dev/null || true; rm -f "$spec"' EXIT
python3 "$D/tools/r4_scenarios.py" "$1" > "$spec"
/home/z/venv-design/bin/python "$D/host/sim.py" "$spec" "$D/after-host" "$D/app"
