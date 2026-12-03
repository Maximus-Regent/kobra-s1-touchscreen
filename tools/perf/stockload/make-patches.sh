#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
diff -u --label a/moon.py --label b/moon.py ../baseline/moon.py moon.py > PATCH.diff || [ "$?" -eq 1 ]
diff -u --label a/kobra-ui.sh --label b/kobra-ui.sh ../baseline/kobra-ui.sh kobra-ui.sh > SUPERVISOR.diff || [ "$?" -eq 1 ]
patch --dry-run -d ../baseline -p1 < PATCH.diff
patch --dry-run -d ../baseline -p1 < SUPERVISOR.diff
