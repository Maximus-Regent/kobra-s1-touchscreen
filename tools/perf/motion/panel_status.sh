#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    printf "Lock: "
    cat /tmp/panel.lock/owner 2>/dev/null || true
    printf "Reservation: "
    cat /tmp/panel.next 2>/dev/null || true
    printf "Clock: "
    date +%s
    p=$(cat /tmp/kobra-ui-app.pid 2>/dev/null) && readlink "/proc/$p/cwd" || true
    if [ ! -f /tmp/kobra-ui-app.pid ]; then
        printf "Supervisor: "
        p=$(cat /tmp/kobra-ui.pid 2>/dev/null) && tr "\000" " " < "/proc/$p/cmdline" || true
        printf "\n"
        tail -n 8 /tmp/kobra-ui.out 2>/dev/null || true
    fi
    free -m
    grep -E "^(MemAvailable|Shmem):" /proc/meminfo
    wget -q -T 3 -O - "http://127.0.0.1:7125/printer/objects/query?print_stats=state"
    case "$(cat /tmp/panel.lock/owner 2>/dev/null)" in
        motion\ *)
            for name in fake probe; do
                p=$(cat "/tmp/motion/$name.pid" 2>/dev/null) || continue
                printf "%s process: " "$name"
                tr "\000" " " < "/proc/$p/cmdline" || true
                printf "\n"
            done
            cat /tmp/motion/fake.out 2>/dev/null || true
            wget -q -T 2 -O - http://127.0.0.1:7199/motion-ready || true
            ;;
    esac
'
ps -eo pid,args | awk '$2 == "bash" && $3 ~ /\/motion\/panel_session\.sh$/ {print}'
