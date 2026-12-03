#!/bin/bash
set -eu
cd "$(dirname "$0")"
test -f ../../integ/READY
test -f ../../integ/app/kms_display.py
test ! -e ordered-evdev-base
test ! -e ordered-evdev-app
mv base ordered-evdev-base
mv app ordered-evdev-app
mkdir base app
cp -a ../../integ/app/. base/
cp -a base/. app/
cp ordered-evdev-app/touch_gesture.py app/
for name in main.py ui_motion.py queued_pointer.py; do
    cp "ordered-evdev-app/$name" "app/$name"
    git merge-file -L touch-feel -L ordered-evdev-base -L kms-ready \
        "app/$name" "ordered-evdev-base/$name" "base/$name"
done
python3 export.py --final
