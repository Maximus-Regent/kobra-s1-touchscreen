#!/usr/bin/env bash
# Host only. The deploy dry run supplies a local Moonraker fixture.
set -euo pipefail
track=/home/z/kobra/scratch/perf/stockload/retirement
deploy=/home/z/kobra/scratch/deploy
r3=${1:?Usage: rehearse-panel-deploy.sh RELEASE_EVIDENCE_DIRECTORY}
evidence=$(mktemp -d "$track/plan-host-$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
work=$(mktemp -d /tmp/stockload-panel-deploy.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
exec > >(tee "$evidence/deploy-dry-run.log") 2>&1
printf 'Host evidence %s\n' "$evidence"
cp "$r3/deploy-kit/"* "$work/"
cp "$deploy"/{build-package.sh,package.py,stock-screen.sh,sync-stockload-guard.py} "$work/"

python3 - "$work" <<'PY'
from pathlib import Path
import sys

work = Path(sys.argv[1])


def change(path, old, new):
    source = path.read_text()
    assert source.count(old) == 1, (path, old)
    path.write_text(source.replace(old, new))


change(work / 'sync-stockload-guard.py',
       "HERE.parent / 'perf/stockload/retirement/app/reboot_guard.py'",
       "HERE / 'reboot_guard.py'")
fixture = work / 'dry-run.py'
# The R3 deploy kit is fixed. Feed real temperature fields only to its local
# mock and exercise both exact-threshold refusals through each transaction.
change(fixture, "'heater_bed': {'target': 0},",
       "'heater_bed': {'target': 0, 'temperature': 45 if self.fault == 'hot-bed' else 24},")
change(fixture, "'extruder': {'target': 220 if self.fault == 'heater' else 0},",
       "'extruder': {'target': 220 if self.fault == 'heater' else 0,"
       " 'temperature': 50 if self.fault == 'hot-nozzle' else 24},")
change(fixture, "'cutter', 'hub-busy', 'heater-discovery'):",
       "'cutter', 'hub-busy', 'heater-discovery', 'hot-nozzle', 'hot-bed'):")
change(fixture, "                    assert result.returncode == 1, result\n",
       "                    assert result.returncode == 1, result\n"
       "                    if fault in ('hot-nozzle', 'hot-bed'):\n"
       "                        assert 'Cooling down' in result.stderr, result\n")
PY

cp "$work/dry-run.py" "$work/sync-stockload-guard.py" "$evidence/"
sha256sum "$work"/{deploy.sh,rollback.sh,transaction.py,stockload_idle.py,reboot_guard.py}
export KOBRA_PYTHON311=/home/z/.local/kobra-deploy-venv/bin/python3.11
export KOBRA_FX_SNAPSHOT=$track/native/fx_snapshot/fx_snapshot.so
export PYTHONDONTWRITEBYTECODE=1
"$KOBRA_PYTHON311" -B "$work/dry-run.py"
