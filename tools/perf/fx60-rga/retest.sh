#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply a new result name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
mode=${2:-stage}
[[ $mode == stage || $mode == resume ]]
plan=${3:-full}
[[ $plan == full || $plan == slide-blend || $plan == profile ]]
out=results/$name
stage=.build/retest-$name
flash=/useremain/tmp/fx60-rga/retest-$name
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=7 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
mkdir -p .build
exec 9>.build/panel.lock
flock -n 9
if [[ $mode == stage ]]; then
mkdir "$out" "$stage"
bash build.sh
cp demo.py fx_transition.py fx_scanout.py fx_worker.py kms_display.py retest-session.sh "$stage/"
cp ../bench/panel_state.py artifacts/fx_rga.so "$stage/"
bash build-neon-control.sh >"$out/neon-loader.log"
cp .build/neon-control/neon_control.so "$stage/"
python3 - "$stage" <<'PY'
from PIL import Image
from pathlib import Path
import sys
stage = Path(sys.argv[1])
root = Path('../../design/after-proto')
for label, source in [('a', 'r3-02-home.png'), ('b', 'r3-19-filament.png')]:
    image = Image.open(root / source).convert('RGBA')
    assert image.size == (800, 480)
    image.putalpha(255)
    (stage / f'scene-{label}.raw').write_bytes(image.tobytes('raw', 'BGRA'))
    (stage / f'scene-{label}-rotated.raw').write_bytes(image.transpose(Image.Transpose.ROTATE_180).tobytes('raw', 'BGRA'))
PY
else
    test -d "$stage" && test -d "$out"
    cp demo.py fx_transition.py fx_scanout.py fx_worker.py kms_display.py retest-session.sh "$stage/"
    cp artifacts/fx_rga.so "$stage/"
    bash build-neon-control.sh >"$out/neon-loader.log"
    cp .build/neon-control/neon_control.so "$stage/"
fi
sh -n retest-lease.sh
sh -n "$stage/retest-session.sh"
sha256sum "$stage"/* >"$out/staged.sha256"
archive=.build/retest-$name.tar
tar --exclude=./panel_queue.py --exclude=./libfx60.so -cf "$archive" -C "$stage" .
remote="run_name=$name
plan=$plan
$(<retest-lease.sh)"

# Existing FIFO entries survive a waiter restart. Enqueue only if absent.
"${ssh_cmd[@]}" 'grep -q "^fx60-rga " /tmp/panel.next 2>/dev/null || printf "fx60-rga %s\n" "$(date +%s)" >> /tmp/panel.next'
sleep 45

while :; do
    snapshot=$("${ssh_cmd[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next' 2>>"$out/queue.log") || snapshot=
    printf '%s [%s]\n' "$(date +%s)" "$snapshot" >>"$out/queue.log"
    if [[ $snapshot == 'fx60-rga '* && $snapshot != *$'\n'* ]]; then
        echo 'Head of FIFO, waiting for the acquired session to return its evidence'
        rc=0
        "${ssh_cmd[@]}" "$remote" <"$archive" >"$out/printer.tar" 2>>"$out/session.log" || rc=$?
        if [[ $rc != 75 ]]; then break; fi
    fi
    sleep 45
done

if [[ -s $out/printer.tar ]]; then
    mkdir -p "$out/printer"
    tar -xf "$out/printer.tar" -C "$out/printer"
fi
if [[ -s $out/printer/kernel-after.log ]] && grep -q '^Released panel lock$' "$out/session.log"; then
    "${ssh_cmd[@]}" "cd '$flash' && rm -f ./*.py ./*.so ./*.raw ./*.log retest-session.sh && cd .. &&
        python -c 'from pathlib import Path; Path(\"$flash\").rmdir()'"
fi
if [[ $rc != 0 ]]; then exit "$rc"; fi
grep -q '^Panel retest complete$' "$out/session.log"
