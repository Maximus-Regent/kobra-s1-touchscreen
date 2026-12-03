#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/design
for script in tools/{cap_r4,prepare-r4,host-r4,build-r4-assets}.sh; do
    bash -n "$script"
done
python3 -m py_compile app/{main,moon,thumbs,thumbs_lv}.py tools/r4_{fixture,scenarios}.py host/sim.py
python3 tools/apicheck.py app/main.py app/assets/icons/icons.json
python3 assets/icons/test_pack.py
python3 - <<'PY'
from pathlib import Path

from fontTools.ttLib import TTFont

for path in sorted(Path('assets/src-fonts').glob('Inter-*.ttf')):
    with TTFont(path) as font:
        assert 0x2212 in font.getBestCmap(), path
        print(f'{path.name}: U+2212 present')
PY
bash tools/mkpatch.sh
bash tools/checkpatch.sh
