#!/usr/bin/env bash
# Run the real UI/FX60 loop over the existing DRM, evdev and proxy stand-ins.
set -euo pipefail
cd "$(dirname -- "$0")"
track=$PWD
fx=$(realpath ../fx60-rga)
base=$(realpath "${1:?Integrated app before budget delta}")
candidate=$(realpath "${2:?Integrated app with budget delta}")
stage=$(mktemp -d /tmp/budget-route.XXXXXX)
trap 'rm -r -- "$stage"' EXIT
python=/home/z/venv-design/bin/python
export PYTHONDONTWRITEBYTECODE=1 MALLOC_ARENA_MAX=1 KOBRA_HERO_TINT_WORKER=0
export FX60_HOST_VALIDATE_NAV=1
for arm in base candidate; do
    run=$stage/$arm
    mkdir -p "$run/candidate" "$run/host-neon/candidate/artifacts"
    tar -xf "$fx/.build/joint-l9-design-cut-host.tar" -C "$run" ./tools ./compare-pipelines ./fade-only
    if [[ $arm == base ]]; then app=$base; else app=$candidate; fi
    cp -a "$app"/*.py "$run/candidate/"
    for asset in assets fonts hero boot-assets stopped.bmp startup.raw; do
        ln -s "$app/$asset" "$run/candidate/$asset"
    done
    cc -O3 -shared -fPIC "$app/ui_transition_rows.c" \
        -o "$run/host-neon/candidate/artifacts/ui_transition.so"
    python3 - "$fx/check-joint-boot.py" "$run/budget-app.py" "$track/pressure-route.py" <<'PY'
from pathlib import Path
import sys

source, target, driver = map(Path, sys.argv[1:])
code = source.read_text()
for needle, replacement in (
    ('def stop_after_ready():', driver.read_text() + '\n\ndef stop_after_ready():'),
    ("            if controls_delay is not None:\n                controls_replay(panel)",
     "            if 'budget' in os.environ:\n                pressure_route(panel)\n"
     "            elif controls_delay is not None:\n                controls_replay(panel)"),
    ('if interactive and controls_delay is None and not expect_cut:',
     "if 'budget' not in os.environ and interactive and controls_delay is None and not expect_cut:"),
):
    assert code.count(needle) == 1, needle
    code = code.replace(needle, replacement)
target.write_text(code)
PY
    budget=$arm "$python" -I "$run/budget-app.py" "$run" /home/z/design-host/pylv \
        "$app/assets/lucide-sub.ttf" candidate slide "$fx/../instant-nav/build/host"
done
