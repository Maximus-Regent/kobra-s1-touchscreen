#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
archive=../rga/.reference/librga.a
arm-linux-gnueabihf-nm -C --defined-only "$archive" | grep -E '(imsetOpacity|imcomposite|improcess|imblend|global_alpha)'
arm-linux-gnueabihf-objdump -Cd "$archive" | awk '/^[0-9a-f]+ <imsetOpacity>:/ {on=1} on{print} on && !NF{on=0}'
