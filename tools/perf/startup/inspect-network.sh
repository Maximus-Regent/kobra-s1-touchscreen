#!/bin/sh
# Read-only diagnostics for the stock WLAN takeover gate. Never prints credentials.
command -v wpa_cli || true
wpa_cli -i wlan0 status 2>/dev/null | awk -F= '$1 == "wpa_state" {print}'
wpa_cli -i wlan0 list_networks 2>/dev/null | awk -F '\t' '
    $1 ~ /^[0-9]+$/ {all++; if ($NF !~ /\[DISABLED\]/) enabled++}
    END {printf "networks=%d enabled=%d\n", all, enabled}'
ps | awk '$5 ~ /(^|\/)(K3SysUi|wpa_supplicant|udhcpc)$/ {print $1, $4, $5}' |
while read -r pid state command; do
    printf 'pid=%s process=%s ps_state=%s ' "$pid" "$command" "$state"
    awk '/^PPid:/ {print $1, $2}' "/proc/$pid/status" 2>/dev/null
    readlink "/proc/$pid/cwd"
    case "$command" in
        *wpa_supplicant)
            tr '\000' '\n' < "/proc/$pid/cmdline" | awk 'next_is_path {print "config=" $0; exit} $0 == "-c" {next_is_path=1}'
            ;;
    esac
done
for dir in /var/run/wpa_supplicant /tmp/wpa_supplicant /run/wpa_supplicant; do
    [ ! -S "$dir/wlan0" ] || printf 'control socket %s/wlan0\n' "$dir"
done
