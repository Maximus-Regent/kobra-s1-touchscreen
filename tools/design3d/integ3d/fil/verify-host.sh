#!/usr/bin/env bash
# Native WSL filesystem, real host LVGL, synthetic transport and pointer.
set -euo pipefail
track=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$track/../../../..")
stage=$(mktemp -d)
trap 'rm -r -- "$stage"' EXIT
out=${1:-$track/evidence}
mkdir -p "$out"
cp -a "$root/scratch/integ/stack/L8-pre-kms/app" "$stage/base"
cp -a "$track" "$stage/candidate"
if [[ ${KOBRA_FRESH_STACK:-0} = 1 ]]; then
    fresh="$root/scratch/perf/instant-nav/PATCH-FRESH-DELTA.diff"
    patch -s -p1 -d "$stage/base" < "$fresh"
    if [[ ${KOBRA_HERO_HOOK:-0} = 1 ]]; then
        patch -s -p1 -d "$stage/base" < "$root/scratch/perf/instant-nav/PATCH-HERO-HOOK-DELTA.diff"
    fi
    cp "$stage/base/main.py" "$stage/base/instant_nav.py" "$stage/candidate/"
    patch -s -p1 -d "$stage/candidate" < "$track/FILAMENT.diff"
fi
if [[ -f "$track/ace_widget.panel-final.py" ]]; then
    cp "$track/ace_widget.panel-final.py" "$stage/candidate/ace_widget.py"
fi
if [[ ${KOBRA_LED_DELTA:-0} = 1 ]]; then
    patch -s -p1 -d "$stage/candidate" < "$track/FILAMENT-LED-DELTA.diff"
    patch -s -p1 -d "$stage/candidate" < "$track/ace_widget.LED-DELTA.diff"
fi
cp "$track/host_ace.py" "$track/host_view.py" "$stage/"
sed 's/^main()$/if __name__ == "__main__":\n    main()/' "$root/scratch/review/pipeline/rp.py" > "$stage/rp.py"
cp "$root/scratch/design3d/ace_widget.v1.py" "$stage/"
cp "$root/scratch/perf/instant-nav/build/host/fx_snapshot.so" "$stage/candidate/"
cp "$stage/candidate/fx_snapshot.so" "$stage/base/"
export PYTHONDONTWRITEBYTECODE=1 KOBRA_LVGL_STOCK=1
cp "$root/scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf" "$stage/"
export HOST_ICONS="$stage/MaterialIcons-Regular.ttf"
py=/home/z/venv-design/bin/python
host_path=/home/z/design-host/pylv:/usr/lib/python3/dist-packages
for arm in base candidate; do
    export PYTHONPATH="$stage/$arm:$host_path" KOBRA_CACHE="$stage/cache-$arm"
    mkdir "$KOBRA_CACHE"
    "$py" "$stage/host_view.py" "$arm" "$out" | tee "$out/$arm.json"
done
"$py" "$stage/host_ace.py" "$stage/candidate/assets/ace" "$root/project/model3d/device/ace_master" \
    "$root/scratch/design3d/tools" "$stage/ace_widget.v1.py" | tee "$out/ace.json"
