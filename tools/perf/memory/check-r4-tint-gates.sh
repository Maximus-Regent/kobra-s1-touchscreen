#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
app=$(realpath "${1:-adaptive-r4-candidate}")
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
gcc -O2 "-DHERO_TINT_MEMINFO=\"$work/meminfo\"" "$app/hero_tint_worker.c" -lz -o "$work/worker"
signature=$(printf '%064d' 0)

check() {
    local available=$1 expected=$2 mode=$3
    printf 'MemAvailable: %d kB\n' "$available" > "$work/meminfo"
    if KOBRA_TINT_MIN_KIB="$mode" KOBRA_TINT_GROW_KIB=50176 \
       "$work/worker" "$work/cache" e53935 "$signature" 336 428 1 "$$" \
       </dev/null 2>"$work/error"; then
        return 1  # The empty plan must never produce a frame.
    fi
    grep -q "$expected" "$work/error"
    printf '%d KiB: %s\n' "$available" "$expected"
}

check 50175 'insufficient available memory' 45056
check 51712 'insufficient frame headroom' 45056
check 53248 'truncated frame plan' 45056
check 63488 'insufficient available memory' ''
