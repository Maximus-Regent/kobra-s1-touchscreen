#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
destination=${1:?Choose a fresh private destination}
base=../../integ/stack/L8-pre-kms/app
(cd "$base" && sha256sum --quiet -c ../SHA256SUMS)
mkdir "$destination"
cp -a "$base"/. "$destination/"
patch -s --fuzz=0 -p1 -d "$destination" < ../kms-tune/PATCH-INTEG.diff
