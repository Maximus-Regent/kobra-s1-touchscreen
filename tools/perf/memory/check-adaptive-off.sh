#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
app=$(realpath "${1:?Adaptive app prefix}")
archive=$(realpath "${2:?Verified Printmode archive}")
run=$(mktemp -d /tmp/kobra-adaptive-off.XXXXXX)
echo "Fixture: $run"
tar -xf "$archive" -C "$run" ./tools ./check_printmode.py
sed -i 's/127\.0\.0\.23/127.0.0.86/' "$run/check_printmode.py"
sed -i '/^    app = ui.App()$/a\    app.pointer.monotonic_reports = True  # Host evdev supplies the replay timestamps.' "$run/check_printmode.py"
mkdir -p "$run/app" "$run/tools/artifacts"
cp "$app"/*.py "$run/app/"
for asset in assets fonts hero boot-assets stopped.bmp startup.raw; do
    ln -s "$app/$asset" "$run/app/$asset"
done
cc -O3 -fPIC -shared "$app/ui_transition_rows.c" -o "$run/tools/artifacts/ui_transition.so"
icons=$(realpath ../../design/assets/src-fonts/MaterialIcons-Regular.ttf)
sudo -n env KOBRA_ADAPTIVE_RAM=0 PRINT_LIVE_HOST_ICONS="$icons" \
    /home/z/venv-design/bin/python -I -B "$run/check_printmode.py" candidate
