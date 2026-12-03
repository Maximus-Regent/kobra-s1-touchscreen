#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    if grep -qs "^fx60-kms " /tmp/panel.lock/owner; then
        printf "fx60-kms owns the panel; stop and restore the active run first.\n" >&2
        exit 1
    fi
    if [ -f /tmp/panel.next ]; then
        sed -i "/^fx60-kms /d" /tmp/panel.next
        if grep -q "^fx60-kms " /tmp/panel.next; then exit 1; fi
    fi
    printf "fx60-kms queue entry absent\n"
    rm -rf /useremain/tmp/fx60-kms /tmp/fx60-kms
    printf "fx60-kms test files removed\n"
'
