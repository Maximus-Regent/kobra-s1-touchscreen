#!/usr/bin/env bash
# Rebuild the Kobra S1 Combo model and every deliverable from scratch.
#   ./build_all.sh            # everything (~35-45 min on an M5 Pro)
#   ./build_all.sh quick      # model + hero stills + 4 device frames only (smoke test)
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
WIN_BLENDER="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
WIN_CHROME="C:/Program Files/Google/Chrome/Application/chrome.exe"
B=${BLENDER:-/opt/homebrew/bin/blender}
CH=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
if [[ -z ${BLENDER:-} && -x $WIN_BLENDER ]]; then B=$WIN_BLENDER; fi
if [[ -z ${CHROME:-} && -x $WIN_CHROME ]]; then CH=$WIN_CHROME; fi

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    # Blender's Python starts Chrome directly, outside Git Bash's path conversion.
    export CHROME="$(cygpath -w "$CH")"
    SHOT_DIR="$(cygpath -w "$PWD/renders")"
    MOCKUP_URL="file:///$(cygpath -m "$PWD/mockup/home-v8.html")"
    export MSYS2_ARG_CONV_EXCL='*'
    ;;
  *)
    export CHROME="$CH"
    SHOT_DIR="$PWD/renders"
    MOCKUP_URL="file://$PWD/mockup/home-v8.html"
    ;;
esac
M=${1:-full}

echo "== 1/6 build .blend"
"$B" -b -P blender/build_kobra.py >/dev/null

echo "== 2/6 device turntable (72 frames x light on/off + spool tint masks)"
if [[ $M == quick ]]; then
  "$B" -b -P blender/render_device.py -- --frames 0,9,18,36 --samples 96 >/dev/null
else
  "$B" -b -P blender/render_device.py -- --samples 192 --mask-samples 48 >/dev/null
fi
rm -rf device/kobra_combo/_tmp

echo "== 3/6 hero stills (1x panel size, 2x, detail)"
"$B" -b -P blender/render_heroes.py -- --samples $([[ $M == quick ]] && echo 96 || echo 384) >/dev/null

echo "== 4/6 comparison views + sheet"
"$B" -b -P blender/render_views.py -- --blend blender/kobra_s1_combo.blend \
   --views cmp_front,cmp_fr,cmp_fl_real,cmp_high,cmp_rear --res 1000 --samples 128 \
   --out renders/wip/cmp_final >/dev/null
"$B" -b --python blender/compare.py -- --renders wip/cmp_final --out renders/comparison_sheet.png >/dev/null

echo "== 5/6 composited previews (runtime tint emulation)"
"$B" -b --python blender/composite.py -- --frame 0 --out mockup/hero_frame.png >/dev/null
"$B" -b --python blender/composite.py -- --frame 0 --variant light_off --out mockup/hero_frame_off.png >/dev/null

echo "== 6/6 Home-screen mockup"
for v in on off; do
  H1=$([[ $v == on ]] && echo hero_frame.png || echo hero_frame_off.png)
  H2=$([[ $v == on ]] && echo ../renders/hero_front_right_2x.png || echo ../renders/hero_front_right_light_off_2x.png)
  "$CH" --headless=new --disable-gpu --hide-scrollbars --window-size=800,480 --force-device-scale-factor=1 \
    --virtual-time-budget=4000 --screenshot="$SHOT_DIR/home_mockup_light_$v.png" \
    "$MOCKUP_URL?light=$v&hero=$H1" 2>/dev/null
  # 2x for judging on a Retina screen: same layout, the 2x hero still (identical camera) in the hero slot
  "$CH" --headless=new --disable-gpu --hide-scrollbars --window-size=800,480 --force-device-scale-factor=2 \
    --virtual-time-budget=4000 --screenshot="$SHOT_DIR/home_mockup_light_${v}@2x.png" \
    "$MOCKUP_URL?light=$v&hero=$H2" 2>/dev/null
done
du -sh device/kobra_combo
echo done
