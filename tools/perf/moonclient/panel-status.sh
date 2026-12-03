#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
  echo -n "Owner "; cat /tmp/panel.lock/owner 2>/dev/null || :
  dir=/useremain/tmp/moonclient/paired
  if [ -f "$dir/panel.jsonl" ]; then tail -n 4 "$dir/panel.jsonl"; fi
  if [ -s "$dir/panel.err" ]; then tail -n 12 "$dir/panel.err"; fi
  grep MemAvailable /proc/meminfo'
