#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
here=$PWD
mode=${1:?Supply export, live, idle, or unit}
base=$(realpath ../../integ/stack/L17.5)
stage=$(realpath ../../integ/evidence/panel-design-release-l175)
src=$here/.build/render-then-slide/src
patch_file=$here/PATCH-RENDER-THEN-SLIDE.diff
printf '%s  %s\n' e840fe8995704feab7176b030cdefc427a2e1fd9016679bca2248d232c3a8ba2 "$base/SHA256SUMS" |
    sha256sum --check --status
if [[ $mode == export ]]; then
    (cd "$base/app" && sha256sum --check --quiet ../SHA256SUMS)
    : >"$patch_file"
    for file in main.py instant_nav.py ui_transition.py; do
        diff -u --label "a/$file" --label "b/$file" "$base/app/$file" "$src/$file" >>"$patch_file" || [[ $? == 1 ]]
    done
    patch --batch --fuzz=0 --dry-run -d "$base/app" -p1 <"$patch_file"
    sha256sum PATCH-RENDER-THEN-SLIDE.diff | tee PATCH-RENDER-THEN-SLIDE.sha256
    exit
fi
[[ $mode == live || $mode == idle || $mode == unit ]]
sha256sum --check --status PATCH-RENDER-THEN-SLIDE.sha256
sha256sum --check --status "$stage/payload.sha256"
out=$here/results/render-then-slide
mkdir -p "$out"
tmp=$(mktemp -d /tmp/fx60-render-then-slide.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
cp -a "$base/app" "$tmp/base"
chmod -R u+rwX "$tmp/base"
sed -i "s@'/tmp/kobra-ui.log'@os.environ[\"KOBRA_LOG_PATH\"]@" "$tmp/base/main.py"
sed -i "s@^GCODES = .*@GCODES = os.environ['KOBRA_INTEG_FIXTURE_GCODES']@" "$tmp/base/moon.py"
cp -a "$tmp/base" "$tmp/candidate"
patch --batch --fuzz=0 -p1 -d "$tmp/candidate" <"$patch_file"
mkdir -p "$tmp/host-neon/"{base,candidate}/artifacts
"${CC:-cc}" -O3 -shared -fPIC -Wall -Wextra -Werror "$base/app/ui_transition_rows.c" \
    -o "$tmp/host-neon/base/artifacts/ui_transition.so"
ln "$tmp/host-neon/base/artifacts/ui_transition.so" "$tmp/host-neon/candidate/artifacts/ui_transition.so"
host_python=${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}
if [[ $mode == unit ]]; then
    cp "$tmp/host-neon/candidate/artifacts/ui_transition.so" "$tmp/candidate/artifacts/ui_transition.so"
    "$host_python" -I check-integ-transition.py "$tmp/candidate" .build/retest-latency-profile ../kms-tune shipping
    "$host_python" -I ../kms-tune/test_ownership.py "$tmp/candidate" -v
    "$host_python" -I test-rail-repair.py "$tmp/candidate"
    exit
fi
tar -xf "$stage/payload.tar" -C "$tmp"
cp joint-app.py joint-session.py live_rail_host.py "$tmp/tools/"
touch "$tmp/compare-pipelines"
cp "${FX_HOST_CJK_FONT:-/mnt/c/Windows/Fonts/msyh.ttc}" "$tmp/cjk.ttc"

run() {
    local arm=$1 label=$2 effect=$3
    shift 3
    local log=$out/$label.log
    KOBRA_CAPTURE_DIR="$tmp" KOBRA_INTEG_FIXTURE_GCODES="$tmp/gcodes" KOBRA_LOG_PATH="$tmp/$label-ui.log" \
        KOBRA_APP_PID_PATH="$tmp/$label.pid" KOBRA_ADAPTIVE_RAM=1 KOBRA_PRINTMODE=1 KOBRA_DIM_AFTER=3600 \
        KOBRA_CJK_FONT="$tmp/cjk.ttc" \
        FX60_HOST_VALIDATE_NAV=1 FX60_HOST_RAIL_TELEMETRY=1 \
        env "$@" "$host_python" -I "$here/check-joint-boot.py" \
        "$tmp" "$HOME/design-host/pylv" "$here/../../design/assets/src-fonts/MaterialIcons-Regular.ttf" \
        "$arm" "$effect" "$here/../instant-nav/build/host" >"$log" 2>&1 || {
            cp "$tmp/$label-ui.log" "$out/$label-ui.log"
            printf 'Replay failed. See %s\n' "$log" >&2
            return 1
        }
    cp "$tmp/$label-ui.log" "$out/$label-ui.log"
    grep -E '^\{"event": "(live-summary|cache-key-idle|pixel-oracle)"' "$log"
}

if [[ $mode == live ]]; then
    run base baseline slide FX60_HOST_LIVE_RAIL="${2:-5}"
    run candidate patched slide FX60_HOST_LIVE_RAIL="${2:-5}"
else
    for pair in base:idle-base-1 candidate:idle-patch-1 candidate:idle-patch-2 base:idle-base-2; do
        run "${pair%:*}" "${pair#*:}" fade FX60_HOST_IDLE_SECONDS="${2:-30}"
    done
fi
