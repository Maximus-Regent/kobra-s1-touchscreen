#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
home=$PWD
build=$home/checks/tint-native
mkdir -p "$build"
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
    "$compiler" "$@" -std=c11 -O3 -Wall -Wextra -Werror -static -s -I . \
        "$home/hero_tint_worker.c" libz.a -o "$dest"
    file "$dest"
)

build_one gcc "$build/hero_tint_worker.host" zlib-host
build_one arm-linux-gnueabihf-gcc "$home/hero_tint_worker" zlib-arm \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard
