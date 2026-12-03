#!/bin/bash
set -e
D=/home/z/kobra/scratch/design/assets/src-lucide
mkdir -p $D && cd $D
V=0.460.0
for f in font/lucide.ttf font/info.json LICENSE; do
  curl -sSfL -o $(basename $f) https://cdn.jsdelivr.net/npm/lucide-static@$V/$f || echo "fail $f"
done
ls -la
python3 -c "import fontTools; print('fonttools', fontTools.version)" 2>&1 || pip3 list 2>/dev/null | grep -i font
