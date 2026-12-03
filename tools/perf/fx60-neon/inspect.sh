#!/bin/bash
set -euo pipefail
ssh -T kobra 'sh -s' <<'EOF'
hostname
date +%s
printf 'Waiting\n'
cat /tmp/panel.next 2>/dev/null || :
printf 'Owner\n'
cat /tmp/panel.lock/owner 2>/dev/null || :
grep MemAvailable /proc/meminfo
ps | grep -E "K3SysUi|gklib|mjpg_streamer|python main.py" | grep -v grep
cat /sys/class/graphics/fb0/virtual_size /sys/class/graphics/fb0/stride
python -c 'import json,urllib.request; print(json.load(urllib.request.urlopen("http://127.0.0.1:7125/printer/objects/query?print_stats",timeout=3))["result"]["status"]["print_stats"]["state"])'
EOF
