#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
scratch=$track/../..
integ=$scratch/integ
remote=/useremain/tmp/moonclient/paired
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
mkdir -p results
stage=$(mktemp -d)
trap 'rm -r -- "$stage"' EXIT
retry=0
if [[ ${1:-} == --retry-staged ]]; then retry=1; fi

# Frozen common base, with the same stock LVGL and display driver for both arms.
if (( retry )); then
    cp panel.py "$scratch/fakemoon.py" "$stage/"
    cp results/panel-base.sha256 "$stage/base.sha256"
else
mkdir "$stage/old"
cp "$integ/app/"*.py "$stage/old/"
sha256sum "$stage/old/"{main,moon}.py | sed "s|$stage/old/||" > "$stage/base.sha256"
cp -r "$stage/old" "$stage/new"
python3 -B prepare.py "$stage/old" "$stage/new"
files=(panel.py "$scratch/fakemoon.py" "$scratch/"{fakemoon_ws,moonwire}.py)
files+=("$scratch/perf/bench/panel_state.py")
cp "${files[@]}" "$stage/"
python3 -B - "$stage" <<'PY'
from pathlib import Path
import sys

stage = Path(sys.argv[1])
for label in ('old', 'new'):
    path = stage / label / 'main.py'
    text = path.read_text()
    text = text.replace('/tmp/kobra-ui-app.pid', '/tmp/moonclient/app.pid').replace(
        '/tmp/kobra-ui.log', '/tmp/moonclient/app.log')
    assert text.count('            self.view = view\n') == 1
    text = text.replace('            self.view = view\n',
                        "            if self.view != view:\n"
                        "                log.info('moonclient-view %s', view[1])\n"
                        "            self.view = view\n")
    for name in ('backlight', 'keep_stock_paused', 'reboot', 'to_stock'):
        start = text.index('    def ' + name + '(')
        end = text.index('\n    def ', start + 1)
        body = text.index('\n', start)
        text = text[:body] + '\n        pass\n' + text[end:]
    path.write_text(text)
for path in stage.rglob('*.py'):
    compile(path.read_bytes(), str(path), 'exec')
PY
fi

if [[ ${1:-} == --check ]]; then exit; fi
[[ ! -e results/panel.jsonl ]]
if [[ ${1:-} == --enqueue ]] || (( retry )); then
    "${ssh_cmd[@]}" 'set -eu
        ps | awk '"'"'$5 == "./K3SysUi" && $4 ~ /^T/ { ok=1 } END { exit !ok }'"'"'
        if ! grep -q "^moonclient " /tmp/panel.next 2>/dev/null; then
            echo "moonclient $(date +%s)" >> /tmp/panel.next
        fi'
fi

hold=$(cat <<'SH'
set -eu
lock=/tmp/panel.lock
queue=/tmp/panel.next
[ "$(head -n 1 "$queue" 2>/dev/null | cut -d ' ' -f 1)" = moonclient ] || exit 75
stock=$(ps | awk '$5 == "./K3SysUi" && $4 ~ /^T/ { print $1 }')
[ -n "$stock" ] || exit 19
awk '$1 == "MemAvailable:" { exit $2 < 66560 }' /proc/meminfo || exit 75
mkdir "$lock" 2>/dev/null || exit 75
owner="moonclient $(date +%s)"
printf '%s\n' "$owner" > "$lock/owner"
cleanup_stage() {
    if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        rm -f "$lock/owner"
        rmdir "$lock"
    fi
}
trap cleanup_stage EXIT
[ "$(head -n 1 "$queue" | cut -d ' ' -f 1)" = moonclient ] || exit 75
sed -i '1d' "$queue"
[ -s "$queue" ] || rm -f "$queue"
test ! -L /useremain/tmp/moonclient
test ! -L /tmp/moonclient
test ! -L "$remote"
if [ "$retry" = 1 ]; then
    test -f "$remote/old/main.py"
    test -f "$remote/new/main.py"
fi
mkdir -p "$remote" /tmp/moonclient
cd "$remote"
tar -xf -
ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts old/fonts
ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts new/fonts
trap - EXIT
exec nohup python -B panel.py "$stock" "$owner" >panel.jsonl 2>panel.err </dev/null
SH
)
while :; do
    if queue_state=$("${ssh_cmd[@]}" 'if [ -d /tmp/panel.lock ]; then echo LOCKED; fi; head -1 /tmp/panel.next 2>/dev/null || :'); then
        if [[ $queue_state == moonclient" "* ]]; then
            status=0
            tar -cf - -C "$stage" . | "${ssh_cmd[@]}" "remote='$remote'; retry='$retry'; $hold" || status=$?
            if (( status != 75 )); then break; fi
        fi
    fi
    sleep 45
done
if "${ssh_cmd[@]}" "test -e '$remote/panel.jsonl'"; then
    bash collect-panel.sh
fi
if (( status == 0 )) && "${ssh_cmd[@]}" "! grep '^moonclient ' /tmp/panel.lock/owner 2>/dev/null"; then
    "${ssh_cmd[@]}" "rm -r '$remote'; rm -f /tmp/moonclient/app.pid /tmp/moonclient/app.log /tmp/moonclient/app.log.1;
        rmdir /tmp/moonclient /useremain/tmp/moonclient 2>/dev/null || :"
fi
exit "$status"
