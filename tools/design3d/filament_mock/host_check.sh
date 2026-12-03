#!/usr/bin/env bash
# Benchmark in WSL's native filesystem and check the captured framebuffer pixels.
set -euo pipefail
track=$(cd "$(dirname "$0")" && pwd)
app=$track/../proto_fil
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cp "$app/ace_widget.py" "$work/"
mkdir "$work/assets"
cp -R "$app/assets/ace" "$work/assets/"
export PYTHONDONTWRITEBYTECODE=1
/home/z/venv-design/bin/python "$track/check_widget.py" host "$work" "$track/host"
python3 "$track/bench_python.py" "$work/assets/ace" "$track/host"
python3 "$track/verify_pixels.py" host "$track/host"
