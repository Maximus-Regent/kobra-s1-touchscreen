#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
base=${1:?Provide an existing integration stack app path}
mkdir -p .build
work=$(mktemp -d .build/read-stack.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
cp -a "$base"/. "$work/"
for layer in PATCH-INTEG.diff PATCH-INTEG-DELTA.diff PATCH-INTEG-FIXES-DELTA.diff; do
    printf '\nChecking %s\n' "$layer"
    patch --batch --fuzz=0 -p1 -d "$work" < "$layer"
done
