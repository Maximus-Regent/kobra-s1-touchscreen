#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
start=$PWD
trial_count=${1:-10}
inject_miss=${2:-1}
evidence=$(realpath ../../integ/evidence/panel-design-perf-l171-retry)
sha256sum --check --status "$evidence/payload.sha256"
tmp=$(mktemp -d /tmp/fx60-l171.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
tar -xf "$evidence/payload.tar" -C "$tmp"
mv "$tmp/l8-kms" "$tmp/candidate"
test -L "$tmp/candidate/fonts"
unlink "$tmp/candidate/fonts"
ln -s "$(realpath ../../integ/stack/L17.1-touch-grab/app/fonts)" "$tmp/candidate/fonts"
cp joint-app.py joint-session.py "$tmp/tools/"
touch "$tmp/compare-pipelines" "$tmp/fade-only"
mkdir -p "$tmp/host-neon/candidate/artifacts"
cmp integ-delta/ui_transition_rows.c .build/through-l13-release/new3/ui_transition_rows.c
"${CC:-cc}" -O3 -fPIC -shared integ-delta/ui_transition_rows.c \
    -o "$tmp/host-neon/candidate/artifacts/ui_transition.so"

python3 -I - "$tmp" <<'PY'
from pathlib import Path
import os
import runpy
import sys
from types import SimpleNamespace

root = Path(sys.argv[1])
os.environ['KOBRA_CAPTURE_DIR'] = str(root)
os.environ['KOBRA_INTEG_FIXTURE_GCODES'] = str(root / 'gcodes')
sys.path[:0] = [str(root / 'candidate'), str(root / 'tools')]
from fakemoon_ws import _select
from panel_design_fixture import status
from moon import _merge_status, _subscription, Moon, VIEW_FIELDS

payload = status({'plain': True})
client = Moon.__new__(Moon)
client.notify = lambda: None
client.state = {}

def publish(view):
    objects = _subscription(view, client.state)
    client._publish_state(_merge_status({'online': True}, _select(payload, objects), objects))
    return client.state

first_home = publish('home')
files = publish('files')
back_home = publish('home')
assert first_home == back_home and first_home is not back_home and files != back_home
assert set(files['mmu']) - set(back_home['mmu']) == {'ttg_map'}
print('Original fixture republishes state on each view switch. The only payload difference is mmu.ttg_map.')
VIEW_FIELDS['home'] = VIEW_FIELDS['files']
state = publish('home')
assert publish('files') is state and publish('home') is state
print('The shared Files subscription preserves published state identity in both directions.')

sample = runpy.run_path(str(root / 'tools' / 'joint-session.py'))['sample_fades']
namespace = sample.__globals__
attempted = []
namespace['run_sample'] = lambda _trace, _touch, tab, _trial, **_kwargs: attempted.append(tab)
gate = SimpleNamespace(event=lambda *_args, **_kwargs: None)
try:
    sample(gate, None, count=2, allow_cache_miss=True, max_attempts=3)
    raise AssertionError('Misses were counted as executed fades')
except RuntimeError as error:
    assert '3 attempts at 0/2' in str(error) and attempted == ['files', 'home', 'files'], attempted

attempted.clear()
clock = iter((0., .25, 1.))
namespace['time'] = SimpleNamespace(monotonic=lambda: next(clock), monotonic_ns=lambda: 0)
try:
    sample(gate, None, count=2, allow_cache_miss=True, timeout=.5)
    raise AssertionError('Fade arm ignored its time budget')
except TimeoutError as error:
    assert 'time budget exhausted' in str(error) and attempted == ['files'], attempted
print('Attempt and overall time limits stop incomplete fade arms without counting misses.')
PY

KOBRA_CAPTURE_DIR="$tmp" KOBRA_INTEG_FIXTURE_GCODES="$tmp/gcodes" KOBRA_LOG_PATH="$tmp/candidate-boot.log" \
    KOBRA_APP_PID_PATH="$tmp/candidate-boot.pid" FX60_HOST_VALIDATE_NAV=1 FX60_HOST_FADE_TRIALS="$trial_count" \
    FX60_PIN_RAIL_SUBSCRIPTION=1 FX60_HOST_INJECT_FADE_MISS="$inject_miss" \
    "${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}" -I "$start/check-joint-boot.py" \
    "$tmp" "$HOME/design-host/pylv" "$start/../../design/assets/src-fonts/MaterialIcons-Regular.ttf" \
    candidate fade "$start/../instant-nav/build/host" >"$tmp/replay.log" 2>&1 || {
        tail -40 "$tmp/replay.log"
        exit 1
    }
grep -E '^candidate:|^[0-9]+ committed fades|^\{"event": "(rail-cache-miss|rail-cut-confirmed|fade-samples)"' \
    "$tmp/replay.log"
