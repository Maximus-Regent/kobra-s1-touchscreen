set -eu
root=${MEMORY_PANEL_ROOT:-/useremain/tmp/memory}
lock=${MEMORY_PANEL_LOCK:-/tmp/panel.lock}
fifo=${MEMORY_PANEL_FIFO:-/tmp/panel.next}
owner=$lock/owner
[ "$(awk 'NR==1 {print $1}' "$fifo" 2>/dev/null)" = memory ] || exit 75
ps | awk '$5 == "./K3SysUi" && $4 ~ /^T/ { found=1 } END { exit !found }' ||
    { echo 'K3SysUi must be present and paused'; exit 75; }
[ "$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)" -gt 73728 ] ||
    { echo 'Waiting for 72 MiB MemAvailable'; exit 75; }
mkdir "$lock" 2>/dev/null || exit 75
printf 'memory %s\n' "$(date +%s)" > "$owner"
release() {
    if [ "$(awk 'NR==1 {print $1}' "$owner")" = memory ]; then
        rm -rf "$lock"
    fi
}
trap release EXIT
trap 'exit 1' HUP INT TERM
sed -i '1d' "$fifo"
[ -s "$fifo" ] || rm -f "$fifo"
echo "Acquired memory panel at $(date +%s)."
mkdir -p "$root"
busybox timeout -t 40 tar -xf - -C "$root"
for arm in baseline candidate; do
    ln -sfn "${MEMORY_PANEL_DEPLOYED:-/useremain/home/rinkhals/apps/90-kobra-ui}/fonts" "$root/$arm/fonts"
done
exec busybox ash "$root/tools/panel-session.sh"
