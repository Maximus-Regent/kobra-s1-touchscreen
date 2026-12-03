#!/bin/bash
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'echo "queue:"; cat /tmp/panel.next 2>/dev/null; echo "lock:"; cat /tmp/panel.lock/owner 2>/dev/null; date +%s; cat /proc/uptime /proc/loadavg; grep MemAvailable /proc/meminfo; ps | grep -E "K3SysUi|main.py|fakemoon|scenarios|bench_app" | grep -v grep; ls /tmp; ls /useremain/tmp 2>/dev/null'
