#!/usr/bin/env bash
# Rebuild the Kobra S1 model and every deliverable from scratch.
#   ./build_all.sh            # everything (the 72-angle turntable is the longest step)
#   ./build_all.sh quick      # model + 4 device frames + ACE + stills + sheet at low samples (smoke test)
# Deliverables: device/kobra_printer (the Home hero: the S1 alone + loaded-filament layers) and device/ace
# (the ACE Pro still for the Filament screen).  The earlier combo hero: render_turntable.py --layout combo.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
WIN_BLENDER="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
WIN_CHROME="C:/Program Files/Google/Chrome/Application/chrome.exe"
B=${BLENDER:-blender}
CH=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
if [[ -z ${BLENDER:-} && -x $WIN_BLENDER ]]; then B=$WIN_BLENDER; fi
if [[ -z ${CHROME:-} && -x $WIN_CHROME ]]; then CH=$WIN_CHROME; fi

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    # Blender's Python starts Chrome directly, outside Git Bash's path conversion.
    export CHROME="$(cygpath -w "$CH")"
    SHOT_DIR="$(cygpath -w "$PWD/renders")"
    CMP_DIR="$(cygpath -m "$PWD/renders/wip/cmp_v2")"
    MOCKUP_URL="file:///$(cygpath -m "$PWD/mockup/home-v8.html")"
    export MSYS2_ARG_CONV_EXCL='*'
    ;;
  *)
    export CHROME="$CH"
    SHOT_DIR="$PWD/renders"
    CMP_DIR="$PWD/renders/wip/cmp_v2"
    MOCKUP_URL="file://$PWD/mockup/home-v8.html"
    ;;
esac
M=${1:-full}
Q=$([[ $M == quick ]] && echo 1 || echo 0)

echo "== 1/7 build .blend (modules + rig + look-dev v2)"
"$B" -b --python-exit-code 1 -P blender/build_kobra.py >/dev/null

echo "== 2/7 Home hero masters: the S1 alone, 72 frames x light on/off + filament and display layers (4x supersampled)"
if [[ $Q == 1 ]]; then
  "$B" -b --python-exit-code 1 -P blender/render_turntable.py -- --frames 0,9,18,36 --samples 64 --mask-samples 48 >/dev/null
else
  "$B" -b --python-exit-code 1 -P blender/render_turntable.py -- >/dev/null
fi
rm -rf device/kobra_printer_master/_hi

echo "== 3/7 ACE Pro still for the Filament screen (base, slot masks, empty-bay runs, tray LEDs)"
if [[ $Q == 1 ]]; then
  "$B" -b --python-exit-code 1 -P blender/render_ace.py -- --ss 2 --samples 64 --mask-samples 48 >/dev/null
else
  "$B" -b --python-exit-code 1 -P blender/render_ace.py -- >/dev/null
fi

echo "== 4/7 6-bit ordered dither (the glass is RGB666), then pack for the panel (xrgb8888-zlib, a8-zlib, argb8888-zlib, bytes + pack_id) -> device/kobra_printer, device/ace"
"$B" -b --python-exit-code 1 --python blender/dither6.py -- --dir device/kobra_printer_master >/dev/null
"$B" -b --python-exit-code 1 --python blender/dither6.py -- --dir device/ace_master >/dev/null
"$B" -b --python-exit-code 1 --python blender/pack_device.py -- --src device/kobra_printer_master --dst device/kobra_printer >/dev/null
"$B" -b --python-exit-code 1 --python blender/pack_device.py -- --src device/ace_master --dst device/ace >/dev/null

echo "== 5/7 hero stills (the S1 alone, loaded filament in its true colour; 1x panel size, 2x, detail)"
"$B" -b --python-exit-code 1 -P blender/render_stills.py -- --samples $([[ $Q == 1 ]] && echo 96 || echo 384) >/dev/null

if compgen -G "refs/*/*.[jp][pn]g" >/dev/null; then
echo "== 6/7 comparison views + sheet (the full model vs the reference photos)"
"$B" -b --python-exit-code 1 -P blender/render_views.py -- --blend blender/kobra_s1_combo.blend    --views cmp_front,cmp_fr,cmp_fl_real,cmp_high,cmp_rear --res 1000 --ss 2    --samples $([[ $Q == 1 ]] && echo 64 || echo 256) --out "$CMP_DIR" >/dev/null
"$B" -b --python-exit-code 1 --python blender/compare.py -- --renders wip/cmp_v2 --out renders/comparison_sheet.png >/dev/null
else
  echo "== 6/7 skipped: put the reference photos in model3d/refs/ to build the comparison sheet"
fi

echo "== 7/7 runtime previews (exact LVGL 9 maths on the masters)"
"$B" -b --python-exit-code 1 --python blender/composite.py -- --dir device/kobra_printer_master --frame 0 --filament "#E53935" --out renders/printer_frame0_red_filament.png >/dev/null
"$B" -b --python-exit-code 1 --python blender/composite.py -- --dir device/kobra_printer_master --frame 0 --variant light_off --filament "#F2F2EE" --out renders/printer_frame0_off_white_filament.png >/dev/null
"$B" -b --python-exit-code 1 --python blender/composite.py -- --dir device/ace_master --colors "#F2F2EE,#9EA6B4,#212721,none" --led "1:#FFFFFF" --out renders/ace_owner_slots.png >/dev/null
du -sh device/kobra_printer_master device/kobra_printer device/ace_master device/ace
echo done
