#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
python=${HOTPATH_PYTHON:-$HOME/venv-design/bin/python}
if [[ ! -f gil_probe.so || gil_probe.c -nt gil_probe.so ]]; then
    cc -O2 -shared -fPIC $(python3-config --includes) gil_probe.c -o gil_probe.so
fi
args=("$@")
args[0]=$(realpath "${args[0]}")
exec "$python" -B profile_ui.py "${args[@]}" --probe gil_probe.so
