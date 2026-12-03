#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply a new results directory name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
out=results/$name
[[ ! -e $out ]]
mkdir -p "$out" .build
exec 9>.build/panel.lock
flock -n 9
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=7 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
flash=/useremain/tmp/fx60-rga
runtime=/tmp/fx60-rga

bash build.sh
python3 - <<'PY'
from PIL import Image
from pathlib import Path
root = Path('../../design/after-proto')
for basename, source, rotated in [('a', 'r3-02-home.png', True), ('b', 'r3-19-filament.png', False)]:
    image = Image.open(root / source).convert('RGBA')
    assert image.size == (800, 480)
    for reverse in (False, True):
        frame = image.transpose(Image.Transpose.ROTATE_180) if rotated != reverse else image
        marker = '-rotated' if rotated != reverse else ''
        Path(f'.build/scene-{basename}{marker}.raw').write_bytes(frame.tobytes('raw', 'BGRA'))
PY
stage=.build/stage
mkdir -p "$stage"
cp fx_transition.py fx_scanout.py fx_worker.py demo.py panel-session.sh trial_input.py moon.py kms_display.py fbdev_180.py thumb_cache.py "$stage/"
cp ../rga/panel_queue.py ../bench/{panel_state,fakemoon}.py "$stage/"
cp artifacts/fx_{rga,snapshot}.so .build/scene-{a,b}{,-rotated}.raw "$stage/"
sed -e 's|/tmp/kobra-ui-app.pid|/tmp/fx60-rga/app.pid|g' -e 's|/tmp/kobra-ui.log|/tmp/fx60-rga/app.log|g' \
    -e 's|self.keep_stock_paused()$|pass  # The panel guard checks the stock process.|' \
    main.py > "$stage/main.py"
sha256sum "$stage"/* > "$out/staged.sha256"
"${ssh_cmd[@]}" "set -e; test ! -L '$flash'; test ! -L '$runtime'; mkdir -p '$flash' '$runtime'"
tar -cf - -C "$stage" . | "${ssh_cmd[@]}" "set -e; cd '$flash'; tar -xf -;
    ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts fonts; sh -n panel-session.sh; timeout -t 1 true;
    python -B panel_queue.py enqueue fx60-rga; cat /tmp/panel.next"

while :; do
    rc=0
    "${ssh_cmd[@]}" "cd '$flash'; nohup sh panel-session.sh >session.log 2>&1 </dev/null;
        rc=\$?; cat session.log; exit \$rc" || rc=$?
    [[ $rc == 75 ]] || break
    sleep 12
done | tee "$out/session.log"
mkdir -p "$out/printer"
if "${ssh_cmd[@]}" "cd '$flash' && python -c 'import sys, tarfile; from pathlib import Path
with tarfile.open(fileobj=sys.stdout.buffer, mode=\"w|\") as archive:
    for p in sorted(Path.cwd().glob(\"*.log\")):
        archive.add(p, arcname=p.name)'" | tar -xf - -C "$out/printer" && grep -q '^Released panel lock$' "$out/session.log"; then
    "${ssh_cmd[@]}" "cd '$flash'; rm -f ./*.py ./*.so ./*.raw ./*.log fonts panel-session.sh;
        if test -d cache && test ! -L cache; then rm -f cache/*.png cache/*.png.tmp; python -c 'from pathlib import Path; Path(\"cache\").rmdir()'; fi;
        rm -f '$runtime/app.pid' '$runtime/app.log' '$runtime/app.log.1';
        python -c 'from pathlib import Path; Path(\"$flash\").rmdir(); Path(\"$runtime\").rmdir()'"
fi
grep -q '^Panel run complete$' "$out/session.log"
