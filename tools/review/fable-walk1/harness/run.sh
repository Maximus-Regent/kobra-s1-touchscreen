#!/bin/bash
# run.sh JOURNEY...   Isolated: no ssh, no tunnel, no shared port (the fake printer picks a free one in-process).
set -u
R=/home/z/kobra/scratch/review/fable-walk1
APP=${WALK_APP:-/home/z/kobra/scratch/integ/stack/L16-printmode/app}
export WALK_WORK=$R/work PYTHONDONTWRITEBYTECODE=1
mkdir -p "$WALK_WORK/gcodes"
cp -n /home/z/design-host/r5/gcodes/*.png "$WALK_WORK/gcodes/" 2>/dev/null
echo "app under test: $APP"
for j in "$@"; do
  timeout 600 /home/z/venv-design/bin/python -B "$R/harness/walk.py" "$j" "${WALK_OUT:-$R}" "$APP" 2>&1 | grep -v '^$' | tail -${TAIL:-400}
done
