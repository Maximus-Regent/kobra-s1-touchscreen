#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
library=$(mktemp /home/z/memory-libc.XXXXXX)
trap 'rm -f -- "$library"' EXIT
scp -q -o BatchMode=yes -o ConnectTimeout=6 \
    kobra:/useremain/rinkhals/.current/lib/libuClibc-1.0.44.so "$library"
readelf -h "$library" | awk '/Class:|Machine:/'
readelf -Ws "$library" |
    awk '$8 ~ /^(gnu_get_libc_version|mallinfo2?|mallopt|malloc_trim|__malloc_trim)$/ {print $8, $4, $7}'
