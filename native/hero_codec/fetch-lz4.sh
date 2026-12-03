#!/usr/bin/env bash
# Print the path to the checksum-verified LZ4 block codec source.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
build=$here/build
archive=$build/lz4-v1.10.0.tar.gz
mkdir -p "$build"
if [[ ! -f $archive ]]; then
    curl -fsSLo "$archive.tmp" https://codeload.github.com/lz4/lz4/tar.gz/refs/tags/v1.10.0
    mv "$archive.tmp" "$archive"
fi
printf '%s  %s\n' 537512904744b35e232912055ccf8ec66d768639ff3abe5788d90d792ec5f48b "$archive" |
    sha256sum -c >&2
if [[ ! -f $build/lz4-1.10.0/lib/lz4.c ]]; then
    tar -xzf "$archive" -C "$build" lz4-1.10.0/lib
fi
printf '%s\n' "$build/lz4-1.10.0/lib"
