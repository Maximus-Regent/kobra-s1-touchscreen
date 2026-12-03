#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
    ls -l /sys/kernel/debug/dri/0
    ls -l /sys/kernel/debug/dri/0/crtc-0 2>/dev/null || :
    ls -l /sys/kernel/debug/dri/0/ff990000.vop 2>/dev/null || :
    head -n 32 /sys/kernel/debug/dri/0/regs 2>/dev/null || :
    ls -l /sys/kernel/debug/dri/0/crtc-0/crc 2>/dev/null || :
'
