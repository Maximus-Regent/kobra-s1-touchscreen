#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
start=$PWD
mode=${1:?Supply unit, replay or cut}
[[ $mode == unit || $mode == replay || $mode == cut ]]
prefix=$(realpath ../../integ/stack/L17.2)
evidence=$(realpath ../../integ/evidence/panel-design-perf-l171-retry)
out=$start/results/home-slide
mkdir -p "$out"
tmp=$(mktemp -d /tmp/fx60-home-slide.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
host_python=${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}
patch_file=$start/PATCH-HOME-SLIDE.diff
sha256sum --check --status PATCH-HOME-SLIDE.sha256
patch --batch --fuzz=0 --dry-run -p1 -d "$prefix/app" <"$patch_file"
mkdir -p "$tmp/native/artifacts"
cp "$prefix/app"/{ui_transition,instant_nav,ui_motion,kms_display,kms_restore,fbdev_180,main}.py "$tmp/native/"
"${CC:-cc}" -O3 -fPIC -shared -Wall -Wextra -Werror "$prefix/app/ui_transition_rows.c" \
    -o "$tmp/native/artifacts/ui_transition.so"

if [[ $mode == unit ]]; then
    (cd "$prefix/app" && sha256sum --check --quiet ../SHA256SUMS)
    patch --batch --fuzz=0 -p1 -d "$tmp/native" <../tabswitch/PATCH-TABSWITCH.diff
    patch --batch --fuzz=0 -p1 -d "$tmp/native" <"$patch_file"
    "$host_python" -I check-integ-transition.py "$tmp/native" .build/retest-latency-profile ../kms-tune shipping
    "$host_python" -I ../kms-tune/test_ownership.py "$tmp/native" -v
    exit
fi

sha256sum --check --status "$evidence/payload.sha256"
tar -xf "$evidence/payload.tar" -C "$tmp"
cp -a "$prefix/app" "$tmp/candidate"
chmod -R u+rwX "$tmp/candidate"
sed -i "s@'/tmp/kobra-ui.log'@os.environ[\"KOBRA_LOG_PATH\"]@" "$tmp/candidate/main.py"
sed -i "s@^GCODES = .*@GCODES = os.environ['KOBRA_INTEG_FIXTURE_GCODES']@" "$tmp/candidate/moon.py"
cp joint-app.py joint-session.py "$tmp/tools/"
touch "$tmp/compare-pipelines" "$tmp/fade-only"
mkdir -p "$tmp/host-neon/candidate"
ln -s "$tmp/native/artifacts" "$tmp/host-neon/candidate/artifacts"

run() {
    local label=$1 effect=$2
    shift 2
    local log=$out/$label.log
    KOBRA_CAPTURE_DIR="$tmp" KOBRA_INTEG_FIXTURE_GCODES="$tmp/gcodes" KOBRA_LOG_PATH="$tmp/candidate-boot.log" \
        KOBRA_APP_PID_PATH="$tmp/candidate-boot.pid" KOBRA_ADAPTIVE_RAM=0 KOBRA_PRINTMODE=1 KOBRA_DIM_AFTER=3600 \
        FX60_HOST_VALIDATE_NAV=1 FX60_PIN_RAIL_SUBSCRIPTION=0 FX60_HOST_INJECT_FADE_MISS=0 \
        env "$@" "$host_python" -I "$start/check-joint-boot.py" \
        "$tmp" "$HOME/design-host/pylv" "$start/../../design/assets/src-fonts/MaterialIcons-Regular.ttf" \
        candidate "$effect" "$start/../instant-nav/build/host" >"$log" 2>&1 || {
            printf 'Replay failed. See %s\n' "$log" >&2
            return 1
        }
    grep -E '^candidate:|^[0-9]+ committed|^Fresh |^Fade preference' "$log"
}

if [[ $mode == cut ]]; then
    patch --batch --fuzz=0 -p1 -d "$tmp/candidate" <"$patch_file"
    run fade-cut fade FX60_HOST_EXPECT_CUT=1
    exit
fi

run slide-base slide FX60_HOST_SLIDE_TRIALS=6
patch --batch --fuzz=0 -p1 -d "$tmp/candidate" <"$patch_file"
run slide-patched slide FX60_HOST_SLIDE_TRIALS=6
python3 -I - "$out" <<'PY'
import json
from pathlib import Path
from statistics import median
import sys

out = Path(sys.argv[1])
summary = {}
for arm, slots in (('base', 22), ('patched', 8)):
    with (out / f'slide-{arm}.log').open() as stream:
        trials = [row for line in stream if line.startswith('{"event": "trial"')
                  for row in (json.loads(line),)]
    assert [row['tab'] for row in trials] == ['files', 'home'] * 3
    for row in trials:
        frames = row['frames']
        assert not row['watchdog'] and [frame['slot'] for frame in frames] == list(range(1, slots + 1)), row
    summary[arm] = {}
    for tab in ('files', 'home'):
        rows = [row for row in trials if row['tab'] == tab]
        spans = [(row['frames'][-1]['timestamp_ns'] - row['frames'][0]['timestamp_ns']) / 1e6 for row in rows]
        summary[arm][tab] = spans
        print(f'{arm}, {tab}: {median(spans):.2f} ms median first-to-last, {slots} frames. All samples {spans}')
assert abs(median(summary['patched']['home']) - median(summary['patched']['files'])) <= 13.12
(out / 'slide-spans.json').write_text(json.dumps(summary, indent=2) + '\n')
PY
run fade-static fade FX60_HOST_FADE_TRIALS=40
run fade-retry fade FX60_HOST_FADE_TRIALS=10 FX60_HOST_INJECT_FADE_MISS=1
run fade-cut fade FX60_HOST_EXPECT_CUT=1
