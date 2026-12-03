#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
bash stage-thumb-fix.sh
sed -e 's#/tmp/kobra-ui-app[.]pid#/tmp/pipeline/app.pid#g' \
    -e 's#/tmp/kobra-ui[.]log#/tmp/pipeline/app.log#g' main.py |
    ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
        cd /tmp/pipeline && cat > main.py.next && mv main.py.next main.py
    '
