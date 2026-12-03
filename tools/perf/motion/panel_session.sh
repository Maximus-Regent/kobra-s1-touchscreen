#!/usr/bin/env bash
# Stage sources before acquiring the lock and collect evidence after restoring.
set -euo pipefail
cd "$(dirname "$0")"
variant=${1:?baseline, candidate, or paired}
shift
trial=${MOTION_TRIAL:-wsl}
[[ "$variant" == baseline || "$variant" == candidate || "$variant" == paired ]]
[[ "$trial" =~ ^[a-zA-Z0-9_-]+$ && $# -gt 0 && $# -le 5 ]]
for spec do
    phase=${spec%%:*}
    [[ "$phase" =~ ^[a-z0-9-]+$ && -f "$phase.json" ]]
    case "${spec#*:}" in default|fast|default-capture|fast-capture) ;; *) exit 2 ;; esac
done
flash=/useremain/tmp/motion
remote=$flash/app
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
builds=("$variant")
if [[ "$variant" == paired ]]; then builds=(baseline candidate); fi
declare -A hashes
for build in "${builds[@]}"; do
    "${ssh_cmd[@]}" "mkdir -p '$remote/$build' '$flash/cache/$build';
        ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts '$remote/$build/fonts';
        ln -sfn '$flash/cache/$build' '$remote/$build/cache'"
    source_dir=../baseline
    sources=(main.py moon.py)
    if [[ "$build" == candidate ]]; then
        source_dir=.
        sources+=(ui_motion.py)
    fi
    hashes[$build]=$(cd "$source_dir" && sha256sum "${sources[@]}")
    tar -cf - -C "$source_dir" "${sources[@]}" | "${ssh_cmd[@]}" "tar -xf - -C '$remote/$build'"
    "${ssh_cmd[@]}" "mkdir -p /tmp/motion; sed -i -e 's|/tmp/kobra-ui-app\.pid|/tmp/motion/app.pid|g' -e 's|/tmp/kobra-ui\.log|/tmp/motion/app.log|g' '$remote/$build/main.py'"
done
tar -cf - swipe.py panel_probe.py panel_remote.sh ./*.json fake_proxy.py | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"
tar -cf - -C ../bench perfmon.py | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"

if [[ -f .panel-released ]]; then
    remain=$(( 180 - ($(date +%s) - $(cat .panel-released)) ))
    if (( remain > 0 )); then
        printf 'Waiting %s seconds before motion can retake the panel\n' "$remain"
        sleep "$remain"
    fi
fi
while :; do
    status=0
    timeout 220 "${ssh_cmd[@]}" "cd '$remote' && sh panel_remote.sh '$trial' '$variant' $*" || status=$?
    if [[ "$status" == 75 ]]; then sleep 30; else break; fi
done
if (( status != 255 && status != 124 && status != 76 )); then date +%s > .panel-released; fi

if "${ssh_cmd[@]}" "test -d '$flash/trials/$trial/$variant'"; then
    dest="evidence/$trial"
    mkdir -p "$dest"
    "${ssh_cmd[@]}" "tar -cf - -C '$flash/trials/$trial/$variant' ." | tar -xf - -C "$dest"
    for build in "${builds[@]}"; do printf '%s\n' "${hashes[$build]}" > "$dest/$build.sha256"; done
    shopt -s nullglob
    for file in "$dest"/*/*.bgra.gz; do
        python3 - "$file" <<'PY'
import gzip
import sys
from PIL import Image

path = sys.argv[1]
with gzip.open(path, 'rb') as stream:
    image = Image.frombytes('RGB', (800, 480), stream.read(), 'raw', 'BGRX')
image.transpose(Image.Transpose.ROTATE_180).save(path.removesuffix('.bgra.gz') + '.png')
PY
        rm "$file"
    done
fi
exit "$status"
