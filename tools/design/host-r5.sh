#!/usr/bin/env bash
set -euo pipefail
D=/home/z/kobra/scratch/design
H=/home/z/design-host
group=${1:-host}
round=${KOBRA_CAPTURE_ROUND:-r5}
app=$D/app
if [[ $round == r51 ]]; then app=$D/r5.1/app; fi
mkdir -p "$H/run" "$H/r5"
ln -sfn "$D/assets/src-fonts" "$H/run/fonts"
ln -sfn "$D/app/assets" "$H/run/assets"
ln -sfn "$D/app/thumbs.py" "$H/run/thumbs.py"
export KOBRA_CAPTURE_DIR="$H/r5" KOBRA_CACHE="$H/r5/cache" KOBRA_CAPTURE_ROUND="$round"
export KOBRA_CAPTURE_FIXTURE=r4 KOBRA_R4_HOST=1 KOBRA_DIM_AFTER=180
export KOBRA_CJK_FONT="$H/NotoSansHans-Medium.otf"
export KOBRA_MOONRAKER=http://127.0.0.1:7199
test -s "$KOBRA_CJK_FONT"
KOBRA_CAPTURE_ROUND=r5 bash "$D/tools/prepare-r4.sh"
printf '%s\n' '{"status":{"webhooks":{"state":"startup"}}}' > "$KOBRA_CAPTURE_DIR/capture.json"
spec=$(mktemp)
python3 "$D/tools/${round}_scenarios.py" "$group" > "$spec"
python3 "$D/tools/r4_fixture.py" proxy &
proxy=$!
trap 'kill "$proxy" 2>/dev/null || true; wait "$proxy" 2>/dev/null || true; rm -f "$spec"' EXIT
sleep .4
kill -0 "$proxy"
"/home/z/venv-design/bin/python" "$D/host/sim.py" "$spec" "$D/after-host" "$app" 2>&1 |
    tee "$D/evidence/$round-host-$group.log"
