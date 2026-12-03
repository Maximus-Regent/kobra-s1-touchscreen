#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${1:?Supply the rebased workspace}
out=${2:-final-layer}
archive=${3:-}
[[ $work == .build/* ]]
if [[ $out == final-layer ]]; then test -s "$archive"; fi
mkdir "$out"
layers=(PATCH-INTEG.diff PATCH-INTEG-DELTA.diff PATCH-INTEG-FIXES-DELTA.diff)
test_tree=$(mktemp -d .build/final-layer-verify.XXXXXX)
trap 'rm -rf -- "$test_tree"' EXIT
cp -a "$work/new0/." "$test_tree/"

for ((i=0; i<${#layers[@]}; i++)); do
    layer=${layers[$i]}
    next=$((i + 1))
    mapfile -t files < <(sed -n 's/^+++ b\///p' "$layer")
    for file in "${files[@]}"; do
        prior=$work/new$i/$file
        label=a/$file
        if [[ ! -f $prior ]]; then prior=/dev/null; label=/dev/null; fi
        diff -u --label "$label" --label "b/$file" "$prior" "$work/new$next/$file" || [[ $? == 1 ]]
    done >"$out/$layer"
    patch -s --batch --fuzz=0 -p1 -d "$test_tree" <"$out/$layer"
    for file in "${files[@]}"; do
        cmp "$work/new$next/$file" "$test_tree/$file"
    done
done
files=("${layers[@]}")
if [[ -n $archive ]]; then
    mkdir "$out/artifacts"
    library=artifacts/ui_transition.so
    tar -xOf "$archive" "./candidate/$library" >"$out/$library"
    header=$(readelf -h "$out/$library")
    grep -q 'Class:.*ELF32' <<<"$header"
    grep -q 'Machine:.*ARM' <<<"$header"
    files+=("$library")
fi
(cd "$out" && sha256sum "${files[@]}" >SHA256SUMS)
