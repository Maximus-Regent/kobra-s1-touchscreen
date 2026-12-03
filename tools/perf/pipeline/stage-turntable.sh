#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
source=/home/z/kobra/project/model3d/device/kobra_combo
mkdir -p turntable-assets
for format in argb8888 rgb888 rgb565; do
    python3 pack_turntable.py "$source/light_off" "turntable-assets/$format.raw" --format "$format"
done
remote=/useremain/tmp/pipeline/turntable
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra "mkdir -p '$remote'"
for format in argb8888 rgb888 rgb565; do
    local_pack="turntable-assets/$format.raw"
    bytes=$(stat -c %s "$local_pack")
    ssh kobra "
        set -eu
        staged=\$(mktemp '$remote/$format.raw.XXXXXX')
        trap 'rm -f -- \"\$staged\"' EXIT
        cat > \"\$staged\"
        test \"\$(wc -c < \"\$staged\")\" -eq '$bytes'
        mv -f -- \"\$staged\" '$remote/$format.raw'
    " < "$local_pack"
done
tar -cf - -C "$source" light_off | ssh kobra "tar -xf - -C '$remote'"
