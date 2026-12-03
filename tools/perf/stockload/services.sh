#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes kobra 'sh -s' <<'SH'
base=/useremain/rinkhals/.current/home/rinkhals/apps
for n in 10-hostname-dns 25-mainsail 26-fluidd 30-mjpg-streamer 65-rinkhals-web; do
    echo "=== $n ==="
    ls "$base/$n"
    cat "$base/$n/app.sh" "$base/$n/app.json"
done
echo VIDEO_DEVICES
for n in video0 video1 video10 video11; do
    f="/sys/class/video4linux/$n/name"
    printf '%s ' "$f"; cat "$f"
done
echo PORTS
netstat -lntup 2>/dev/null | awk 'NR < 3 || /lighttpd|socat|mjpg|mdns|rinkhals-web|:7125|:7199|gkapi/'
echo MOONRAKER
wget -q -T 3 -O - http://127.0.0.1:7125/server/info | python -c 'import json,sys; d=json.load(sys.stdin)["result"]; print({k:d.get(k) for k in ("klippy_connected","klippy_state","components","failed_components","websocket_count")})'
echo CAMERA_PROCESS
for d in /proc/[0-9]*; do
    read -r name < "$d/comm" || continue
    case "$name" in
        mjpg_streamer) tr '\000' ' ' < "$d/cmdline"; echo; ls -l "$d/fd" | grep /dev/video || : ;;
    esac
done 2>/dev/null
SH
