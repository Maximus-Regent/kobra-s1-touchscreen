#!/bin/sh
# This file is sent as script input for the one reservation attempt at FIFO head.
set -eu
lock=$1 queue=$2 temp=$3 kind=$4 ticket=$5
track=design3d
owner="$track $(date +%s)"

retry() {
    echo "$*" >&2
    exit 75
}

if [ -r "$temp/ace-filament-last-release" ]; then
    read -r last < "$temp/ace-filament-last-release" || last=
    case "$last" in
        ''|*[!0-9]*) echo 'Ignoring invalid release timestamp' >&2 ;;
        *)
            now=${owner##* }
            age=$((now - last))
            if [ "$age" -lt 0 ]; then
                echo "Ignoring future release timestamp (age ${age}s)" >&2
            elif [ "$age" -lt 180 ]; then
                retry "Cooldown active (release age ${age}s)"
            fi ;;
    esac
fi
IFS= read -r head < "$queue" || retry 'FIFO head is unavailable'
[ "$head" = "$ticket" ] || retry "FIFO head '$head' does not match our ticket '$ticket'"
if [ "$kind" = dry ]; then
    parent=${temp%/track}
    test -f "$parent/K3SysUi"
    meminfo="$parent/meminfo"
else
    if ! ps | awk '$5 ~ /(^|\/)K3SysUi$/ && $4 !~ /^Z/ {found=1} END {exit !found}'; then
        echo 'K3SysUi is missing. Stop and notify the lead.' >&2
        exit 1
    fi
    meminfo=/proc/meminfo
fi
available=$(awk '/^MemAvailable:/ {print $2; exit}' "$meminfo")
[ "${available:-0}" -gt 61440 ] || retry "MemAvailable ${available:-unknown} kB is below the reservation floor"
if ! mkdir "$lock" 2>/dev/null; then
    if [ -d "$lock" ] && [ ! -f "$lock/owner" ]; then
        retry 'lock dir present but no owner file'
    fi
    retry 'Could not create panel lock directory'
fi
trap 'rm -f "$lock/owner"; rmdir "$lock"' EXIT
trap 'exit 130' HUP INT TERM
printf '%s\n' "$owner" > "$lock/owner"
IFS= read -r head < "$queue" || retry 'FIFO head disappeared while claiming lock'
[ "$head" = "$ticket" ] || retry "FIFO head '$head' changed while claiming ticket '$ticket'"
sed -i '1d' "$queue"
# An empty FIFO file is harmless and avoids racing a concurrent append.
trap - EXIT HUP INT TERM
printf '%s\n' "$owner"
