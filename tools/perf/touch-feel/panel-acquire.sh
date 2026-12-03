set -eu
root=${TOUCH_FEEL_DRY_ROOT:-}
U=$root/useremain/tmp/touch-feel
LOCK=$root/tmp/panel.lock
QUEUE=$root/tmp/panel.next
head=$(awk 'NR==1{print $1}' "$QUEUE" 2>/dev/null || true)
[ "$head" = touch-feel ] || exit 75
ps | awk '$4 ~ /^T/ && $5 ~ /K3SysUi/ {found=1} END{exit !found}' ||
    { echo 'K3SysUi missing or running'; exit 1; }
[ "$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)" -gt 66560 ] || exit 75
mkdir "$LOCK" 2>/dev/null || exit 75
printf 'touch-feel %s\n' "$(date +%s)" >"$LOCK/owner"
release() {
    [ "$(awk 'NR==1{print $1}' "$LOCK/owner")" != touch-feel ] || rm -rf "$LOCK"
}
trap release EXIT
trap 'exit 1' HUP INT TERM
sed -i 1d "$QUEUE"
[ -s "$QUEUE" ] || rm -f "$QUEUE"
[ ! -L "$U" ]
mkdir -p "$U"
cd "$U"
timeout -t 24 tar -xf -
for arm in base app; do
    ln -sfn "$root/useremain/home/rinkhals/apps/90-kobra-ui/fonts" "$arm/fonts"
done
exec sh panel-session.sh
