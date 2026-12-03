#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
scratch=$track/../..
stage=$(mktemp -d)
proxy=
cleanup() {
    if [[ -n $proxy ]]; then kill "$proxy" 2>/dev/null || :; fi
    rm -r -- "$stage"
}
trap cleanup EXIT
mkdir "$stage/app"
mmu_delta=0
if [[ ${1:-} == --mmu-delta ]]; then
    mmu_delta=1
    shift
    base=${1:-$scratch/integ/sprint-stack/L8-kms-idle/app}
else
    base=${1:-$scratch/integ/stack/L4-files/app}
fi
cp "$base/"*.py "$stage/app/"
if (( mmu_delta )); then
    git -C "$stage/app" apply "$track/PATCH-MMU-DELTA.diff"
    cp "$scratch/design3d/integ3d/home/hero3d.py" "$stage/app/"
else
    cp app/*.py "$stage/app/"
fi
ln -s "$scratch/design/assets/src-fonts" "$stage/app/fonts"
export MOONCLIENT_STAGE=$stage KOBRA_LVGL_STOCK=1
icons=/useremain/rinkhals/.current/opt/rinkhals/ui/assets/MaterialIcons-Regular.ttf
sed -i -e "s|/tmp/kobra-ui.log|$stage/app.log|g" -e "s|$icons|$stage/app/fonts/MaterialIcons-Regular.ttf|" "$stage/app/main.py"
sim="$scratch/design/host/sim.py"
sed "s|M.HERE = H + '/run'|M.HERE = os.environ['MOONCLIENT_STAGE'] + '/app'|" "$sim" > "$stage/sim.py"
python3 -B - "$stage/sim.py" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text()
source = source.replace('app = M.App()',
    'if hasattr(M.App, "create_pointer"):\n'
    '    from types import SimpleNamespace\n'
    '    M.App.create_pointer = lambda self: SimpleNamespace(\n'
    '        indev=fake_evdev(None, None), reports=SimpleNamespace(queue=()))\n'
    'if hasattr(M.App, "create_display_pipeline"):\n'
    '    M.App.create_display_pipeline = lambda self: None\n'
    'app = M.App()')
path.write_text(source.replace('        lv.timer_handler()\n',
    '        lv.timer_handler()\n'
    '        if hasattr(app, "ui_wake") and app.ui_wake.wait(None, None, 0):\n'
    '            app.ui_wake.drain()\n'
    '            app.request_update()\n'))
PY
touch "$stage/scenario"
if (( mmu_delta )); then
    printf '\n' >> "$stage/sim.py"
    cat test-mmu-home.py >> "$stage/sim.py"
    port=7199
    overlay='{"live_print":true,"status":{"print_stats":{"state":"standby"},"mmu":{"filament":"loaded","gate":0}}}'
else
cat >> "$stage/sim.py" <<'PY'

from pathlib import Path

config = Path(os.environ['KOBRA_FAKE_CONFIG'])
def overlay(**changes):
    staged = config.with_suffix('.next')
    staged.write_text(json.dumps(dict(live_print=True, **changes)))
    staged.replace(config)

assert app.view == ('browse', 'home'), app.view
assert 'target' not in app.moon.state['extruder']
app.nav('files')
pump(.65)
assert app.view == ('browse', 'files')
assert app.moon.state['mmu']['gate_color'][0] == '5479e6'
app.nav('controls')
pump(.65)
assert app.moon.state['extruder']['target'] == 221
app.ctl_tab = 'move'
app.render()
pump(.65)
assert app.moon.state['toolhead']['homed_axes'] == 'xyz'
assert 'target' not in app.moon.state['extruder']
overlay()
pump(1)
assert app.view == ('print', 'print'), app.view
assert app.moon.state['print_stats']['info']['total_layer'] == 180
overlay(status={'print_stats': {'state': 'paused', 'message': 'fixture pause'}})
pump(.8)
assert app.pstate() == 'paused'
assert app.pause_reason() == 'fixture pause'
overlay(down=True)
pump(3)
assert app.view == ('offline', 'offline'), app.view
overlay(status={'print_stats': {'state': 'complete'}})
pump(2.5)
assert app.view == ('done', 'done'), app.view
assert app.last_print['result'] == 'complete'
print('Headless LVGL: Home, Files, heat, move, print, pause, offline, reconnect, Done')
PY
    port=19799
    overlay='{"live_print":true,"status":{"print_stats":{"state":"standby"}}}'
fi
export KOBRA_FAKE_PORT=$port KOBRA_MOONRAKER=http://127.0.0.1:$port
export KOBRA_FAKE_CONFIG=$stage/fake.json KOBRA_FAKE_POST_LOG=$stage/fake-posts.log
printf '%s\n' "$overlay" > "$KOBRA_FAKE_CONFIG"
python3 -B "$scratch/fakemoon.py" > "$stage/proxy.log" 2>&1 &
proxy=$!
ready=
for _ in {1..30}; do
    if [[ $(curl -fs --max-time .2 "$KOBRA_MOONRAKER/moonclient-ready" 2>/dev/null || :) == "{\"pid\": $proxy}" ]]; then
        ready=1
        break
    fi
    if ! kill -0 "$proxy" 2>/dev/null; then break; fi
    sleep .1
done
if [[ -z $ready ]]; then
    cat "$stage/proxy.log"
    echo "Host fixture did not start on port $port" >&2
    exit 1
fi
/home/z/venv-design/bin/python -B "$stage/sim.py" "$stage/scenario" "$stage" "$stage/app"
test ! -s "$KOBRA_FAKE_POST_LOG"
if grep -qE 'Traceback|Exception ignored' "$stage/"{app,proxy}.log; then
    cat "$stage/"{app,proxy}.log
    exit 1
fi
