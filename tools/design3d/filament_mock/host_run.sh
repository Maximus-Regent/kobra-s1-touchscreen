#!/usr/bin/env bash
# Run the shared headless renderer and synthetic Moonraker on an isolated port.
set -euo pipefail
track=$(cd "$(dirname "$0")" && pwd)
design=$track/../../design
app=$track/../proto_fil
work=$(mktemp -d)
proxy=
port=${KOBRA_HOST_FIXTURE_PORT:-17229}
cleanup() {
    if [[ -n $proxy ]]; then kill "$proxy" 2>/dev/null || true; fi
    rm -rf -- "$work"
}
trap cleanup EXIT
mkdir -p "$work/run" "$work/cache" "$work/gcodes"
ln -s "$design/assets/src-fonts" "$work/run/fonts"
ln -s "$app/assets" "$work/run/assets"
ln -s "$app/thumbs.py" "$work/run/thumbs.py"
ln -s /home/z/design-host/pylv "$work/pylv"
export KOBRA_CAPTURE_DIR="$work" KOBRA_CACHE="$work/cache" KOBRA_CAPTURE_ROUND=r4
export PYTHONDONTWRITEBYTECODE=1 KOBRA_CJK_FONT=/home/z/design-host/NotoSansHans-Medium.otf
export KOBRA_MOONRAKER="http://127.0.0.1:$port" KOBRA_LOG_PATH="$work/app.log"
export KOBRA_ACE_DIR="$app/assets/ace"
sed -e "s|H = '/home/z/design-host'|H = '$work'|" \
    -e '/^    shot(capture_round + /s/.*/    pass/' "$design/host/sim.py" > "$work/sim.py"
sed "s/7199/$port/g" "$design/tools/r4_fixture.py" > "$work/r4_fixture.py"
cat >> "$work/r4_fixture.py" <<'PY'

def verify_frame(app, lv, name):
    expected = {'01-owner': 0, '02-bay-3': 2, '07-empty-slot-selected': 3,
                '03-colourful-toolhead': 0, '04-all-empty': 0,
                '05-loading-slot-2': 1, 'check-loading-tap-disabled': 1,
                '06-printing': 1, 'check-printing-tap-disabled': 1}
    if name in expected:
        assert app.view == ('browse', 'filament'), (name, app.view)
        assert app.sel_slot == expected[name], (name, app.sel_slot)
        assert app.filament_ace.image and not app.filament_ace.image.has_flag(lv.OBJ_FLAG.HIDDEN), name
    if name == '05-loading-slot-2':
        from main import accent
        (ROOT / 'reference-parameters.json').write_text(json.dumps({'slot_2_accent': accent(0xF2C200)}) + '\n')
    return ''
PY
export PYTHONPATH="$work"
python3 "$work/r4_fixture.py" proxy &
proxy=$!
sleep .5
kill -0 "$proxy"
python3 "$track/scenarios.py" host > "$work/stimuli.txt"
out=${1:-$track/host}
/home/z/venv-design/bin/python "$work/sim.py" "$work/stimuli.txt" "$out" "$app" 2>&1 | tee "$work/render.log"
if grep -E 'Traceback|ACE composite unavailable|ACE image unavailable' "$work/app.log" "$work/render.log"; then exit 1; fi
cp "$work/reference-parameters.json" "$out/reference-parameters.json"
