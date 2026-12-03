#!/usr/bin/env bash
# Run on the WSL host. Reads the printer over SSH and writes nothing there.
set -euo pipefail

mode=${1:-watch}
host=${KOBRA_HOST:-kobra}
limit=${KOBRA_BOOT_TIMEOUT:-900}
[[ $mode == watch || $mode == snapshot ]] || { echo 'Usage: measure-boot.sh [watch|snapshot]' >&2; exit 2; }

snapshot() {
    ssh -o BatchMode=yes -o ConnectTimeout=2 -o ConnectionAttempts=1 "$host" sh -s <<'REMOTE'
boot_id=$(cat /proc/sys/kernel/random/boot_id) || exit 1
read -r uptime _ < /proc/uptime
printf 'BOOT %s uptime=%s btime=%s\n' "$boot_id" "$uptime" "$(awk '$1 == "btime" {print $2}' /proc/stat)"
hz=$(getconf CLK_TCK) || exit 1

ps | awk 'NR == 1 {next}
    $5 ~ /(^|\/)K3SysUi$/ {print $1, "stock-ui"; next}
    $5 ~ /(^|\/)wpa_supplicant$/ && / wlan0/ {print $1, "supplicant"; next}
    $5 ~ /(^|\/)udhcpc$/ && / wlan0/ {print $1, "dhcp"; next}
    $5 == "{kobra-ui.sh}" && $NF == "./kobra-ui.sh" {print $1, "supervisor"; next}
    $5 ~ /(^|\/)python[0-9.]*$/ && $(NF) == "main.py" {print $1, "python"}' |
while read -r pid role; do
    if [ "$role" = python ] || [ "$role" = supervisor ]; then
        cwd=$(readlink "/proc/$pid/cwd") || continue
        [ "$cwd" = /useremain/home/rinkhals/apps/90-kobra-ui ] || continue
    fi
    awk -v pid="$pid" -v role="$role" -v hz="$hz" '
        {sub(/^.*\) /, ""); printf "PROC %s pid=%s state=%s start=%.2f\n", role, pid, $1, $20 / hz}
    ' "/proc/$pid/stat" 2>/dev/null
done

if ifconfig wlan0 2>/dev/null | grep -q 'inet addr:'; then
    printf 'WLAN_IPV4 yes\n'
else
    printf 'WLAN_IPV4 no\n'
fi

for log in /tmp/rinkhals/rinkhals.log /tmp/rinkhals/K3SysUi.log /tmp/kobra-ui.out /tmp/kobra-ui.log; do
    [ -r "$log" ] || continue
    awk '
        /Starting 90-kobra-ui|Restarting Anycubic apps|Rinkhals started|dhcp_watchdog: starting udhcpc on wlan0/ {print; next}
        /Successfully initialized wpa_supplicant/ {print "supplicant initialized"; next}
        /CTRL-EVENT-CONNECTED/ {print "WLAN association complete"; next}
        /udhcpc: lease/ {print "DHCP lease obtained"; next}
        /\[startup uptime=|Wi-Fi up after|no Wi-Fi after|crash [0-9]|screen restart requested/ {
            gsub(/\([0-9.]+\)/, "(address assigned)"); print
        }
    ' "$log" | sed "s|^|$log: |"
done
REMOTE
}

printf '# Local capture started at %s\n' "$(date -u +%FT%TZ)"
before=$(snapshot)
printf '%s\n' "$before"
[[ $mode == watch ]] || exit 0

old_boot=$(awk '$1 == "BOOT" {print $2}' <<<"$before")
[[ -n $old_boot ]] || exit 1
printf '# Ready for lead-initiated reboot. Waiting for a new boot ID.\n' >&2
deadline=$((SECONDS + limit))
last_sample=''
first_python=''
while ((SECONDS < deadline)); do
    if sample=$(snapshot 2>/dev/null); then
        boot=$(awk '$1 == "BOOT" {print $2}' <<<"$sample")
        if [[ -n $boot && $boot != "$old_boot" ]]; then
            comparable=$(tail -n +2 <<<"$sample")
            if [[ $comparable != "$last_sample" ]]; then
                printf '\n# Local observation at %s\n%s\n' "$(date -u +%FT%TZ)" "$sample"
                last_sample=$comparable
            fi
            if grep -Fq '] home rendered' <<<"$sample"; then
                exit 0
            fi
            if grep -q '^PROC python ' <<<"$sample"; then
                [[ -n $first_python ]] || first_python=$SECONDS
                if ((SECONDS - first_python >= 30)) && ! grep -Fq '[startup uptime=' <<<"$sample"; then
                    printf '# Legacy launcher measured. This build has no first-paint marker.\n'
                    exit 0
                fi
            else
                first_python=''
            fi
        fi
    fi
    sleep 2
done

printf '# Timed out waiting for a new boot with a startup result.\n' >&2
exit 1
