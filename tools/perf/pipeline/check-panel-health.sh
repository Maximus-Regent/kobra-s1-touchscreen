#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    echo uptime; cat /proc/uptime
    echo lock; cat /tmp/panel.lock/owner 2>/dev/null || true
    echo queue; cat /tmp/panel.next 2>/dev/null || true
    echo screen-processes; ps | grep -E "K3SysUi|kobra-ui.sh|python main.py|wpa_supplicant" | grep -v grep || true
    echo app-pids; ls /tmp/kobra-ui*.pid 2>/dev/null || true
    echo normal-app-log
    grep -E "screen restart requested|app exited|taking over the screen|screen stays in charge|restarting once" /tmp/kobra-ui.out 2>/dev/null | tail -n 8 || true
'
