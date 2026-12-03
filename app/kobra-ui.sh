#!/bin/sh
# Supervisor for the Kobra screen app.
# Pauses stock for display takeover, then retires it after KMS Home and Wi-Fi are ready.
# A crash loop can boot once into stock. An active or unknown printer keeps the app retrying.
cd "$(dirname "$0")"
. ./kms-tunables.sh
runtime=${KOBRA_UI_RUNTIME:-/tmp}
echo $$ > "$runtime/kobra-ui.pid"
export KOBRA_UI_READY="$runtime/kobra-ui.ready.$$"
warm_marker="$runtime/kobra-ui.wifi-boot"
retain_marker="$runtime/kobra-ui.keep-stock-boot"
export KOBRA_UI_RECOVERY_NOTICE="$runtime/kobra-ui.recovery"
# The deploy tool launches its warm trial with a reboot shim at the head of PATH.
# Keep stock available for that tool's rollback, even after its trial lock is released.
case "${PATH%%:*}" in
  /tmp/panel.lock/trial-*) export KOBRA_UI_DEPLOY_TRIAL=1 KOBRA_RETIRE_STOCK_UI=0 ;;
esac
export TZ='EST5EDT,M3.2.0,M11.1.0'
OUT="$runtime/kobra-ui.out"
export UI_NICE=10
UI_NICE_START=${UI_NICE_START:-$UI_NICE}
case "$UI_NICE_START" in 0|[1-9]|1[0-9]) ;; *) UI_NICE_START=$UI_NICE ;; esac
k3() { ps | awk '$5 ~ /(^|\/)K3SysUi$/ && $4 !~ /^Z/ {print $1}'; }
log() {
  [ -f "$OUT" ] && [ "$(wc -c < "$OUT")" -gt 262144 ] && mv -f "$OUT" "$OUT.1"
  echo "$(date) $*" >> "$OUT"
}
startup() {
  read -r uptime _ < /proc/uptime
  log "[startup uptime=$uptime] $*"
}
has_ipv4() {
  ifconfig wlan0 2>/dev/null | grep -q 'inet addr:'
}
associated() {
  wpa_cli -i wlan0 status 2>/dev/null | grep -qx 'wpa_state=COMPLETED'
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
  for p in $stock; do
    [ "$(cat "/proc/$p/comm" 2>/dev/null)" = K3SysUi ] || return 1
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
  if boot_assets_ready && mkdir -m 700 "$runtime/kobra-ui-boot.$$"; then
    export KOBRA_BOOT_DIR="$runtime/kobra-ui-boot.$$"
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
    [ "$KOBRA_BOOT_DIR" != "$runtime/kobra-ui-boot.$$" ] || rm -rf "$KOBRA_BOOT_DIR"
    unset KOBRA_BOOT_PID KOBRA_BOOT_DIR KOBRA_BOOT_STAGE KOBRA_BOOT_HANDOFF
  fi
  unset KOBRA_SPLASH_SHOWN
}

startup 'supervisor entered'
boot_id=$(cat /proc/sys/kernel/random/boot_id)
cold_takeover=0
i=0
while :; do
  if [ -n "$boot_id" ] && [ "$(cat "$warm_marker" 2>/dev/null)" = "$boot_id" ]; then
    stage=starting
    startup 'same-boot Wi-Fi handoff'
    break
  fi
  if [ -n "$(k3)" ]; then
    if stage=$(wifi_gate); then
      stock_paused || cold_takeover=1
      startup "Wi-Fi gate passed ($stage)"
      break
    fi
  elif associated && has_ipv4; then
    stage=starting
    startup 'Wi-Fi already associated without stock UI'
    break
  fi
  [ "$i" -eq 120 ] && startup 'still waiting for stock network setup after 120s'
  sleep 1; i=$((i+1))
done
trap 'rm -f "$KOBRA_UI_READY" "$KOBRA_UI_READY.new"; kms_tunables restore >> "$OUT" 2>&1' EXIT
if kms_tunables restore >> "$OUT" 2>&1; then
  kms_tunables apply >> "$OUT" 2>&1
fi
previous=-121
older=-121
backoff=2
fallback=0
takeover=1
retry_delay() {
  sleep "$backoff"
  [ "$backoff" -ge 30 ] || backoff=$((backoff * 2))
  [ "$backoff" -le 30 ] || backoff=30
}
while true; do
  if ! python stock_ui.py panel-light >> "$OUT" 2>&1; then
    if [ -n "$(k3)" ] && ! stock_paused; then
      log 'backlight initialization unavailable; leaving the live stock screen in charge'
      exit 0
    fi
    log 'backlight initialization unavailable; restarting the custom screen with existing panel settings'
  fi
  until pause_stock; do sleep 1; done
  launch_priority=$UI_NICE
  if [ "$takeover" -eq 1 ]; then
    startup 'display takeover ready'
    if [ "$cold_takeover" -eq 1 ] || [ "$stage" = connecting ]; then
      start_boot_screen
    fi
    takeover=0
    launch_priority=$UI_NICE_START
  fi
  rm -f "$KOBRA_UI_READY" "$KOBRA_UI_READY.new"
  startup 'launching main.py'
  read -r launched _ < /proc/uptime
  LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/ac_lib/lib/third_lib" \
    nice -n "$launch_priority" python main.py >> "$OUT" 2>&1 &
  app_pid=$!
  if [ "${KOBRA_RETIRE_STOCK_UI:-1}" = 1 ] && [ ! -e .keep-stock-ui ] &&
     [ "$(cat "$retain_marker" 2>/dev/null)" != "$boot_id" ]; then
    interval=2
    while kill -0 "$app_pid" 2>/dev/null; do
      stock=$(k3)
      [ -n "$stock" ] || break
      if [ -r "$KOBRA_UI_READY" ] && associated && has_ipv4; then
        nice -n 19 python stock_ui.py "$$" "$app_pid" "$KOBRA_UI_READY" "$warm_marker" $stock >> "$OUT" 2>&1
        case "$?" in
          0) break ;;
          2) printf '%s\n' "$boot_id" > "$retain_marker"; break ;;
        esac
        [ "$interval" -ge 16 ] || interval=$((interval * 2))
      fi
      sleep "$interval"
    done
  fi
  wait "$app_pid"
  rc=$?
  finish_boot_screen
  python kms_restore.py >> "$OUT" 2>&1
  [ "$rc" -eq 3 ] && { log 'screen restart requested'; continue; }
  read -r now _ < /proc/uptime
  now=${now%.*}
  if [ $((now - ${launched%.*})) -gt 120 ]; then
    previous=-121; older=-121; fallback=0; backoff=2
  fi
  [ $((now - older)) -gt 120 ] || fallback=1
  older=$previous
  previous=$now
  log "app exited rc=$rc (retry in ${backoff}s)"
  if [ "$fallback" -eq 1 ]; then
    log 'crash loop: checking whether a stock-screen reboot is safe'
    if python reboot_guard.py reboot fallback "$$" >> "$OUT" 2>&1; then
      exit 0
    fi
    if [ ! -e "$KOBRA_UI_RECOVERY_NOTICE" ] && python reboot_guard.py schedule-stock >> "$OUT" 2>&1; then
      printf '%s\n' 'Stock screen scheduled. Turn the printer off and on only when it is safe.' > "$KOBRA_UI_RECOVERY_NOTICE"
      log 'stock screen scheduled for next power-on; continuing screen retries'
    fi
  fi
  retry_delay
done
