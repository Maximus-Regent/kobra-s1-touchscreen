#!/bin/bash
# Poll MemAvailable/lock/load every 20 s, independent of the bench's own health log.
for i in $(seq 1 400); do
  ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'echo "$(date +%s) $(cat /tmp/panel.lock/owner 2>/dev/null | tr " " ":") $(grep MemAvailable /proc/meminfo | tr -s " " | cut -d" " -f2) $(cut -d" " -f1-3 /proc/loadavg) $(head -1 /proc/stat)"' 2>&1
  sleep 20
done
