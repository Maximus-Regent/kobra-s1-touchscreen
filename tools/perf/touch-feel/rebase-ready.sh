#!/bin/bash
set -eu
cd "$(dirname "$0")"
test -f ../../integ/READY
test -s PATCH.diff
test ! -e prototype-base
test ! -e prototype-app
mv base prototype-base
mv app prototype-app
mkdir base app
cp -a ../../integ/app/. base/
cp -a base/. app/
patch --fuzz=0 -d app -p1 <PATCH.diff
python3 export.py --final
