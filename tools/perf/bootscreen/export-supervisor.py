"""Build the status-only supervisor follow-up on top of the startup track."""
from difflib import unified_diff
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
STARTUP = Path(sys.argv[1])
source = (STARTUP / 'kobra-ui.sh').read_text()
candidate = source.replace('    *) return 1 ;;                     # stock still owns network selection and authentication\n',
                           '    ASSOCIATED|ASSOCIATING|SCANNING|4WAY_HANDSHAKE|GROUP_HANDSHAKE|DISCONNECTED|INACTIVE)\n      # An enabled network and both live workers can continue without stock provisioning.\n      case "$wlan" in *udhcpc*) ;; *) return 1 ;; esac\n      wpa_cli -i wlan0 list_networks 2>/dev/null | awk -F \'\\t\' \'\n        $1 ~ /^[0-9]+$/ && $NF !~ /\\[DISABLED\\]/ {ok=1}\n        END {exit !ok}\' && echo connecting ;;\n    *) return 1 ;;\n', 1)
candidate = candidate.replace('''show_splash() {
  fb=/sys/class/graphics/fb0
  [ -c /dev/fb0 ] && [ -f startup.raw ] && [ "$(wc -c < startup.raw)" -eq 1536000 ] &&''', '''show_splash() {
  fb=/sys/class/graphics/fb0
  splash=startup.raw
  [ ! -r ./boot-assets/startup.raw ] || splash=./boot-assets/startup.raw
  [ -c /dev/fb0 ] && [ -f "$splash" ] && [ "$(wc -c < "$splash")" -eq 1536000 ] &&''', 1)
candidate = candidate.replace('    dd if=startup.raw of=/dev/fb0', '    dd if="$splash" of=/dev/fb0', 1)
candidate = candidate.replace('''start_boot_screen() {
''', '''boot_status() {
  [ -n "${KOBRA_BOOT_STAGE:-}" ] || return 0
  token=$1
  {
    printf '%s\\n' "$token"
    if [ "$token" = connecting ] && command -v wpa_cli >/dev/null 2>&1; then
      public_ssid=$(wpa_cli -i wlan0 status 2>/dev/null |
        sed -n '/^ssid=/{s/^ssid=//;p;q;}')
      if [ -z "$public_ssid" ]; then
        public_ssid=$(wpa_cli -i wlan0 list_networks 2>/dev/null | awk -F '\\t' '
          $1 ~ /^[0-9]+$/ && $NF !~ /\\[DISABLED\\]/ {ssid=$2; count++}
          END {if (count == 1) print ssid}')
      fi
      [ -z "$public_ssid" ] || printf '%s\\n' "$public_ssid"
    fi
  } > "$KOBRA_BOOT_STAGE.tmp" && mv -f "$KOBRA_BOOT_STAGE.tmp" "$KOBRA_BOOT_STAGE"
}

start_boot_screen() {
''', 1)
candidate = candidate.replace('''    printf '%s\\n' "$stage" > "$KOBRA_BOOT_STAGE"
    KOBRA_BOOT_PARENT=$$''', '''    initial_stage=$stage
    [ "$initial_stage" != starting ] || initial_stage=connected
    boot_status "$initial_stage"
    KOBRA_BOOT_PARENT=$$''', 1)
candidate = candidate.replace('&& mkdir "/tmp/kobra-ui-boot.$$"; then',
                              '&& mkdir -m 700 "/tmp/kobra-ui-boot.$$"; then', 1)
candidate = candidate.replace('    rmdir "$KOBRA_BOOT_DIR" 2>/dev/null',
                              '    [ "$KOBRA_BOOT_DIR" != "/tmp/kobra-ui-boot.$$" ] || rm -rf "$KOBRA_BOOT_DIR"', 1)
candidate = candidate.replace('hero.index hero.raw status.raw pulse.raw ssid.raw startup.raw;',
                              'hero.index hero.raw hero.damage status.raw pulse.raw ssid.raw startup.raw loading.lvraw;', 1)
candidate = candidate.replace("""pause_stock() {
""", """stock_paused() {
  stock=$(k3)
  [ -n "$stock" ] || return 1
  for p in $stock; do
    awk '$1 == "State:" && $2 == "T" {ok=1} END {exit !ok}' "/proc/$p/status" 2>/dev/null || return 1
  done
}

pause_stock() {
""", 1)
candidate = candidate.replace("    startup 'stock UI paused'\n    start_boot_screen\n",
                              "    startup 'stock UI paused'\n"
                              "    if [ \"$cold_takeover\" -eq 1 ] || [ \"$stage\" = connecting ]; then\n"
                              "      start_boot_screen\n"
                              "    fi\n", 1)
candidate = candidate.replace('crashes=0; first=0\ntakeover=1\n',
                              'crashes=0; first=0\ncold_takeover=1\n'
                              'stock_paused && cold_takeover=0\ntakeover=1\n', 1)
assert 'stock_paused && cold_takeover=0' in candidate and 'if [ "$cold_takeover" -eq 1 ]' in candidate
assert candidate != source and 'boot_status "$initial_stage"' in candidate
patch = ''.join(unified_diff(source.splitlines(keepends=True), candidate.splitlines(keepends=True),
                             'a/kobra-ui.sh', 'b/kobra-ui.sh', n=1))
lifecycle = (STARTUP / 'app.sh').read_text()
updated = lifecycle.replace('        boot_dir=/tmp/kobra-ui-boot.$supervisor\n',
                            '        boot_dir=/tmp/kobra-ui-boot.$supervisor\n'
                            '        # Complete player/app shutdown before changing the scanned-out frame.\n'
                            '        if [ -f "$boot_dir/stage.lock" ]; then\n'
                            '            (flock -x 9) 9< "$boot_dir/stage.lock" || return 1\n'
                            '        fi\n', 1)
updated = updated.replace('    kill_app\n', '    kill_app || return 1\n')
updated = updated.replace('        rmdir "$boot_dir" 2>/dev/null',
                          "        case \"$supervisor\" in *[!0-9]*|'') ;; *) rm -rf \"$boot_dir\" ;; esac", 1)
assert '(flock -x 9)' in updated
patch += ''.join(unified_diff(lifecycle.splitlines(keepends=True), updated.splitlines(keepends=True),
                              'a/app.sh', 'b/app.sh'))
(HERE / 'SUPERVISOR.diff').write_text(patch)
