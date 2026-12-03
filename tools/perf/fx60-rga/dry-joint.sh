#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply a staged session}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
archive=.build/joint-$name.tar
test -s "$archive"
dry=$(mktemp -d /tmp/fx60-joint-dry.XXXXXX)
trap 'rm -rf -- "$dry"' EXIT
export FX60_DRY_ROOT=$dry
FX60_DRY_PORT=$(python3 - <<'PY'
import socket
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 0))
    print(probe.getsockname()[1])
PY
)
export FX60_DRY_PORT
mkdir -p "$dry/tmp/fx60-rga" "$dry/deployed" "$dry/stage"
printf 'fx60-rga %s\nnext-track 1\n' "$(date +%s)" >"$dry/tmp/panel.next"
touch "$dry/deployed/running"
cat >"$dry/deployed/app.sh" <<'SH'
set -eu
case "$1" in
    stop) rm running ;;
    start) touch running ;;
    *) exit 1 ;;
esac
SH
tar -xf "$archive" -C "$dry/stage"
cp check-joint-dry.py "$dry/check-joint-dry.py"
cat >"$dry/stage/tools/joint-app.py" <<'PY'
from pathlib import Path
import os
import runpy
import sys
sys.argv.insert(1, 'app')
runpy.run_path(str(Path(os.environ['FX60_DRY_ROOT']) / 'check-joint-dry.py'), run_name='__main__')
PY
for arm in base candidate; do
    printf 'def restore_console():\n    pass\n' >"$dry/stage/$arm/kms_restore.py"
done
{
    printf 'run_name=%s\n' "$name"
    sed -e "s@/tmp/panel\.@$dry/tmp/panel.@g" \
        -e "s@/useremain/tmp/fx60-rga@$dry/flash@g" \
        -e "s@python -B tools/joint-session.py@python3 -I $dry/check-joint-dry.py tools/joint-session.py@" joint-lease.sh
} >"$dry/dispatch.sh"
chmod a-w "$dry/dispatch.sh"
tar -cf "$dry/stage.tar" -C "$dry/stage" .
sh "$dry/dispatch.sh" <"$dry/stage.tar" >"$dry/results.tar" 2>"$dry/stderr.log" ||
    { tail -18 "$dry/stderr.log"; exit 1; }
test ! -e "$dry/tmp/panel.lock"
[[ $(<"$dry/tmp/panel.next") == 'next-track 1' && -f $dry/deployed/running ]]
log=$dry/flash/joint-$name/session.log
if [[ -f $dry/stage/fade-only ]]; then
    trials=40 taps=0 arms=2
else
    trials=80 taps=8 arms=4
fi
[[ $(grep -c '"event": "trial"' "$log") == "$trials" ]]
[[ $(grep -c '"event": "input-order"' "$log" || true) == "$taps" ]]
python3 -I summarize-joint.py "$log" >"$dry/timings.md"
[[ $(grep -c '| 20 | 0 |' "$dry/timings.md") == "$arms" ]]
grep -E '^\{"event": "(proxy-ready|ready|complete-session)"|^deployed PID|^Released panel lock' "$log"
echo "Dry run passed with a 4.2 s proxy delay, delayed PID and first scanout, $trials trials, $taps return taps, app restored and FIFO preserved"
