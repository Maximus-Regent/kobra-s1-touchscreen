#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export FX_REPAIR_REVISION=r4
root=${FX_R5_RESULTS:-results/r5}
case ${1:-compare} in
    export)
        base=../../../integ/stack/L17.10-REL/app
        (cd "$base" && sha256sum -c --quiet ../SHA256SUMS)
        artifact=PATCH-TAB-LATENCY-r5.diff
        : >"$artifact"
        for file in main.py instant_nav.py kms_display.py rail_cadence.py; do
            diff -u --label "a/$file" --label "b/$file" "$base/$file" ".work/r5/$file" >>"$artifact" || [[ $? == 1 ]]
        done
        patch --batch --fuzz=0 --dry-run -p1 -d "$base" <"$artifact"
        sha256sum "$artifact" >"${artifact%.diff}.sha256"
        ;;
    compare)
        for round in forward reverse; do
            layers=(L17.8 L17.9 L17.9-REL L17.10-REL)
            if [[ $round == reverse ]]; then layers=(L17.10-REL L17.9-REL L17.9 L17.8); fi
            for layer in "${layers[@]}"; do
                FX_FROZEN_LAYER=$layer FX_REPAIR_RESULTS="$root/$round/$layer" \
                    FX_REPAIR_NO_ORACLE=1 bash reproduce.sh cadence native "${2:-2}"
            done
        done
        ;;
    profile)
        for trace in 1 0; do
            FX_FROZEN_LAYER=L17.10-REL FX_REPAIR_RESULTS="$root/profile-$trace" FX_R5_PROFILE=1 \
                FX_SCHED_TRACE=$trace FX_REPAIR_NO_ORACLE=1 bash reproduce.sh cadence native "${2:-2}"
        done
        ;;
    verify)
        export FX_FROZEN_LAYER=L17.10-REL FX_TAB_R5=1 FX_REPAIR_RESULTS="$root/patched"
        mkdir -p "$FX_REPAIR_RESULTS"
        bash reproduce.sh unit >"$FX_REPAIR_RESULTS/unit.log" 2>&1
        bash reproduce.sh native-unit >"$FX_REPAIR_RESULTS/native-unit.log" 2>&1
        bash reproduce.sh arm >"$FX_REPAIR_RESULTS/arm.log" 2>&1
        bash reproduce.sh ux2 >"$FX_REPAIR_RESULTS/ux2.log" 2>&1
        FX_REPAIR_DRAG=1 bash reproduce.sh cadence native "${2:-4}"
        bash reproduce.sh fades
        ;;
    stress)
        export FX_FROZEN_LAYER=L17.10-REL FX_TAB_R5=1 FX_REPAIR_RESULTS="$root/stress"
        bash reproduce.sh cadence gil "${2:-4}"
        bash reproduce.sh cadence hog "${2:-4}"
        bash reproduce.sh idle-static 20
        ;;
    *) exit 2 ;;
esac
