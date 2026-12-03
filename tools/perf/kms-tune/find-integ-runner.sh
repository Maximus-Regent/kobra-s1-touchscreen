#!/bin/bash
set -eu
cd "$(dirname "$0")"
find ../../integ -maxdepth 4 -type f \( -iname '*panel*.py' -o -iname '*runner*.py' \) -print |
    while IFS= read -r file; do
        grep -n -A9 -B2 'deadline = super().tick()' "$file" && echo "$file" || :
    done
head -80 ../idle/PATCH-COMPAT-DELTA.diff
