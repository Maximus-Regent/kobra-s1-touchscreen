#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
  cat /tmp/panel.lock/owner 2>/dev/null || :
  stock=$(ps | awk '"'"'$5 == "./K3SysUi" && $4 ~ /^T/ { print $1 }'"'"')
  if [ -n "$stock" ]; then
    python -B /useremain/tmp/moonclient/paired/panel_state.py normal "$stock" 2>&1 || :
  fi
  ps | grep -E "[p]ython.*main.py|[k]obra-ui.sh|[K]3SysUi"
  for pfile in /tmp/kobra-ui.pid /tmp/kobra-ui-app.pid; do
    if read -r pid < "$pfile"; then
      printf "pidfile %s PID %s cwd: " "$pfile" "$pid"
      readlink "/proc/$pid/cwd" || :
      tr "\000" " " < "/proc/$pid/cmdline" || :
      printf "\n"
    fi
  done'
