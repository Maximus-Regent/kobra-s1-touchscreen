#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
src=$(realpath "${1:?App prefix with Printmode}")
stage=${2:?Private stage name}
mkdir "$stage-base" "$stage-candidate"
for arm in "$stage-base" "$stage-candidate"; do
    cp "$src"/*.py "$src"/*.sh "$arm/"
    for item in assets fonts hero boot-assets startup.raw stopped.bmp ui_transition_rows.c hero_tint_worker; do
        if [[ -e $src/$item ]]; then ln -s "$src/$item" "$arm/$item"; fi
    done
done
