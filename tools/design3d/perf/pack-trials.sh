#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source_dir=../../project/model3d/device/kobra_combo
for fmt in png xrgb8888 rgb888 rgb565 xrgb8888-zlib rgb565-zlib; do
    python3 tools/pack_frames.py "$source_dir" "perf/packs/$fmt" --format "$fmt" --mask-format a8 --pad 320 428 --trial
done
python3 tools/pack_frames.py "$source_dir" perf/packs/argb-masks --format xrgb8888-zlib --mask-format argb8888 --pad 320 428 --trial
du -sm perf/packs/*
