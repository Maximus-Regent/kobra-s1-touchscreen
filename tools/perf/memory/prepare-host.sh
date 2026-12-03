#!/usr/bin/env bash
set -euo pipefail
track=$(cd -- "$(dirname -- "$0")" && pwd)
base=${1:-/home/z/kobra/scratch/integ/app}
name=${2:-prototype-base}
cd "$track"
mkdir -p "$name" results
cp "$base"/*.py "$base"/kobra-ui.sh "$base"/app.sh "$name/"
for dir in fonts assets artifacts; do
    if [[ -d $base/$dir ]]; then
        ln -sfn "$base/$dir" "$name/$dir"
    fi
done
sha256sum "$name"/*.py "$name"/*.sh > "results/$name.sha256"
