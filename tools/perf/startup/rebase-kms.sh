#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
mkdir -p kms-base kms-candidate
cp -p ../../integ/app/*.py ../../integ/app/{app,kobra-ui}.sh kms-base/
cp -p kms-base/*.{py,sh} kms-candidate/
cp -p PATCH-INTEG.diff PATCH-INTEG-FBDEV-R2.diff
(cd kms-candidate && git apply --reject ../PATCH-INTEG-FBDEV-R2.diff) || true
