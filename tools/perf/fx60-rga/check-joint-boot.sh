#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Provide the staged archive name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
start=$PWD
sha256sum --check --status "results/$name/staged.sha256"
tmp=$(mktemp -d /tmp/fx60-joint-boot.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
tar -xf ".build/joint-$name.tar" -C "$tmp"
host_python=${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}
fx_mode=${2:-slide}
if [[ ${FX60_HOST_VALIDATE_NAV:-} == 1 ]]; then
    for arm in base candidate; do
        [[ -f $tmp/$arm/ui_transition_rows.c ]] || continue
        mkdir -p "$tmp/host-neon/$arm/artifacts"
        "${CC:-cc}" -O3 -fPIC -shared "$tmp/$arm/ui_transition_rows.c" \
            -o "$tmp/host-neon/$arm/artifacts/ui_transition.so"
    done
fi
for arm in base candidate; do
    "$host_python" -I "$start/check-joint-boot.py" "$tmp" "$HOME/design-host/pylv" \
        "$start/../../design/assets/src-fonts/MaterialIcons-Regular.ttf" "$arm" "$fx_mode" \
        "$start/../instant-nav/build/host"
done
