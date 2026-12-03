#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export FX_REPAIR_REVISION=r4
export FX_REPAIR_RESULTS=${FX_REPAIR_RESULTS:-results/r4-final}
mkdir -p "$FX_REPAIR_RESULTS"
bash reproduce.sh unit >"$FX_REPAIR_RESULTS/unit.log" 2>&1
bash reproduce.sh native-unit >"$FX_REPAIR_RESULTS/native-unit.log" 2>&1
bash reproduce.sh arm >"$FX_REPAIR_RESULTS/arm.log" 2>&1
FX_REPAIR_DRAG=1 bash reproduce.sh cadence native 4
bash reproduce.sh cadence gil 4
bash reproduce.sh cadence hog 4
FX_REPAIR_RESULTS="$FX_REPAIR_RESULTS/python-control" KOBRA_NATIVE_RAIL=0 FX_REPAIR_NO_ORACLE=1 \
    bash reproduce.sh cadence gil 2
FX_REPAIR_RESULTS="$FX_REPAIR_RESULTS/nice5" FX_TEST_UI_NICE=5 FX_REPAIR_NO_ORACLE=1 \
    bash reproduce.sh cadence hog 2
bash reproduce.sh fades
bash reproduce.sh idle-static 20
python3 summarize-r4.py "$FX_REPAIR_RESULTS" --check \
    --panel ../../../integ/evidence/panel-design-cadence-tabs-l178-final >"$FX_REPAIR_RESULTS/analysis.json"
