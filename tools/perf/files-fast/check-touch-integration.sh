#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
touch=$track/../touch-feel
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
sed '/^class FakeMoon:$/a\    cache_dir = "/tmp"\n    prefetch_file_metadata = lambda *args: None\n    file_metadata = lambda *args: None\n    def __init__(self, **kwargs):\n        pass' \
    "$touch/host_replay.py" > "$work/replay.py"
PYTHONPATH="$track/app:$touch:$HOME/design-host/pylv" \
    "$HOME/venv-design/bin/python" -B "$work/replay.py"
