#!/bin/bash
set -eu
cd "$(dirname "$0")"
layer=../../integ/stack/L8-pre-kms
grep -n -e first_mirror -e 'first.flip' -e scanout ../startup/verify-host.sh || :
sed -n '208,280p' "$layer/app/instant_nav.py"
sed -n '3220,3302p' "$layer/app/main.py"
sed -n '1,22p;100,165p' "$layer/app/kobra-ui.sh"
ls -l evidence/pair-kL6VPU
