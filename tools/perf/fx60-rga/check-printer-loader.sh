#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/loader
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra '
    for dir in /lib /useremain/rinkhals/.current/lib; do
        for lib in libc.so.0 ld-uClibc.so.1; do
            if test -e "$dir/$lib"; then ls -l "$dir/$lib"; fi
        done
    done
    test -e /useremain/rinkhals/.current/lib/libc.so.0 && test -e /useremain/rinkhals/.current/lib/ld-uClibc.so.1' |
    tee results/loader/printer-libraries.log
