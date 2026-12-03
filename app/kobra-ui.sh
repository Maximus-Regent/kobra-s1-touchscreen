#!/bin/sh
# Supervisor for the Kobra screen app.
# - Pauses Anycubic's UI (K3SysUi) while ours runs; our app grabs the touchscreen exclusively.
# - Restarts the app if it exits. K3SysUi can't redraw after a pause, so we never hand it a stale
#   screen while printing: during a print (or when we can't tell) we keep restarting. When surely
#   idle, after 3 crashes in 60 s, we restart the printer once into the stock screen (.skip-once).
cd "$(dirname "$0")"
. ./kms-tunables.sh
echo $$ > /tmp/kobra-ui.pid
export TZ='EST5EDT,M3.2.0,M11.1.0'
OUT=/tmp/kobra-ui.out
export UI_NICE=10
UI_NICE_START=${UI_NICE_START:-$UI_NICE}
case "$UI_NICE_START" in 0|[1-9]|1[0-9]) ;; *) UI_NICE_START=$UI_NICE ;; esac
k3() { ps | awk '$5 ~ /(^|\/)K3SysUi$/ && $4 !~ /^Z/ {print $1}'; }
log() {
  [ -f $OUT ] && [ "$(wc -c < $OUT)" -gt 262144 ] && mv -f $OUT $OUT.1
  echo "$(date) $*" >> $OUT
}
startup() {
  read -r uptime _ < /proc/uptime
  log "[startup uptime=$uptime] $*"
}
pstate() {
  wget -q -T 3 -O - 'http://127.0.0.1:7125/printer/objects/query?print_stats=state' 2>/dev/null |
    sed -n 's/.*"state": *"\([a-z]*\)".*/\1/p'
}
# "printing" unless Moonraker positively says otherwise: an unreachable Moonraker must never lead
# to a reboot in the middle of a print.
printing() { s=$(pstate); [ -z "$s" ] || [ "$s" = printing ] || [ "$s" = paused ]; }
has_ipv4() {
  ifconfig wlan0 2>/dev/null | grep -q 'inet addr:'
}
wifi_gate() {
  # Stock starts both WLAN workers. With a valid association and DHCP already
  # running, the lease can finish even after we stop K3SysUi.
  wlan=$(ps | awk '$4 !~ /^Z/ && / wlan0/ && $5 ~ /(^|\/)(wpa_supplicant|udhcpc)$/ {print $5}')
  case "$wlan" in *wpa_supplicant*) ;; *) return 1 ;; esac
  association=$(wpa_cli -i wlan0 status 2>/dev/null | sed -n 's/^wpa_state=//p')
  case "$association" in
    COMPLETED)
      if has_ipv4; then echo starting
      else case "$wlan" in *udhcpc*) echo connecting ;; *) return 1 ;; esac
      fi ;;
    '') has_ipv4 && echo starting ;;   # firmware without an accessible supplicant socket
    ASSOCIATED|ASSOCIATING|SCANNING|4WAY_HANDSHAKE|GROUP_HANDSHAKE|DISCONNECTED|INACTIVE)
      # An enabled network and both live workers can continue without stock provisioning.
      case "$wlan" in *udhcpc*) ;; *) return 1 ;; esac
      wpa_cli -i wlan0 list_networks 2>/dev/null | awk -F '\t' '
        $1 ~ /^[0-9]+$/ && $NF !~ /\[DISABLED\]/ {ok=1}
        END {exit !ok}' && echo connecting ;;
    *) return 1 ;;
  esac
}
stock_paused() {
  stock=$(k3)
  [ -n "$stock" ] || return 1
  for p in $stock; do
    awk '$1 == "State:" && $2 == "T" {ok=1} END {exit !ok}' "/proc/$p/status" 2>/dev/null || return 1
  done
}

pause_stock() {
  stock=$(k3)
  [ -n "$stock" ] || return 1
  for p in $stock; do
    kill -STOP "$p" 2>/dev/null || return 1
  done
  for p in $stock; do
    awk '$1 == "State:" && $2 == "T" {ok=1} END {exit !ok}' "/proc/$p/status" 2>/dev/null || return 1
  done
}
show_splash() {
  fb=/sys/class/graphics/fb0
  splash=startup.raw
  [ ! -r ./boot-assets/startup.raw ] || splash=./boot-assets/startup.raw
  [ -c /dev/fb0 ] && [ -f "$splash" ] && [ "$(wc -c < "$splash")" -eq 1536000 ] &&
    [ "$(cat "$fb/stride")" = 3200 ] && [ "$(cat "$fb/bits_per_pixel")" = 32 ] &&
    [ "$(cat "$fb/virtual_size")" = 800,480 ] && [ "$(cat "$fb/pan")" = 0,0 ] &&
    dd if="$splash" of=/dev/fb0 bs=1536000 count=1 2>/dev/null
}

boot_assets_ready() {
  [ -x ./boot-player ] || return 1
  for asset in hero.index hero.raw hero.damage status.raw pulse.raw ssid.raw startup.raw loading.lvraw waiting.lvraw; do
    [ -r "./boot-assets/$asset" ] || return 1
  done
}

boot_status() {
  [ -n "${KOBRA_BOOT_STAGE:-}" ] || return 0
  token=$1
  {
    printf '%s\n' "$token"
    if [ "$token" = connecting ] && command -v wpa_cli >/dev/null 2>&1; then
      public_ssid=$(wpa_cli -i wlan0 status 2>/dev/null |
        sed -n '/^ssid=/{s/^ssid=//;p;q;}')
      if [ -z "$public_ssid" ]; then
        public_ssid=$(wpa_cli -i wlan0 list_networks 2>/dev/null | awk -F '\t' '
          $1 ~ /^[0-9]+$/ && $NF !~ /\[DISABLED\]/ {ssid=$2; count++}
          END {if (count == 1) print ssid}')
      fi
      [ -z "$public_ssid" ] || printf '%s\n' "$public_ssid"
    fi
  } > "$KOBRA_BOOT_STAGE.tmp" && mv -f "$KOBRA_BOOT_STAGE.tmp" "$KOBRA_BOOT_STAGE"
}

start_boot_screen() {
  if boot_assets_ready && mkdir -m 700 "/tmp/kobra-ui-boot.$$"; then
    export KOBRA_BOOT_DIR="/tmp/kobra-ui-boot.$$"
    export KOBRA_BOOT_STAGE="$KOBRA_BOOT_DIR/stage" KOBRA_BOOT_HANDOFF="$KOBRA_BOOT_DIR/handoff"
    initial_stage=$stage
    [ "$initial_stage" != starting ] || initial_stage=connected
    boot_status "$initial_stage"
    KOBRA_BOOT_PARENT=$$ nice -n 19 ./boot-player --stage "$KOBRA_BOOT_STAGE" --handoff "$KOBRA_BOOT_HANDOFF" >> "$OUT" 2>&1 &
    export KOBRA_BOOT_PID=$!
    startup "boot player launched ($stage)"
  elif show_splash; then
    startup 'splash written'
    export KOBRA_SPLASH_SHOWN=1
  fi
}

finish_boot_screen() {
  if [ -n "$KOBRA_BOOT_PID" ]; then
    if [ "$(readlink "/proc/$KOBRA_BOOT_PID/exe")" = "$PWD/boot-player" ]; then
      kill -KILL "$KOBRA_BOOT_PID" 2>/dev/null
    fi
    wait "$KOBRA_BOOT_PID" 2>/dev/null
    rm -f "$KOBRA_BOOT_DIR/stage" "$KOBRA_BOOT_DIR/stage.tmp" "$KOBRA_BOOT_DIR/stage.lock" \
          "$KOBRA_BOOT_DIR/handoff" "$KOBRA_BOOT_DIR/handoff.next"
    [ "$KOBRA_BOOT_DIR" != "/tmp/kobra-ui-boot.$$" ] || rm -rf "$KOBRA_BOOT_DIR"
    unset KOBRA_BOOT_PID KOBRA_BOOT_DIR KOBRA_BOOT_STAGE KOBRA_BOOT_HANDOFF
  fi
  unset KOBRA_SPLASH_SHOWN
}

startup 'supervisor entered'
# The stock screen is the only way to join a network. Wait for its supplicant and
# completed IPv4 setup. After that, the network workers run independently.
i=0
while [ -z "$(k3)" ]; do
  [ "$i" -eq 120 ] && startup 'still waiting for K3SysUi after 120s'
  sleep 1; i=$((i+1))
done
startup 'stock UI found'
i=0
while ! stage=$(wifi_gate); do
  [ "$i" -eq 240 ] && startup 'still waiting for Wi-Fi after 240s'
  sleep 1; i=$((i+1))
done
startup "Wi-Fi gate passed ($stage)"
trap 'kms_tunables restore >> "$OUT" 2>&1' EXIT
if kms_tunables restore >> "$OUT" 2>&1; then
  kms_tunables apply >> "$OUT" 2>&1
fi
crashes=0; first=0
cold_takeover=1
stock_paused && cold_takeover=0
takeover=1
while true; do
  until pause_stock; do sleep 1; done
  launch_priority=$UI_NICE
  if [ "$takeover" -eq 1 ]; then
    startup 'stock UI paused'
    if [ "$cold_takeover" -eq 1 ] || [ "$stage" = connecting ]; then
      start_boot_screen
    fi
    takeover=0
    launch_priority=$UI_NICE_START
  fi
  startup 'launching main.py'
  LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/ac_lib/lib/third_lib" \
    nice -n "$launch_priority" python main.py >> $OUT 2>&1
  rc=$?
  finish_boot_screen
  python kms_restore.py >> "$OUT" 2>&1
  [ $rc -eq 3 ] && { log "screen restart requested"; continue; }
  now=$(date +%s)
  [ $((now - first)) -gt 60 ] && { first=$now; crashes=0; }
  crashes=$((crashes + 1))
  log "app exited rc=$rc (crash $crashes)"
  if [ $crashes -ge 3 ] && ! printing; then
    log "giving up: restarting once into the stock screen"
    touch ./.skip-once; sync; reboot; exit 0
  fi
  sleep 2
done
