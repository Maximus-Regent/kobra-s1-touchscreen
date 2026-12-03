#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
home=$PWD
track=$(realpath ../..)
scratch=$(dirname "$track")
workspace=$(dirname "$scratch")
stack=$scratch/integ/stack/L8-pre-kms/app
pack=$workspace/project/model3d/device/kobra_printer
host_python=/home/z/venv-design/bin/python
out=${KOBRA_HOST_CHECK_OUT:-$home/checks}
mkdir -p "$out/reference" "$out/offline/perf"

# The reference app exists only to reuse the measured design-base pixel harness.
python3 - "$track/integrated/main.py" "$stack/main.py" "$out/reference/main.py" <<'PY'
import ast
from pathlib import Path
import sys

design, stack, dest = map(Path, sys.argv[1:])
source = design.read_text()
stack_source = stack.read_text()
names = {'widget_event', 'delete_widgets', 'release_widget_refs'}
functions = [ast.get_source_segment(stack_source, node) for node in ast.parse(stack_source).body
             if isinstance(node, ast.FunctionDef) and node.name in names]
assert len(functions) == len(names)
constructor = 'self.hero_can_animate, self.guard, is_printing=self.printing)'
assert source.count(constructor) == 1
source = source.replace(constructor, '''self.hero_can_animate, self.guard, is_printing=self.printing,
                             widget_event=widget_event, delete_widgets=delete_widgets)''')
dest.write_text(source + '\n_retired_widgets = []\n\n' + '\n\n'.join(functions) + '\n')
PY
cp "$track/integrated/ace_widget.py" "$out/reference/"
cp "$track/perf/check-motion.py" "$track/perf/check-tint-worker.py" "$out/offline/perf/"
for file in hero3d.py hero_tint.py hero_layout.py; do ln -sfn "$home/$file" "$out/offline/$file"; done
ln -sfn "$home/hero_tint_worker.c" "$out/offline/hero_tint_worker.c"
export PYTHONPATH=$stack PYTHONDONTWRITEBYTECODE=1
python3 "$out/offline/perf/check-motion.py"
python3 "$out/offline/perf/check-tint-worker.py"
PYTHONPATH="/home/z/design-host/pylv:$PYTHONPATH" "$host_python" "$home/check-retained.py"

for colour in FFFFFF E53935; do
    KOBRA_HERO_INTRO=reveal KOBRA_HOST_HERO_SOURCE="$home" KOBRA_HOST_ASSETS="$pack" \
        KOBRA_HOST_FILAMENT="$colour" KOBRA_HOST_APP="$out/reference/main.py" \
        KOBRA_HOST_APP_ASSETS="$scratch/design/app/assets" KOBRA_HOST_OUT="$out/$colour" \
        "$host_python" "$track/perf/check-tint-host.py"
done

python3 - "$track" "$pack" "$out" <<'PY'
import json
from pathlib import Path
import sys

from PIL import Image, ImageChops

track, pack, out = map(Path, sys.argv[1:])
sys.path.insert(0, str(track / 'tools'))
from heroimg import expected

manifest = json.loads((pack / 'manifest.json').read_text())
master = pack / manifest['packed_from']
width, height = manifest['width'], manifest['height']
coords = (104, 52, 104 + width, 52 + height)
for colour in ('FFFFFF', 'E53935'):
    for light in ('on', 'off'):
        ref = Image.fromarray(expected(master, 0, f'light_{light}', filament=int(colour, 16)))
        for path in ('live', 'cached'):
            with Image.open(out / colour / f'{path}-{light}-f000.png') as shot:
                assert not ImageChops.difference(shot.crop(coords), ref).getbbox(), (colour, light, path)
print('All eight loaded frame-zero host comparisons match the v2 master reference.')
PY
