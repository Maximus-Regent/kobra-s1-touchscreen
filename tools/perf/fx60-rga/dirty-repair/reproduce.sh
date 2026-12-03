#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
here=$PWD
track=$(realpath ..)
perf=$(realpath ../..)
integ=$(realpath ../../../integ)
base=$integ/stack/L17.6
host_python=${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}
host_lvgl=${FX_HOST_LVGL:-$HOME/design-host}
results=${FX_REPAIR_RESULTS:-$here/results}
mode=${1:?Use live, candidate, cadence, native-unit, debug, idle, idle-static, fades, unit, arm, ux2, export, export-r2, export-r3, or export-r4}
revision=${FX_REPAIR_REVISION:-r1}
case $revision in
    r1) repair_patch=PATCH-DIRTY-REPAIR ;;
    r2) repair_patch=PATCH-DIRTY-REPAIR-r2 ;;
    r3) repair_patch=PATCH-DIRTY-REPAIR-r3 ;;
    r4) repair_patch=PATCH-DIRTY-REPAIR-r4 ;;
    *) exit 2 ;;
esac
mkdir -p "$results" "$here/.work"

printf '%s  %s\n' b695bc8c4ef8d15e7b1c9655142c714a9aa1c66edab483c3663ecb8700f1d01d "$base/SHA256SUMS" |
    sha256sum --check --status
if [[ $mode == export || $mode == export-r2 || $mode == export-r3 || $mode == export-r4 ]]; then
    (cd "$base/app" && sha256sum --check --quiet ../SHA256SUMS)
    write_diff() {
        local patch_file=$1 file
        shift
        : >"$patch_file"
        for file in "$@"; do
            local before=$base/app/$file label=a/$file
            if [[ ! -f $before ]]; then before=/dev/null; label=/dev/null; fi
            diff -u --label "$label" --label "b/$file" "$before" "$here/.work/candidate/$file" >>"$patch_file" ||
                [[ $? == 1 ]]
        done
        patch --batch --fuzz=0 --dry-run -p1 -d "$base/app" <"$patch_file"
        sha256sum "$patch_file" >"${patch_file%.diff}.sha256"
    }
    if [[ $mode == export-r4 ]]; then
        write_diff PATCH-DIRTY-REPAIR-r4.diff main.py instant_nav.py moon.py snapshot_repair.c build-snapshot-repair.sh \
            fbdev_180.py kms_display.py ui_transition.py ui_transition_rows.c rail_cadence.py
        if [[ -f .work/panel-rail-audit.py ]]; then
            diff -u --label a/panel-rail-audit.py --label b/panel-rail-audit.py \
                "$integ/panel-rail-audit.py" .work/panel-rail-audit.py >PATCH-PANEL-RAIL-AUDIT-r4.diff || [[ $? == 1 ]]
            patch --batch --fuzz=0 --dry-run -p1 -d "$integ" <PATCH-PANEL-RAIL-AUDIT-r4.diff
            sha256sum PATCH-PANEL-RAIL-AUDIT-r4.diff >PATCH-PANEL-RAIL-AUDIT-r4.sha256
        fi
    elif [[ $mode == export-r3 ]]; then
        write_diff PATCH-DIRTY-REPAIR-r3.diff main.py instant_nav.py moon.py snapshot_repair.c build-snapshot-repair.sh
    elif [[ $mode == export-r2 ]]; then
        write_diff PATCH-DIRTY-REPAIR-r2.diff main.py instant_nav.py moon.py snapshot_repair.c build-snapshot-repair.sh
    else
        write_diff PATCH-DIRTY-REPAIR.diff main.py instant_nav.py snapshot_repair.c build-snapshot-repair.sh
    fi
    if [[ $mode == export ]] && ! cmp -s "$base/app/kms_display.py" "$here/.work/candidate/kms_display.py"; then
        write_diff PATCH-IDLE-TELEMETRY.diff kms_display.py
    fi
    exit
fi

# The input replay uses a FIFO, which needs a Linux filesystem under WSL.
stage_root=${FX_REPAIR_TEST_SCRATCH:-$HOME/scratch/fx60-dirty-repair}
mkdir -p "$stage_root"
tmp=$(mktemp -d "$stage_root/run.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
source_app=$base/app
if [[ -n ${FX_FROZEN_LAYER:-} ]]; then
    case $FX_FROZEN_LAYER in L17.8|L17.9|L17.9-REL|L17.10-REL) ;; *) exit 2 ;; esac
    source_app=$integ/stack/$FX_FROZEN_LAYER/app
fi
cp -a "$source_app" "$tmp/candidate"
chmod -R u+rwX "$tmp/candidate"
if [[ -z ${FX_FROZEN_LAYER:-} ]]; then
    sha256sum -c "$repair_patch.sha256"
    patch --batch --fuzz=0 -p1 -d "$tmp/candidate" <"$repair_patch.diff"
    if [[ -f PATCH-IDLE-TELEMETRY.diff ]]; then
        sha256sum -c PATCH-IDLE-TELEMETRY.sha256
        patch --batch --fuzz=0 -p1 -d "$tmp/candidate" <PATCH-IDLE-TELEMETRY.diff
    fi
fi
if [[ ${FX_TAB_R5:-0} == 1 ]]; then
    [[ $FX_FROZEN_LAYER == L17.10-REL ]]
    sha256sum -c PATCH-TAB-LATENCY-r5.sha256
    patch --batch --fuzz=0 -p1 -d "$tmp/candidate" <PATCH-TAB-LATENCY-r5.diff
fi
if [[ $mode == arm ]]; then
    LVGL_CONFIG=${LVGL_CONFIG:-$track/.build} bash "$tmp/candidate/build-snapshot-repair.sh"
    bash "$tmp/candidate/build-transition.sh"
    python3 -I -B - "$tmp/candidate" <<'PY'
from pathlib import Path
import sys
for path in sorted(Path(sys.argv[1]).glob('*.py')):
    compile(path.read_bytes(), path.name, 'exec')
    print('Syntax OK', path.name)
PY
    lvwork=${LVGL_WORK:-$HOME/lvglbuild-work}
    sysroot=$lvwork/sysroot
    vendor=$integ/evidence/arm-scaler/rinkhals-python/usr
    "${LVGL_CC:-clang-18}" --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
        -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 \
        -Wall -Wextra -Werror -fPIC -I "${LVGL_SOURCE:-$lvwork/lvgl-src}" \
        -I "${LVGL_CONFIG:-$track/.build}" -DLV_CONF_INCLUDE_SIMPLE \
        -c arm-probe.c -o "$tmp/arm-probe.o"
    "${LVGL_LD:-ld.lld-18}" -shared -z noexecstack -o "$tmp/arm-probe.so" "$tmp/arm-probe.o"
    qemu-arm -cpu cortex-a7 -L "${FX_ARM_RUNTIME_SYSROOT:-$HOME/memory-busybox-sysroot}" \
        -E "LD_LIBRARY_PATH=$vendor/lib:$sysroot/lib:$sysroot/usr/lib" \
        "$vendor/bin/python3.11" -I -B "$here/arm-probe.py" \
        "$lvwork/stock/lvgl-arm-linux-uclibc.so" "$perf/instant-nav/build/fx_snapshot.so" \
        "$tmp/candidate/artifacts/snapshot_repair.so" "$tmp/arm-probe.so"
    exit
fi

mkdir -p "$tmp/host-neon/"{base,candidate}/artifacts
"${CC:-cc}" -O3 -fPIC -shared -Wall -Wextra -Werror "$base/app/ui_transition_rows.c" \
    -o "$tmp/host-neon/base/artifacts/ui_transition.so"
cp "$tmp/host-neon/base/artifacts/ui_transition.so" "$tmp/host-neon/candidate/artifacts/"
if [[ $revision == r4 ]]; then
    flags=()
    sources=("$tmp/candidate/ui_transition_rows.c")
    if [[ $mode == cadence || $mode == native-unit ]]; then
        flags+=(-DFX_TEST_DRM)
        sources+=("$here/r4-fixture.c")
    fi
    "${CC:-cc}" -O3 -fPIC -shared -Wall -Wextra -Werror "${flags[@]}" "${sources[@]}" \
        -o "$tmp/host-neon/candidate/artifacts/ui_transition.so"
fi
"${CC:-cc}" -O3 -fPIC -shared -Wall -Wextra -Werror -DLV_CONF_INCLUDE_SIMPLE \
    -I "$host_lvgl/lvgl" -I "$host_lvgl/build" "$tmp/candidate/snapshot_repair.c" \
    -o "$tmp/host-neon/candidate/artifacts/snapshot_repair.so"
cp "$tmp/host-neon/candidate/artifacts/"*.so "$tmp/candidate/artifacts/"
if [[ -f "$tmp/candidate/hero_display.c" ]]; then
    "${CC:-cc}" -O3 -fPIC -shared "$tmp/candidate/hero_display.c" -o "$tmp/candidate/libhero_display.so"
fi
if [[ -n ${FX_FROZEN_LAYER:-} && -f "$tmp/candidate/hero_tint_worker.c" ]]; then
    "${CC:-cc}" -O3 "$tmp/candidate/hero_tint_worker.c" -lz -o "$tmp/candidate/hero_tint_worker"
fi
if [[ $mode == native-unit ]]; then
    "$host_python" -B "$here/verify-native-rail.py" "$tmp/candidate"
    exit
fi
if [[ $mode == ux2 ]]; then
    ux=$(realpath ../../../ux-fix2/work)
    export PYTHONPATH="$tmp/candidate:$host_lvgl/pylv" KOBRA_CACHE="$tmp/cache" TMPDIR="$tmp"
    sed -i "s@'/tmp/kobra-ui.log'@os.environ[\"KOBRA_LOG_PATH\"]@" "$tmp/candidate/main.py"
    export KOBRA_LOG_PATH="$tmp/ux2-app.log"
    "$host_python" -B "$ux/test_ux2_r2.py" -v
    # check-home supplies its own log-path substitution on a second private copy.
    sed -i "s@os.environ\[\"KOBRA_LOG_PATH\"\]@'/tmp/kobra-ui.log'@" "$tmp/candidate/main.py"
    "$host_python" -B "$ux/check-home.py" "$tmp/candidate" "$tmp/ux2-home"
    mkdir -p "$tmp/ux2-walk/gcodes"
    cp "$HOME/design-host/r5/gcodes/"*.png "$tmp/ux2-walk/gcodes/"
    WALK_WORK="$tmp/ux2-walk" UX2_EXPECT=r2 KOBRA_ADAPTIVE_RAM=1 \
        "$host_python" -B "$ux/walk-r2.py" ux2-resume "$tmp/ux2-resume" "$tmp/candidate"
    exit
fi
if [[ $mode == unit ]]; then
    "$host_python" -I -B "$track/check-integ-transition.py" "$tmp/candidate" \
        "$track/.build/retest-latency-profile" "$perf/kms-tune" shipping
    "$host_python" -I -B "$perf/kms-tune/test_ownership.py" "$tmp/candidate" -v
    "$host_python" -I -B "$here/verify-mirror.py" "$tmp/candidate" "$perf/kms-tune/test_ownership.py"
    "$host_python" -I -B "$track/test-rail-repair.py" "$tmp/candidate"
    "$host_python" -I -B "$here/verify-repair.py" "$tmp/candidate" "$track/test-rail-repair.py"
    "$host_python" -I -B "$integ/check-review-retry.py" "$tmp/candidate"
    "$host_python" -I -B "$perf/memory/check-r4-headroom.py" "$tmp/candidate"
    sed -i "s@'/tmp/kobra-ui.log'@os.environ[\"KOBRA_LOG_PATH\"]@" "$tmp/candidate/main.py"
    export PYTHONPATH="$host_lvgl/pylv" KOBRA_LOG_PATH="$tmp/commands-ui.log"
    "$host_python" -B "$integ/check-review-motion.py" "$tmp/candidate"
    "$host_python" -B "$integ/check-review-motion.py" "$tmp/candidate" --filament
    "$host_python" -B "$integ/check-touch-release.py" "$tmp/candidate"
    "$host_python" -B "$here/verify-policy.py" "$tmp/candidate"
    if [[ ${FX_TAB_R5:-0} == 1 ]]; then
        "$host_python" -B "$here/verify-r5-counters.py" "$tmp/candidate" -v
    fi
    exit
fi

stage=$integ/evidence/panel-design-release-l175
sha256sum --check --status "$stage/payload.sha256"
tar -xf "$stage/payload.tar" -C "$tmp"
cp -a "$base/app" "$tmp/base"
chmod -R u+rwX "$tmp/base"
for arm in base candidate; do
    sed -i "s@'/tmp/kobra-ui.log'@os.environ[\"KOBRA_LOG_PATH\"]@" "$tmp/$arm/main.py"
    sed -i "s@^GCODES = .*@GCODES = os.environ['KOBRA_INTEG_FIXTURE_GCODES']@" "$tmp/$arm/moon.py"
done
cp "$track/joint-app.py" "$track/joint-session.py" "$tmp/tools/"
cp "$here/replay.py" "$tmp/tools/live_rail_host.py"
cp "$here/idle-probe.py" "$tmp/tools/idle_probe.py"
cp "$here/r3-probe.py" "$tmp/tools/r3_probe.py"
cp "$here/r4_probe.py" "$tmp/tools/"
cp "$here/r5_probe.py" "$tmp/tools/"
sed -e '/^import kms_display as kms$/a from idle_probe import instrument\nmirror_stats = instrument(kms) if idle_seconds else None' \
    -e '/^import main$/a from r3_probe import instrument_app\ninstrument_app(main)' \
    -e '/^import main$/a from r5_probe import instrument as r5_instrument\nr5_instrument(main, kms)' \
    -e '/^kms.Display, kms.available_kib/i from r4_probe import install_drm\nEmulatedDrm = install_drm(EmulatedDrm, probe, first_queued, PERIOD)' \
    -e '/^[[:space:]]*replay.run(touch, wait_for, live_rail/i\                from r3_probe import drag_probe\n                drag_probe(replay, evdev, report_touch, wait_for)' \
    -e '/^    before = memory()$/a\    before_mirror = mirror_stats.copy()' \
    -e '/^    after = memory()$/a\    print(json.dumps(dict(event="fb0-mirror", **(mirror_stats - before_mirror))))' \
    -e "s/assert interactive and effect == ('slide' if slide_trials or live_rail else 'fade')/assert interactive and (idle_seconds or effect == ('slide' if slide_trials or live_rail else 'fade'))/" \
    -e 's/(root \/ f.*-boot.log.*).read_text()/(Path(os.environ["KOBRA_LOG_PATH"])).read_text()/' \
    -e 's/self.base = 0/self.base = int(os.environ.get("FX_TEST_UI_NICE", "0"))\n\n                def _set_nice(self, value, *, force=False):\n                    return super()._set_nice(max(self.base, value), force=force)/' \
    -e '/^    sys.exit(0)$/i\    from r4_probe import gil_rows\n    if gil_rows: print(json.dumps(dict(event="gil-windows", windows=gil_rows)))' \
    "$track/check-joint-boot.py" >"$tmp/check-joint-boot.py"
touch "$tmp/compare-pipelines" "$tmp/fade-only"
cp "${FX_HOST_CJK_FONT:-/mnt/c/Windows/Fonts/msyh.ttc}" "$tmp/cjk.ttc"

run() {
    local arm=$1 label=$2 effect=$3
    shift 3
    KOBRA_CAPTURE_DIR="$tmp" KOBRA_INTEG_FIXTURE_GCODES="$tmp/gcodes" KOBRA_LOG_PATH="$tmp/$label-ui.log" \
        KOBRA_APP_PID_PATH="$tmp/$label.pid" KOBRA_ADAPTIVE_RAM=1 KOBRA_PRINTMODE=1 KOBRA_DIM_AFTER=3600 \
        KOBRA_CJK_FONT="$tmp/cjk.ttc" FX60_HOST_VALIDATE_NAV=1 \
        env "$@" "$host_python" -I -B "$tmp/check-joint-boot.py" \
        "$tmp" "$host_lvgl/pylv" "$here/../../../design/assets/src-fonts/MaterialIcons-Regular.ttf" \
        "$arm" "$effect" "$perf/instant-nav/build/host" >"$results/$label.log" 2>&1 || {
            cp "$tmp/$label-ui.log" "$results/$label-ui.log"
            return 1
        }
    if [[ $mode == live || $mode == candidate || $mode == cadence || $mode == debug ]]; then
        grep -E 'rail nav tab=|rail prep tab=|instant-nav full repair|rail cadence ' "$tmp/$label-ui.log" >"$results/$label-prep.log"
    fi
    grep -E '^\{"event": "(live-summary|cache-key-idle|pixel-oracle|dirty-oracle|fb0-mirror)"|committed fades' \
        "$results/$label.log" || true
}

case $mode in
    live)
        run base live-base slide FX60_HOST_RAIL_TELEMETRY=1 FX60_HOST_LIVE_RAIL="${2:-6}"
        run candidate live-candidate slide FX60_HOST_RAIL_TELEMETRY=1 FX60_HOST_LIVE_RAIL="${2:-6}"
        ;;
    candidate)
        run candidate live-candidate slide FX60_HOST_RAIL_TELEMETRY=1 FX60_HOST_LIVE_RAIL="${2:-6}"
        ;;
    cadence)
        stress=${2:-native}
        case $stress in native|gil|hog) ;; *) exit 2 ;; esac
        run candidate "cadence-$stress" slide FX60_HOST_RAIL_TELEMETRY=1 FX60_HOST_LIVE_RAIL="${3:-4}" \
            FX_RAIL_STRESS="$stress" FX_RAIL_DRIVER="$tmp/candidate/artifacts/ui_transition.so" \
            KOBRA_RAIL_SCHED_TRACE="${FX_SCHED_TRACE:-1}"
        ;;
    debug)
        run candidate live-candidate slide FX60_HOST_RAIL_TELEMETRY=1 FX60_HOST_LIVE_RAIL="${2:-2}" \
            KOBRA_INSTANT_NAV_TRACE=1
        ;;
    fades)
        run candidate fade-static fade FX60_HOST_FADE_TRIALS=10 KOBRA_ADAPTIVE_RAM="${FX_FADE_ADAPTIVE:-0}"
        ;;
    idle)
        for pair in base:idle-base-1 candidate:idle-candidate-1 candidate:idle-candidate-2 base:idle-base-2; do
            run "${pair%:*}" "${pair#*:}" slide FX60_HOST_RAIL_TELEMETRY=1 FX60_HOST_IDLE_SECONDS="${2:-30}"
        done
        ;;
    idle-static)
        run candidate idle-static slide FX60_HOST_IDLE_SECONDS="${2:-30}"
        ;;
    *) exit 2 ;;
esac
