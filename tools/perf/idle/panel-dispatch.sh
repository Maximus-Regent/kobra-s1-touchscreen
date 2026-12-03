#!/bin/sh
set -eu
head=$(head -n1 /tmp/panel.next)
case "$head" in 'idle '*) ;; *) exit 75 ;; esac
ps | grep -q '[K]3SysUi' || exit 76
mkdir /tmp/panel.lock 2>/dev/null || exit 75
trap 'rm -rf /tmp/panel.lock' EXIT
echo "idle $(date +%s)" > /tmp/panel.lock/owner
sed -i 1d /tmp/panel.next
mkdir -p /useremain/tmp/idle /tmp/idle
cd /useremain/tmp/idle
tar -xf -
ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts base/fonts
ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts app/fonts
: > panel.jsonl
export PYTHONDONTWRITEBYTECODE=1
trap - EXIT
exec python panel_probe.py
