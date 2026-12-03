#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply the waiting session}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
test ! -s "results/$name/session.log"
script=/home/z/kobra/scratch/perf/fx60-rga/wait-joint.sh
mapfile -t pids < <(ps -eo pid=,args= | awk -v command="bash $script $name" '
    { pid=$1; sub(/^[[:space:]]*[0-9]+[[:space:]]+/, ""); if ($0==command) print pid }')
if [[ ${#pids[@]} == 1 ]]; then
    kill -TERM "${pids[0]}"
elif [[ ${#pids[@]} != 0 ]]; then
    echo 'Waiter identity ambiguous' >&2
    exit 1
fi
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra '
    case "$(cat /tmp/panel.lock/owner 2>/dev/null)" in *"fx60-rga "*) exit 1;; esac
    if [ -f /tmp/panel.next ]; then
        sed -i "/^fx60-rga /d" /tmp/panel.next
        [ -s /tmp/panel.next ] || rm -f /tmp/panel.next
    fi
'
printf 'Pulled only the fx60-rga FIFO entry\n'
