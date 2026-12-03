#!/usr/bin/env bash
set -uo pipefail
cd /home/z/kobra
ux=$PWD/scratch/ux-fix1
run=$(mktemp -d /tmp/kobra-ux-release.XXXXXX)
phase=$1
if [[ $phase == before ]]; then
    app=$PWD/scratch/integ/stack/L17.1-touch-grab/app
else
    app=$ux/work/app
fi
out=$ux/work/release-$phase
mkdir -p "$run/tools/artifacts" "$run/gcodes" "$out"
cp -a "$app" "$run/app"
cp scratch/perf/print-live/{check_printmode,live_fixture,nice_host_display}.py "$run/"
cp scratch/{fakemoon,fakemoon_ws}.py "$run/tools/"
cp "$run"/{live_fixture,nice_host_display}.py "$run/tools/"
cc -O3 -fPIC -shared "$app/ui_transition_rows.c" -o "$run/tools/artifacts/ui_transition.so" || exit $?
tar -C "$run" -czf "$run/fixture.tgz" ./tools ./check_printmode.py
if [[ $phase == after ]]; then sed -i 's/127\.0\.0\.23/127.0.0.24/' "$run/check_printmode.py"; fi
export PRINT_LIVE_HOST_ICONS=$PWD/scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf
export PYTHONDONTWRITEBYTECODE=1 KOBRA_MOONRAKER=http://127.0.0.1:1
export PYTHONPATH=/home/z/design-host/pylv KOBRA_LVGL_STOCK=1
python=/home/z/venv-design/bin/python
exec > "$out/status.txt"
for arm in policy baseline candidate; do
    timeout 100 sudo -n env PRINT_LIVE_HOST_ICONS="$PRINT_LIVE_HOST_ICONS" "$python" \
        -I -B "$run/check_printmode.py" "$arm" > "$out/printmode-$arm.log" 2>&1
    printf '%s Printmode-%s\n' "$?" "$arm"
done
timeout 100 sudo -n env PRINT_LIVE_HOST_ICONS="$PRINT_LIVE_HOST_ICONS" KOBRA_ADAPTIVE_RAM=0 "$python" \
    -I -B "$run/check_printmode.py" candidate > "$out/printmode-legacy.log" 2>&1
printf '%s Printmode-legacy-policy\n' "$?"
timeout 100 bash scratch/perf/memory/run-adaptive.sh "$app" "$run/fixture.tgz" > "$out/adaptive.log" 2>&1
printf '%s Adaptive\n' "$?"
timeout 130 "$python" -B scratch/perf/memory/check-rich-tints.py "$app" \
    "$PWD/scratch/perf/memory/hero_tint_worker.adaptive-host" > "$out/rich-tints.log" 2>&1
printf '%s Rich-tints\n' "$?"
for mode in snapshots thumbnails scheduler; do
    timeout 40 "$python" -B scratch/perf/memory/check-budget.py "$app" "$mode" > "$out/budget-$mode.log" 2>&1
    printf '%s Budget-%s\n' "$?" "$mode"
done
