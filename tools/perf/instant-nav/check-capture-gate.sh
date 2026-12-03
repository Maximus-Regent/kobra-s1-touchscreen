#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
workspace=$(cd ../../.. && pwd)
base=$workspace/scratch/integ/sprint-stack/L8-kms-idle-noflash-memgate/app
frozen=$workspace/scratch/integ/sprint-stack/L8-k3pid-nice-viewdeadline-mmu/app
py=/home/z/venv-design/bin/python
design=$workspace/scratch/design3d/integ3d
fx=$workspace/scratch/perf/fx60-rga
pager=$workspace/scratch/perf/kms-tune
mkdir -p evidence build
work=$(mktemp -d "$track/build/capture-archive.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
bash build.sh
python3 export-rebased.py

stage=$work/stage
tests=$stage/scratch/perf/instant-nav
mkdir -p "$stage/app" "$stage/gate" "$stage/frozen" "$tests/build/host" "$tests/evidence"
mkdir -p "$stage/baseline"
mkdir -p "$stage/scratch/integ/app" "$stage/scratch/design/assets/src-fonts"
mkdir -p "$stage/scratch/design3d/integ3d/"{home,fil/assets} "$stage/scratch/review/pipeline"
mkdir -p "$stage/project/model3d/device" "$stage/fx-check" "$stage/scenes"

cp -a "$base/." "$stage/gate/"
cp -a "$track/rebased/hero/." "$stage/baseline/"
patch --batch --fuzz=0 -p1 -d "$stage/gate" -i "$track/PATCH-FRESH-HERO-CAPTURE-NOFLASH.diff"
cp -a "$frozen/." "$stage/frozen/"
(cd "$stage/frozen" && sha256sum -c "$(dirname "$frozen")/SHA256SUMS" --quiet)
patch --batch --fuzz=0 -p1 -d "$stage/frozen" -i "$track/PATCH-FRESH-HERO-CAPTURE-INTEG.diff"
cp -a "$stage/gate/." "$stage/app/"
patch --batch --fuzz=0 -p1 -d "$stage/app" -i "$track/PATCH-FX60-ON-CAPTURE-GATE.diff"
patch --dry-run --batch --fuzz=0 -p1 -d "$track/rebased/hero" -i "$track/PATCH-CAPTURE-GATE-DELTA.diff"
for name in main.py instant_nav.py kms_display.py ui_transition.py ui_transition_rows.c build-transition.sh; do
    cmp "$stage/app/$name" "$track/rebased/prime-ready/$name"
done
for name in main.py instant_nav.py kms_display.py; do
    cmp "$stage/frozen/$name" "$track/rebased/final-gate/$name"
done

cp verify_host.py verify_capture_gate.py "$tests/"
cp build/host/{fx_snapshot,libinstant_fx}.so "$tests/build/host/"
cp -aL "$workspace/scratch/integ/app/fonts" "$stage/scratch/integ/app/"
cp "$workspace/scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf" "$stage/scratch/design/assets/src-fonts/"
cp "$design/home/"{hero3d,hero_layout,hero_tint}.py "$stage/scratch/design3d/integ3d/home/"
cp "$design/fil/ace_widget.py" "$stage/scratch/design3d/integ3d/fil/"
cp -aL "$design/fil/assets/ace" "$stage/scratch/design3d/integ3d/fil/assets/"
cp "$workspace/scratch/review/pipeline/rp.py" "$stage/scratch/review/pipeline/"
cp -aL "$workspace/project/model3d/device/kobra_printer" "$stage/project/model3d/device/"
cp "$fx/check-integ-transition.py" "$pager/test_ownership.py" "$stage/fx-check/"
cp "$fx/.build/retest-latency-profile/"scene-{a,b}-rotated.raw "$stage/scenes/"
mkdir -p "$stage/app/artifacts"
cc -O3 -shared -fPIC -Wall -Wextra -Werror "$stage/app/ui_transition_rows.c" -o "$stage/app/artifacts/ui_transition.so"

tar -cf "$work/host.tar" -C "$stage" .
printf '%s\n' "$(sha256sum "$work/host.tar" | cut -d' ' -f1)  host.tar" >evidence/capture-gate-archive.sha256
mkdir "$work/exact"
tar -xf "$work/host.tar" -C "$work/exact"
exact=$work/exact
replay=$exact/scratch/perf/instant-nav/verify_host.py
export PYTHONDONTWRITEBYTECODE=1 KOBRA_INSTANT_NAV=0 KOBRA_TRANSITION=cut
if INSTANT_NAV_CAPTURE_GATE_TEST=1 PYTHONPATH="$exact/baseline:/home/z/design-host/pylv" \
    "$py" "$replay" >evidence/capture-gate-baseline.log 2>&1; then
    echo 'Expected the pre-gate replay to fail' >&2
    exit 1
fi
grep -F 'AssertionError: active Hero3D return did not gate hidden work' evidence/capture-gate-baseline.log
for arm in gate app frozen; do
    export PYTHONPATH="$exact/$arm:/home/z/design-host/pylv"
    INSTANT_NAV_CAPTURE_GATE_TEST=1 "$py" "$replay" |& tee "evidence/capture-gate-$arm.log"
done
INSTANT_NAV_HERO_TEST=1 "$py" "$replay" |& tee evidence/capture-gate-hero.log
"$py" "$exact/fx-check/check-integ-transition.py" "$exact/app" "$exact/scenes" "$exact/fx-check" prime |& tee evidence/capture-gate-fx60.log
