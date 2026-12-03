#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Provide the staged prime-comparison archive}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
start=$PWD
sha256sum --check --status "results/$name/staged.sha256"
tmp=$(mktemp -d /tmp/fx60-joint-controls.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
tar -xf ".build/joint-$name.tar" -C "$tmp"
if [[ ! -f $tmp/fade-only ]]; then
    patch -s --fuzz=0 -p1 -d "$tmp/candidate" <PATCH-INTEG-FIXES-DELTA.diff
fi
mkdir -p "$tmp/host-neon/candidate/artifacts"
"${CC:-cc}" -O3 -fPIC -shared "$tmp/candidate/ui_transition_rows.c" \
    -o "$tmp/host-neon/candidate/artifacts/ui_transition.so"
host_python=${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}
for delay in 50 150 280; do
    FX60_HOST_VALIDATE_NAV=1 FX60_HOST_CONTROLS_DELAY=$delay "$host_python" -I \
        "$start/check-joint-boot.py" "$tmp" "$HOME/design-host/pylv" \
        "$start/../../design/assets/src-fonts/MaterialIcons-Regular.ttf" candidate slide "$start/../instant-nav/build/host"
done
