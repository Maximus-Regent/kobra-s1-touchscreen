#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ssh -o ConnectTimeout=5 kobra 'mkdir -p /tmp/design3d /useremain/tmp/design3d/packs'
scp -q bench_formats.py panel-session.sh kobra:/tmp/design3d/
if [[ ${1:-} != --staged ]]; then
    for pack in png xrgb8888 rgb888 rgb565 xrgb8888-zlib rgb565-zlib argb-masks; do
        tar -czf - -C packs "$pack" | ssh kobra 'tar -xzf - -C /useremain/tmp/design3d/packs'
    done
fi
mkdir -p formats
bash enqueue-panel.sh | tee -a formats/session.log
while :; do
    set +e
    ssh -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra 'sh /tmp/design3d/panel-session.sh formats' 2>&1 | tee -a formats/session.log
    result=${PIPESTATUS[0]}
    set -e
    [[ $result == 75 ]] || break
    sleep 30
done
if [[ $result != 0 ]]; then exit "$result"; fi
scp -q 'kobra:/useremain/tmp/design3d/results/*.log' 'kobra:/useremain/tmp/design3d/results/design3d-*.bgra.z' formats/
python3 panel_pixels.py formats
