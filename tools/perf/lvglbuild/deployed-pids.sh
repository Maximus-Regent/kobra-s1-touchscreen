#!/bin/sh
# Print only the deployed app's Python processes, regardless of its PID file.
deployed=$1
ps | awk '/[p]ython(3([.][0-9]+)?)? main[.]py([[:space:]]|$)/ {print $1}' |
    while read -r candidate; do
        if [ "$(readlink "/proc/$candidate/cwd" 2>/dev/null)" = "$deployed" ]; then
            printf '%s\n' "$candidate"
        fi
    done
