#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply the retest name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
flash=/useremain/tmp/fx60-rga/retest-$name
out=results/$name/printer
mkdir -p "$out"
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=7 kobra)
"${ssh_cmd[@]}" "ls -la '$flash'"
for file in session kernel-before kernel-after interrupts-before interrupts-copy-probe interrupts-after cma-resident memory stop restore normal; do
    if "${ssh_cmd[@]}" "cd '$flash' && test -f '$file.log' && cat '$file.log'" >"$out/$file.next"; then
        mv "$out/$file.next" "$out/$file.log"
    else
        rm -f "$out/$file.next"
    fi
done
test -s "$out/kernel-after.log" && test -s "$out/interrupts-after.log"
