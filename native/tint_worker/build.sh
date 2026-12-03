#!/usr/bin/env bash
# Build app/hero_tint_worker: a static ARMv7 helper that pre-bakes filament-tinted hero frames
# in the background (bounded by a MemAvailable floor; exits if the app exits).
# Needs arm-linux-gnueabihf-gcc and gcc (host build for tests), and checksum-verified zlib and LZ4.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app}
build=$here/build
mkdir -p "$build"
lz4=$(bash "$here/../hero_codec/fetch-lz4.sh")
archive=$build/zlib-1.3.1.tar.gz
if [[ ! -f $archive ]]; then
    curl -fsSLo "$archive" https://zlib.net/fossils/zlib-1.3.1.tar.gz
fi
printf '%s  %s\n' 9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23 "$archive" | sha256sum -c

build_one() (
    compiler=$1
    dest=$2
    target=$3
    shift 3
    cd "$build"
    if [[ ! -d $target ]]; then
        mkdir "$target"
        tar -xzf "$archive" -C "$target" --strip-components=1
    fi
    cd "$target"
    CC="$compiler" CFLAGS="-O3 $*" ./configure --static
    make -j2 libz.a
    "$compiler" "$@" -std=c11 -O3 -Wall -Wextra -Werror -static -s -I . -I "$lz4" \
        "$here/hero_tint_worker.c" "$lz4/lz4.c" "$lz4/lz4hc.c" libz.a -o "$dest"
    file "$dest" 2>/dev/null || true
)

build_one gcc "$build/hero_tint_worker.host" zlib-host
build_one arm-linux-gnueabihf-gcc "$out/hero_tint_worker" zlib-arm \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard
chmod 0755 "$out/hero_tint_worker"
