#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
prefix=$(realpath "${1:?Frozen integration app directory}")
stage=${2:?Fresh name for private base and candidate}
delta=${3:?App-root budget patch}
shift 3
if [[ -d $stage-base || -d $stage-candidate ]]; then
    echo 'The output directories must be fresh.' >&2
    exit 1
fi
(cd "$prefix" && sha256sum --quiet --check ../SHA256SUMS)
bash prepare-host.sh "$prefix" "$stage-base"
bash prepare-host.sh "$PWD/$stage-base" "$stage-candidate"
for asset in hero boot-assets startup.raw stopped.bmp ui_transition_rows.c; do
    if [[ -e $prefix/$asset ]]; then
        ln -s "$prefix/$asset" "$stage-base/$asset"
        ln -s "$prefix/$asset" "$stage-candidate/$asset"
    fi
done
for layer in "$@"; do
    patch --batch --fuzz=0 -p1 -d "$stage-base" < "$layer"
    patch --batch --fuzz=0 -p1 -d "$stage-candidate" < "$layer"
done
patch --dry-run --batch --fuzz=0 -p1 -d "$stage-candidate" < "$delta"
patch --batch --fuzz=0 -p1 -d "$stage-candidate" < "$delta"
python3 - "$stage-candidate" <<'PY'
import ast
from pathlib import Path
import sys

for file in Path(sys.argv[1]).glob('*.py'):
    ast.parse(file.read_text(), filename=str(file))
PY
