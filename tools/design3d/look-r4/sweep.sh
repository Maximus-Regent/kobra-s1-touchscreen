#!/bin/bash
# Review r4 B-3 look sweep: feed tube clarity, accent level and apparent strand size, at f000 + f036.
# usage: sweep.sh NAME "extra render_turntable args" [frames]
set -uo pipefail
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
here="C:/Users/<user>/kobra-s1/scratch/design3d/look-r4"
bl="C:/Users/<user>/kobra-s1/project/model3d/blender"
name=$1; extra=$2; frames=${3:-0,36}
out="$here/$name"
mkdir -p "$out"
start=$(date +%s)
# shellcheck disable=SC2086
"$B" -b -P "$bl/render_turntable.py" -- --frames "$frames" --keep-hi --samples ${SAMPLES:-64} --mask-samples 48 --out "$out" $extra \
    > "$out/render.log" 2>&1
echo "$name rc=$? $(( $(date +%s) - start ))s" | tee -a "$here/sweep.log"
grep "^\[fil\]" "$out/render.log" | tee -a "$here/sweep.log"
