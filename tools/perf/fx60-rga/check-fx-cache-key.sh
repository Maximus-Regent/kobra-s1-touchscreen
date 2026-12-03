#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
start=$PWD
mode=${1:-navigation}
[[ $mode == navigation || $mode == idle ]]
evidence=$(realpath ../../integ/evidence/panel-design-perf-l171-retry)
if [[ $mode == navigation ]]; then
    prefix=$(realpath ../../integ/stack/L17.1-UX1)
    patch_file=$start/PATCH-FX-CACHE-KEY.diff
    sha256sum --check --status PATCH-FX-CACHE-KEY.sha256
else
    prefix=$(realpath ../../integ/stack/L17.1-touch-grab)
    patch_file=$start/results/fx-cache-key-l171.diff
    printf '%s  %s\n' 06f2607601d2220902849260c4c7b6e44e0f3475b24f8199d49e6aacc8bbb10f "$patch_file" |
        sha256sum --check --status
fi
(cd "$prefix/app" && sha256sum --quiet -c ../SHA256SUMS)
patch --batch --fuzz=0 --dry-run -p1 -d "$prefix/app" <"$patch_file"
sha256sum --check --status "$evidence/payload.sha256"
tmp=$(mktemp -d /tmp/fx60-cache-key.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
tar -xf "$evidence/payload.tar" -C "$tmp"
if [[ $mode == navigation ]]; then
    cp -a "$prefix/app" "$tmp/base"
    chmod -R u+rwX "$tmp/base"
    sed -i "s@'/tmp/kobra-ui.log'@os.environ[\"KOBRA_LOG_PATH\"]@" "$tmp/base/main.py"
    sed -i "s@^GCODES = .*@GCODES = os.environ['KOBRA_INTEG_FIXTURE_GCODES']@" "$tmp/base/moon.py"
else
    mv "$tmp/l8-kms" "$tmp/base"
    test -L "$tmp/base/fonts"
    unlink "$tmp/base/fonts"
    ln -s "$prefix/app/fonts" "$tmp/base/fonts"
fi
cp -a "$tmp/base" "$tmp/candidate"
patch --batch --fuzz=0 -p1 -d "$tmp/candidate" <"$patch_file"
cp joint-app.py joint-session.py "$tmp/tools/"
touch "$tmp/compare-pipelines" "$tmp/fade-only"
mkdir -p "$tmp/host-neon/candidate/artifacts" "$tmp/host-neon/base/artifacts"
"${CC:-cc}" -O3 -fPIC -shared "$prefix/app/ui_transition_rows.c" \
    -o "$tmp/host-neon/candidate/artifacts/ui_transition.so"
ln "$tmp/host-neon/candidate/artifacts/ui_transition.so" "$tmp/host-neon/base/artifacts/ui_transition.so"

KOBRA_CAPTURE_DIR="$tmp" KOBRA_INTEG_FIXTURE_GCODES="$tmp/gcodes" python3 -I - "$tmp" <<'PY'
import importlib.util
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path[:0] = [str(root / 'base'), str(root / 'tools')]
from fakemoon_ws import _select
from panel_design_fixture import status
import moon as base

spec = importlib.util.spec_from_file_location('patched_moon', root / 'candidate' / 'moon.py')
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)
for state in ('standby', 'printing'):
    fixture = status({'plain': True, 'status': {'print_stats': {'state': state}}})
    old = base._subscription('home', fixture)
    new = candidate._subscription('home', fixture)
    assert set(new['mmu']) - set(old['mmu']) == {'ttg_map'}
    assert new == candidate._subscription('files', fixture) == base._subscription('files', fixture)
    for view in base.VIEW_FIELDS.keys() - {'home'}:
        assert base._subscription(view, fixture) == candidate._subscription(view, fixture), view
    previous, current = (_select(fixture, objects) for objects in (old, new))
    wire = lambda status: len(json.dumps(status, separators=(',', ':')).encode())
    heap = sys.getsizeof(current['mmu']) - sys.getsizeof(previous['mmu']) + sys.getsizeof(current['mmu']['ttg_map'])
    print(f'{state} Home status adds {wire(current) - wire(previous)} wire bytes and '
          f'{heap} shallow CPython bytes. Files status is unchanged.')
PY

run() {
    local arm=$1
    shift
    local log=$tmp/$arm-run.log
    KOBRA_CAPTURE_DIR="$tmp" KOBRA_INTEG_FIXTURE_GCODES="$tmp/gcodes" KOBRA_LOG_PATH="$tmp/$arm-boot.log" \
        KOBRA_APP_PID_PATH="$tmp/$arm-boot.pid" KOBRA_ADAPTIVE_RAM=0 KOBRA_PRINTMODE=1 KOBRA_DIM_AFTER=3600 \
        FX60_HOST_VALIDATE_NAV=1 FX60_PIN_RAIL_SUBSCRIPTION=0 FX60_HOST_INJECT_FADE_MISS=0 \
        env "$@" "${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}" -I "$start/check-joint-boot.py" \
        "$tmp" "$HOME/design-host/pylv" "$start/../../design/assets/src-fonts/MaterialIcons-Regular.ttf" \
        "$arm" fade "$start/../instant-nav/build/host" >"$log" 2>&1 || {
            tail -35 "$log" >&2
            return 1
        }
    grep -E '^candidate:|^40 committed|^Fresh |^\{"event": "(cache-key-idle|fade-samples|rail-cut-confirmed)"' "$log"
}

if [[ $mode == navigation ]]; then
    run candidate FX60_HOST_FADE_TRIALS=40 FX60_HOST_FRESHNESS=1
else
    for lean in 0 1; do
        for arm in base candidate candidate base; do
            run "$arm" FX60_HOST_IDLE_SECONDS=25 FX60_HOST_IDLE_LEAN="$lean"
        done
    done
fi
