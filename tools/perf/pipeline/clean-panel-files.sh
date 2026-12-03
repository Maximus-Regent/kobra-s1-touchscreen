#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    set -eu
    case "$(cat /tmp/panel.lock/owner 2>/dev/null || true)" in
        pipeline\ *|BROKEN\ pipeline\ *) exit 75 ;;
    esac
    if grep -q "^pipeline " /tmp/panel.next 2>/dev/null; then exit 75; fi
    for process in /proc/[0-9]*; do
        case "$(readlink "$process/cwd" 2>/dev/null || true)" in
            /tmp/pipeline|/tmp/pipeline/*|/useremain/tmp/pipeline|/useremain/tmp/pipeline/*) exit 75 ;;
        esac
    done
    [ ! -L /tmp/pipeline ] && [ ! -L /useremain/tmp/pipeline ]
    exec nice -n 19 rm -rf -- /tmp/pipeline /useremain/tmp/pipeline
'
