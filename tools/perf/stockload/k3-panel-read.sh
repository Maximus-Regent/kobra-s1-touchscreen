#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' <<'SH'
channels=/sys/class/pwm/pwmchip0
backlight=/sys/class/backlight/backlight
gpio=/sys/class/gpio/gpio104
for path in \
    "$channels/pwm0/enable" "$channels/pwm0/duty_cycle" "$channels/pwm0/period" \
    "$backlight/brightness" "$backlight/actual_brightness" "$backlight/max_brightness" \
    "$backlight/bl_power" "$gpio/direction" "$gpio/value"; do
    printf '%s = ' "$path"
    if [ -r "$path" ]; then cat "$path"; else echo absent; fi
done
for path in "$channels" "$backlight" "$gpio" "$backlight/device/of_node" "$channels/device/of_node"; do
    printf '%s -> ' "$path"
    readlink -f "$path" 2>/dev/null || echo absent
done
for path in "$backlight/device/of_node/name" "$channels/device/of_node/name"; do
    printf '%s = ' "$path"
    if [ -r "$path" ]; then tr -d '\000' < "$path"; echo; else echo absent; fi
done
for path in "$backlight/device/of_node/pwms" "$backlight/device/of_node/enable-gpios" \
    "$channels/device/of_node/phandle" "$channels/device/of_node/linux,phandle" \
    "$gpio/device/of_node/phandle" "$gpio/device/of_node/linux,phandle"; do
    printf '%s = ' "$path"
    if [ -r "$path" ]; then od -b "$path"; else echo absent; fi
done
for path in "$gpio/device/of_node/name" "$gpio/device/of_node/gpio-line-names"; do
    printf '%s = ' "$path"
    if [ -r "$path" ]; then tr '\000' '\n' < "$path"; else echo absent; fi
done
for chip in /sys/class/pwm/pwmchip1 /sys/class/pwm/pwmchip2 /sys/class/pwm/pwmchip3; do
    path=$chip/device/of_node/phandle
    if [ -r "$path" ]; then
        printf '%s ' "$chip"
        readlink -f "$chip/device/of_node"
        od -b "$path"
    fi
done
SH
