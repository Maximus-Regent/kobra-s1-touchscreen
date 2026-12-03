#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
remote=(ssh -o ConnectTimeout=5 kobra)
run=/useremain/tmp/bootscreen
if [[ ${1:-} == wait ]]; then
    while :; do
        if ! status=$("${remote[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next'); then
            echo 'Cannot read the printer FIFO; check with the lead.' >&2
            exit 1
        fi
        if [[ $status != *$'\n'* && $status == 'bootscreen '* ]]; then
            "${remote[@]}" sh -s <<'REMOTE'
set -e
lock=/tmp/panel.lock
queue=/tmp/panel.next
ps | awk '$5 ~ /(^|\/)K3SysUi$/ && $4 ~ /^T/ {ok=1} END {exit !ok}'
[ "$(awk '$1=="MemAvailable:" {print $2}' /proc/meminfo)" -gt 65536 ]
mkdir "$lock"
trap 'rm -rf "$lock"' EXIT
printf "bootscreen %s\n" "$(date +%s)" > "$lock/owner"
[ "$(awk 'NR==1 {print $1}' "$queue")" = bootscreen ]
sed -i 1d "$queue"
[ -s "$queue" ] || rm -f "$queue"
mkdir -p /useremain/tmp/bootscreen/boot-assets /tmp/bootscreen
trap - EXIT
REMOTE
            break
        fi
        sleep 45
    done
    release_lock() {
        "${remote[@]}" sh -s <<'REMOTE'
if [ "$(awk 'NR==1 {print $1}' /tmp/panel.lock/owner 2>/dev/null)" = bootscreen ]; then
    rm -rf /tmp/panel.lock
fi
REMOTE
    }
    trap release_lock EXIT
    scp -q boot-player panel-verify.sh check-scanout.py hero_layout.py ../../review/pipeline/rp.py "kobra:$run/"
    scp -q assets/{hero.index,hero.raw,hero.damage,status.raw,pulse.raw,ssid.raw,startup.raw} "kobra:$run/boot-assets/"
    "${remote[@]}" "cd '$run' && chmod +x boot-player && rm -f result"
    # The remote session owns restoration and lock release once it starts.
    trap - EXIT
    "${remote[@]}" "cd '$run' && timeout -t 240 sh panel-verify.sh > session.log 2>&1"
    exit
fi
if [[ ${1:-} == collect ]]; then
    mkdir -p panel-vsync
    "${remote[@]}" sh -s <<'REMOTE' | tar -xf - -C panel-vsync/
set -e
cd /useremain/tmp/bootscreen
set -- result session.log
for file in measure.tsv hz player.log player-trace.log scanout.json sampler.log handoff.txt handoff.status *.raw; do
    if [ -f "$file" ]; then set -- "$@" "$file"; fi
done
tar -cf - "$@"
REMOTE
    cat panel-vsync/result panel-vsync/session.log
    python3 - <<'PY'
from pathlib import Path
from PIL import Image
for source in Path('panel-vsync').glob('*.raw'):
    data = source.read_bytes()
    if len(data) != 800 * 480 * 4:
        raise ValueError(f'{source} has an unexpected framebuffer size')
    img = Image.frombytes('RGB', (800, 480), data, 'raw', 'BGRX')
    img.transpose(Image.Transpose.ROTATE_180).save(source.with_suffix('.png'))
PY
    exit
fi
echo "usage: $0 wait|collect" >&2
exit 2
