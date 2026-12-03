#!/bin/bash
set -eu
cd "$(dirname "$0")"
test -f ../../integ/READY
test -f ../../integ/app/queued_pointer.py
test ! -e stock-evdev-base
test ! -e stock-evdev-app
mv base stock-evdev-base
mv app stock-evdev-app
mkdir base app
cp -a ../../integ/app/. base/
cp -a base/. app/
cp stock-evdev-app/{touch_gesture,ui_motion}.py app/
cp stock-evdev-app/main.py app/
git merge-file -L touch-feel -L previous-ready -L ordered-evdev app/main.py stock-evdev-base/main.py base/main.py
