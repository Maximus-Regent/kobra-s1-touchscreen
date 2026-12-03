#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Choose a fresh session name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
variant=${2:-legacy}
[[ $variant == legacy || $variant == prime || $variant == fade-final ]]
out=results/$name
stage=.build/joint-$name
render=../render
mkdir "$out" "$stage" "$stage/tools"
if [[ $variant == fade-final ]]; then
    work=${3:?Provide the rebased stack workspace}
    cp -a "$work/new1" "$stage/base"
    cp -a "$work/new3" "$stage/candidate"
    bash "$stage/base/build-transition.sh"
    touch "$stage/compare-pipelines" "$stage/fade-only"
else
    bash verify-integ.sh "${FX_HOST_PYTHON:-$HOME/venv-design/bin/python}" "$variant" >"$out/verify.log" 2>&1
    bash copy-l8-kms.sh "$stage/base"
    if [[ $variant == prime ]]; then
        patch -s --fuzz=0 -p1 -d "$stage/base" <PATCH-INTEG.diff
        bash "$stage/base/build-transition.sh"
        touch "$stage/compare-pipelines"
    fi
    cp -a "$stage/base" "$stage/candidate"
    if [[ $variant == prime ]]; then
        patch -s --fuzz=0 -p1 -d "$stage/candidate" <PATCH-INTEG-DELTA.diff
    else
        patch -s --fuzz=0 -p1 -d "$stage/candidate" <PATCH-INTEG.diff
    fi
fi
bash "$stage/candidate/build-transition.sh"
for app in base candidate; do
    dir=$stage/$app
    cp ../instant-nav/build/{fx_snapshot,libinstant_fx}.so "$dir/"
    sed -i 's@/tmp/kobra-ui-app.pid@/tmp/fx60-rga/app.pid@g;
        s@'"'/tmp/kobra-ui.log'"'@os.environ["KOBRA_APP_LOG_PATH"]@g' "$dir/main.py"
done
cp joint-session.py joint-app.py ../bench/panel_state.py "$stage/tools/"
cp ../../integ/panel-l8-fixture.py "$stage/tools/panel_l8_fixture.py"
if [[ $variant == fade-final ]]; then
    # These synthetic rows have no preview files. Advertising missing PNGs
    # continually invalidates the retained views through metadata retries.
    sed -i '/referenced_tools=\[0\], filament_colors=/,+1c\                              referenced_tools=[0], filament_colors=["#FF7700"], thumbnails=[])' \
        "$stage/tools/panel_l8_fixture.py"
fi
cp ../../fakemoon_ws.py "../print-live/live_fixture.py" "$stage/base/moonwire.py" "$stage/tools/"
cp "$render"/{exercise,verify-moon}.py "$render"/fixture-harness/{fakemoon,fbprobe,scenarios}.py "$stage/tools/"
sed 's/^main()$/if __name__ == "__main__": main()/' ../../review/pipeline/rp.py > "$stage/tools/rp.py"

python3 -B - "$stage" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
for path in root.rglob('*.py'):
    compile(path.read_bytes(), str(path), 'exec')
for path in root.rglob('*.so'):
    header = path.read_bytes()[:20]
    assert header[:6] == b'\x7fELF\x01\x01' and header[18:20] == b'\x28\x00', path
for arm in ('base', 'candidate'):
    main = (root / arm / 'main.py').read_text()
    assert "os.environ[\"KOBRA_APP_LOG_PATH\"]" in main
    assert "/tmp/kobra-ui-app.pid" not in main
PY
PYTHONPATH="$stage/tools" python3 -B - <<'PY'
import panel_l8_fixture, panel_state
from rp import touch
assert panel_l8_fixture.exercise.STATUS['print_stats']['state'] == 'standby'
PY
sh -n joint-lease.sh
sha256sum PATCH-INTEG.diff ../kms-tune/PATCH-INTEG.diff "$stage/base/instant_nav.py" \
    "$stage/candidate/instant_nav.py" "$stage/candidate/artifacts/ui_transition.so" >"$out/staged.sha256"
if [[ $variant != legacy ]]; then
    sha256sum PATCH-INTEG-DELTA.diff "$stage/base/artifacts/ui_transition.so" >>"$out/staged.sha256"
fi
if [[ $variant == fade-final ]]; then
    sha256sum PATCH-INTEG-FIXES-DELTA.diff "$stage/candidate/kms_display.py" >>"$out/staged.sha256"
fi
# Start Python directly, so supervisor tunables remain off in both arms.
tar --exclude='./base/main.py.orig' --exclude='./candidate/main.py.orig' --exclude='*/startup.raw' \
    --exclude='*/stopped.bmp' -cf ".build/joint-$name.tar" -C "$stage" .
sha256sum ".build/joint-$name.tar" >>"$out/staged.sha256"
printf 'Staged %s\n' "$name"
