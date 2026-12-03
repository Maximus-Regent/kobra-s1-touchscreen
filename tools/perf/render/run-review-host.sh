#!/usr/bin/env bash
# Replay the independent review scripts on the exact-LVGL host renderer.
set -euo pipefail
track=/home/z/kobra/scratch/perf/render
review=$track/../../review/render/host
case ${1:-} in
    s1) ip=127.0.0.19 ;;
    s2) ip=127.0.0.20; export KOBRA_DIM_AFTER=4 ;;
    s3) ip=127.0.0.21 ;;
    s4) ip=127.0.0.22 ;;
    fix-checks) ip=127.0.0.23 ;;
    *) echo 'Usage: run-review-host.sh s1|s2|s3|s4|fix-checks' >&2; exit 2 ;;
esac
out=$track/results/fix-round-1-host/$1
state=$(mktemp -d /tmp/render-host.XXXXXX)
proxy=
cleanup() {
    if [[ -n $proxy ]]; then kill "$proxy" 2>/dev/null || true; wait "$proxy" 2>/dev/null || true; fi
    rm -r -- "$state"
}
trap cleanup EXIT
mkdir -p "$out" "$state/run" "$state/gcodes" "$state/app"
ln -s /home/z/kobra/scratch/design/assets/src-fonts "$state/run/fonts"
if [[ -d /tmp/review-render/rec ]]; then
    mkdir "$state/rec"
    cp /tmp/review-render/rec/*.json "$state/rec/"
fi
python3 -B - "$state/gcodes" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

dst = Path(sys.argv[1])
for f in sorted(Path('/home/z/design-host/gcodes').glob('*.gcode.3mf'))[:8]:
    (dst / f.name).symlink_to(f)
# The reviewer used an eight-file fixture. The recorded live list now also
# contains G-code files with no local fixture, so list only the linked 3MFs.
recordings = dst.parent / 'rec'
recordings.mkdir(exist_ok=True)
key = hashlib.sha1(b'/server/files/list?root=gcodes').hexdigest()
(recordings / (key + '.json')).write_text(json.dumps({'result': []}))
PY
printf '{"status": {}}\n' > "$state/fake.json"
sed -e "s|/tmp/review-render|$state|g" \
    -e "s|127.0.0.1:7299|$ip:7199|g" \
    -e "s|('127.0.0.1', 7299)|('$ip', 7199)|g" \
    "$review/proxy.py" > "$state/proxy.py"
sed -e "s|/tmp/review-render|$state|g" \
    -e "s|127.0.0.1:7299|$ip:7199|g" "$review/sim2.py" > "$state/sim2.py"
script=$review/$1.txt
if [[ $1 = fix-checks ]]; then script=$track/review-fix-checks.txt; fi
sed "s|/tmp/review-render|$state|g" "$script" > "$state/script.txt"
if [[ $1 = s1 ]]; then
    # Use a second file whose full name fits the existing Print and Done labels.
    # Publish 30% on an active poll before cancel: Done uses the last active value.
    sed -i \
        -e "s/B = app.moon.files\[1\]\['path'\]/B = next(f['path'] for f in app.moon.files[1:] if len(M.short_name(f['path'])) <= 24)/" \
        -e "/^py PR('cancelled', B/i py PR('printing', B, p=.30, cl=3, tl=50)\nwait 2.5" "$state/script.txt"
fi
sed -e "s|/tmp/kobra-ui-app.pid|$state/app.pid|g" \
    -e "s|/tmp/kobra-ui.log|$state/app.log|g" "$track/main.py" > "$state/app/main.py"
cp "$track/moon.py" "$state/app/"
export REPLAY=1 no_proxy=$ip NO_PROXY=$ip
python3 -B "$state/proxy.py" > "$out/proxy.log" 2>&1 &
proxy=$!
sleep 0.3
kill -0 "$proxy"
/home/z/venv-design/bin/python -B "$state/sim2.py" "$state/script.txt" "$out" "$state/app" | tee "$out/harness.log"
for file in app.log posts.log; do
    if [[ -f $state/$file ]]; then cp "$state/$file" "$out/"; fi
done
grep -F 'DONE fails=[]' "$out/harness.log" >/dev/null
