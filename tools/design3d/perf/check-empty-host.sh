#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 check-empty-patches.py
export KOBRA_HOST_ASSETS="$PWD/empty-next/packed-fixture"
export KOBRA_HOST_HERO_SOURCE="$(cd .. && pwd)"
for count in one two; do
    export KOBRA_HOST_OUT="$PWD/empty-next/host-$count"
    if [[ $count == one ]]; then export KOBRA_HOST_SLOT_COLORS=F2F2EE,9EA6B4,212721,-
    else export KOBRA_HOST_SLOT_COLORS=-,9EA6B4,-,0086D6; fi
    /home/z/venv-design/bin/python check-tint-host.py
done
