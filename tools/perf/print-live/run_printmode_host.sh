#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
work=$(realpath -- "${1:?Pass the staging directory from stage_printmode.sh}")
icons=$(realpath ../../design/assets/src-fonts/MaterialIcons-Regular.ttf)
if [[ $# == 2 ]]; then
    exec > "$2" 2>&1
fi
run() {
    sudo -n env PRINT_LIVE_HOST_ICONS="$icons" /home/z/venv-design/bin/python -I -B "$work/unpacked/check_printmode.py" "$1"
}
sha256sum "$work/PATCH-PRINTMODE.diff" "$work/test-app.tgz"
run policy
run baseline
run candidate
